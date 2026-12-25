"""redscript: offline compile with the game's compiler library (scc_lib.dll), and static hook checks against the index."""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import index as idxmod
from .util import ForgeError, iter_files, read_text

ERR_HEAD = re.compile(r"^\[(ERROR|WARN)[^\]]*\]\s*(.*)$")
AT = re.compile(r"At (.+?):(\d+):(\d+):")
TAGGED = re.compile(r"^(?:error|warning)\[([A-Z][A-Z0-9_]+)\]:\s*(.*)$")
ARROW = re.compile(r"^\s*-->\s*(.+?):(\d+):(\d+)\s*$")


def parse_scc_output(text: str, focus: str | None = None) -> dict:
    """Group scc / redscript log lines into diagnostics. Each starts at an [ERROR or [WARN line.

    Reads both layouts: 0.5.x ("[UNRESOLVED_FN] At file:line:col:") and 1.0
    ("error[UNRESOLVED_FN]: message" followed by " --> file:line:col"). The closing
    "Compilation failed" line is a summary, reported as failed=True, not as a diagnostic.
    """
    diags: list[dict] = []
    failed = False
    cur = None
    for line in text.splitlines():
        m = ERR_HEAD.match(line)
        if m:
            msg = m.group(2).strip()
            low = msg.lower()
            if low.startswith("compilation failed") or "compilation has failed" in low:
                failed, cur = True, None
                continue
            cur = {"level": m.group(1).lower(), "message": msg, "detail": []}
            tagged = TAGGED.match(msg)
            if tagged:
                cur["message"], cur["code"] = tagged.group(2).strip(), tagged.group(1)
            at = AT.search(msg)
            if at:
                cur.update(file=at.group(1), line=int(at.group(2)), col=int(at.group(3)))
            diags.append(cur)
        elif line.startswith("[INFO") or line.startswith("[DEBUG"):
            cur = None
        elif cur is not None and line.strip():
            arrow = ARROW.match(line)
            if arrow and "file" not in cur:
                cur.update(file=arrow.group(1), line=int(arrow.group(2)), col=int(arrow.group(3)))
            elif len(cur["detail"]) < 8:
                cur["detail"].append(line.rstrip())
    for d in diags:
        if not d.get("code"):
            code = re.search(r"\b([A-Z][A-Z_]{3,})\b", " ".join([d["message"]] + d["detail"]))
            d["code"] = code.group(1) if code else None
        d["mod"] = mod_of(d.get("file", ""))
    if focus:
        mine = [d for d in diags if focus.lower() in (d.get("file", "") + " ".join(d["detail"])).lower()]
    else:
        mine = diags
    others = [d for d in diags if d["level"] == "error" and d not in mine]
    return {
        "errors": [d for d in mine if d["level"] == "error"],
        "warnings": [d for d in mine if d["level"] == "warn"],
        "other_errors": len(others),
        "blocking_mods": sorted({d["mod"] for d in others if d["mod"]}),
        "failed": failed,
        "complete": any(k in text for k in ("Compilation complete", "Output successfully saved", "Compilation successful")),
    }


def mod_of(path: str) -> str | None:
    p = path.replace("\\", "/")
    for marker in ("/r6/scripts/", "/red4ext/plugins/", "/plugins/", "/scripts/"):
        if marker in p:
            rest = p.split(marker, 1)[1]
            return rest.split("/", 1)[0] if "/" in rest else rest
    return None


def scc_lib_path(game_root: Path) -> Path:
    """The compiler library. The forge drives it directly so a failed compile never opens a dialog."""
    p = game_root / "engine/tools/scc_lib.dll"
    if not p.is_file():
        raise ForgeError("redscript compiler library not found (engine/tools/scc_lib.dll)",
                         "install or update redscript (0.5.28 or newer) into the game")
    return p


SCRATCH_MARKER = ".cpforge-scratch"
LOG_NAME = "redscript_rCURRENT.log"
RUNNING = re.compile(r"Running REDscript (\S+)")


def silent_warnings(text: str) -> str | None:
    """Why a log with no warnings proves nothing: from 1.0.6 the compiler writes only fatal errors to it."""
    ver = RUNNING.search(text)
    numbers = tuple(int(n) for n in re.findall(r"\d+", ver.group(1))[:3]) if ver else ()
    if numbers < (1, 0, 6):
        return None
    return (f"redscript {ver.group(1)} does not log warnings or errors the game tolerates, such as two mods replacing "
            "one method: `redscript-cli lint` lists them for the scripts it is given; `cpforge conflicts` finds such "
            "clashes between mods that are in the game, so a project only after `cpforge deploy`")


def project_script_dirs(root: Path) -> list[Path]:
    """What a project compiles: all of game/r6/scripts, folders and loose files alike."""
    scripts = root / "game" / "r6" / "scripts"
    return [scripts] if scripts.is_dir() else []


def stage_sources(script_dirs: list[Path], dest: Path) -> dict[Path, Path]:
    """Copy every .reds under the given folders into dest; return {staged file: source file}.

    One folder keeps its layout. Several folders each get their own subfolder, so
    two files with the same name never land on one path.
    """
    staged: dict[Path, Path] = {}
    many = len(script_dirs) > 1
    used: set[str] = set()
    for d in script_dirs:
        sub = d.name
        n = 2
        while many and sub.lower() in used:
            sub = f"{d.name}_{n}"
            n += 1
        used.add(sub.lower())
        base = dest / sub if many else dest
        for f in iter_files(d, (".reds",)):
            target = base / f.relative_to(d)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            staged[target] = f
    return staged


def stage_plugin_scripts(plugins_dir: Path, work: Path) -> list[Path]:
    """Copy the .reds that RED4ext plugins ship (Codeware, Mod Settings, ...) into the scratch.

    redscript 1.0 rewrites scripts in place when it migrates them, so live plugin
    folders (hard-linked into mod-manager staging) are never handed to the compiler.
    """
    out: list[Path] = []
    if not plugins_dir.is_dir():
        return out
    for plugin in sorted(p for p in plugins_dir.iterdir() if p.is_dir()):
        files = list(iter_files(plugin, (".reds",)))
        if not files:
            continue
        dest = work / "plugins" / plugin.name
        for f in files:
            target = dest / f.relative_to(plugin)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
        out.append(dest)
    return out


def scratch_dir(keep: Path | None) -> Path:
    """A game-like scratch root (<work>/r6/scripts, <work>/r6/cache). A kept folder is reused only if the forge made it.

    redscript 1.0 treats the parent of the r6 folder as the game root, so this shape
    keeps every read and write of the compiler inside the scratch.
    """
    if not keep:
        work = Path(tempfile.mkdtemp(prefix="cpforge-scc-"))
    else:
        work = Path(keep)
        if not (work / SCRATCH_MARKER).is_file():
            # Only a folder the forge marked is ever cleared.
            taken = [n for n in ("r6", "plugins", "scripts") if (work / n).exists()]
            if taken:
                raise ForgeError(f"{work} already has {', '.join(taken)} the forge did not create; it will not be cleared",
                                 "give --keep an empty or new folder")
        work.mkdir(parents=True, exist_ok=True)
        for sub in ("r6/scripts", "r6/logs", "plugins"):
            if (work / sub).exists():
                shutil.rmtree(work / sub)
    (work / SCRATCH_MARKER).write_text("scratch compile folder written by cpforge; safe to delete\n", encoding="utf-8")
    (work / "r6/scripts").mkdir(parents=True, exist_ok=True)
    (work / "r6/cache").mkdir(parents=True, exist_ok=True)
    return work


def child_request(game_root: Path, work: Path, plugin_paths: list[Path]) -> dict:
    """What scc_child.py compiles. Every path the compiler may write is inside work."""
    return {"lib": str(game_root / "engine/tools/scc_lib.dll"),
            "r6": str(work / "r6"), "cache": str(work / "r6/cache/final.redscripts"),
            "output": str(work / "final.redscripts.modded"), "paths": [str(p) for p in plugin_paths]}


def compile_scripts(game_root: Path, script_dirs: list[Path], mod_name: str, deps: list[str] | str = "auto",
                    timeout: int = 180, keep: Path | None = None) -> dict:
    """Compile the given script folders with selected dependencies in a scratch copy.

    The compiler library runs in a child process with its error popup turned off
    (scc.exe of redscript 1.0 always shows a modal box on failure). The live
    r6/cache, r6/logs and plugin folders are never written: the compiler gets
    <tmp>/r6/scripts, <tmp>/r6/cache and copies of the plugin scripts.
    """
    if os.name != "nt":
        raise ForgeError("scc compile needs Windows", "run this on the machine with the game installed")
    lib = scc_lib_path(game_root)
    base = game_root / "r6/cache/final.redscripts"
    if not base.is_file():
        raise ForgeError("r6/cache/final.redscripts missing", "verify the game files in your launcher")
    work = scratch_dir(keep)
    try:
        scripts = work / "r6/scripts"
        cache = work / "r6/cache/final.redscripts"
        # A fresh base each run: a kept folder's cache may hold the last run's output.
        for stale in work.glob("r6/cache/final.redscripts*"):
            stale.unlink()
        shutil.copy2(base, cache)
        installed = game_root / "r6/scripts"
        if deps == "all":
            # Everything redscript would load: mod folders and loose .reds (not readmes or manager markers).
            dep_names = [p.name for p in sorted(installed.iterdir()) if p.is_dir() or p.suffix == ".reds"] \
                if installed.is_dir() else []
        elif deps in ("auto", "none", None):
            dep_names = []
        else:
            dep_names = list(deps)
        missing = []
        for name in dep_names:
            if name.lower() == mod_name.lower() or name.startswith("__"):
                continue
            src = installed / name
            if src.is_dir():
                shutil.copytree(src, scripts / name, ignore=shutil.ignore_patterns("__folder_managed_by_vortex"))
            elif src.is_file() and src.suffix == ".reds":
                shutil.copy2(src, scripts / name)
            else:
                missing.append(name)
        dest = scripts / mod_name
        dest.mkdir(parents=True, exist_ok=True)
        staged = {str(t).lower().replace("/", "\\"): s for t, s in stage_sources(script_dirs, dest).items()}
        # Plugins ship their own .reds (Codeware, Mod Settings, ...): copies go in as extra paths.
        paths = stage_plugin_scripts(game_root / "red4ext/plugins", work) if deps != "none" else []
        out = work / "final.redscripts.modded"
        if out.exists():
            out.unlink()
        (work / "request.json").write_text(json.dumps(child_request(game_root, work, paths), indent=1),
                                           encoding="utf-8")
        cmd = [sys.executable, "-I", str(Path(__file__).with_name("scc_child.py")), str(work / "request.json")]
        try:
            proc = subprocess.run(cmd, cwd=str(work), capture_output=True, text=True, timeout=timeout,
                                  errors="replace")
            code = proc.returncode
            timed_out = False
            try:
                reply = json.loads((proc.stdout or "").strip().splitlines()[-1])
            except (ValueError, IndexError):
                reply = None
            if not isinstance(reply, dict):
                reply = {"ran": False, "crash": ((proc.stdout or "") + (proc.stderr or ""))[-2000:]}
        except subprocess.TimeoutExpired:
            # subprocess.run has stopped the child and the library inside it; nothing else is touched.
            code, timed_out, reply = None, True, {"ran": False}
        except OSError as e:
            raise ForgeError(f"cannot start the compile helper: {e}", "reinstall the forge") from e
        if reply.get("missing_exports"):
            raise ForgeError(f"{lib} lacks {', '.join(reply['missing_exports'])}",
                             "update redscript to 0.5.28 or newer (needed for a dialog-free compile)")
        if reply.get("load_error"):
            raise ForgeError(f"cannot load {lib}: {reply['load_error']}", "reinstall redscript into the game")
        log = work / "r6/logs" / LOG_NAME
        text = read_text(log) if log.is_file() else ""
        crash = reply.get("crash") or ""
        result = parse_scc_output(text, focus=mod_name)
        lib_ok = bool(reply.get("ran") and reply.get("ok"))
        if reply.get("ran") and not lib_ok and not result["errors"] and not result["other_errors"]:
            # Failed with no located diagnostic at all (missing cache, bad path, ...): the library's own message.
            result["errors"].append({"level": "error", "message": (reply.get("error") or "compile failed").strip(),
                                     "detail": [], "code": None, "mod": None})
        # Point diagnostics at the project's own files, not the scratch copy.
        for d in result["errors"] + result["warnings"]:
            source = staged.get(d.get("file", "").lower().replace("/", "\\"))
            if source:
                d["file"] = str(source)
            d["message"] = d["message"].replace(str(work), "<scratch>")
        written = out if reply.get("output_set") else cache
        ver = RUNNING.search(text)
        result.update({"exit_code": code, "timed_out": timed_out, "dependencies": dep_names, "missing_dependencies": missing,
                       "plugin_script_paths": len(paths), "output_written": lib_ok and written.is_file(),
                       "compiler": "scc_lib", "compiler_version": ver.group(1) if ver else None,
                       "dialogs_declined": reply.get("dialogs_answered") or [],
                       "warnings_note": silent_warnings(text),
                       "scratch": str(work) if keep else None})
        result["complete"] = result["complete"] or lib_ok
        if timed_out or crash or (not lib_ok and not result["errors"]):
            result["log_tail"] = "\n".join((text or crash).splitlines()[-15:])
            if "stack overflow" in (text + crash).lower() or code == 3221225725:
                result["hint"] = ("scc overflowed its stack: compile with fewer dependencies (--deps), and avoid huge "
                                  "array literals or very long string '+' chains")
            elif timed_out:
                result["hint"] = ("the compile did not finish in time; redscript 1.0 may be waiting on its "
                                  "'REDscript migration' dialog (before 1.0.6 it cannot be turned off): answer it or raise --timeout")
            elif result["other_errors"]:
                who = ", ".join(result["blocking_mods"]) or "other mods"
                result["hint"] = (f"the project's own files had no errors; the compile failed in {who} "
                                  f"({result['other_errors']} errors): update them for this redscript, "
                                  "or run `cpforge compile --deps none` if the project does not need them")
        if any("migration" in t.lower() for t in result["dialogs_declined"]):
            result["migration_declined"] = ("redscript asked to migrate (rewrite) scripts; the forge declined, "
                                            "so nothing was changed. The scripts that need it are usually "
                                            "installed mods written for redscript 0.5.")
        result["ok"] = (not timed_out) and lib_ok and not result["errors"]
        return result
    finally:
        if not keep:
            shutil.rmtree(work, ignore_errors=True)


HOOK = re.compile(r"^\s*@(wrapMethod|replaceMethod|addMethod|addField|replaceGlobal)\s*\(\s*(\w*)\s*\)")
MEMBER = re.compile(r"^\s*(?:(?:public|private|protected|final|static|native|cb|const|persistent|exec|quest)\s+)*(func|let)\s+(\w+)")


STRING_LIT = re.compile(r'[nsrt]?"(?:\\.|[^"\\])*"')
CALL = re.compile(r"(?<![\w.:])([A-Za-z_]\w*)\s*\(")
FUNC_DECL = re.compile(r"\bfunc\s+([A-Za-z_]\w*)\s*\(")
DECL_LINE = re.compile(r"^\s*(?:(?:public|private|protected|static|final|native|cb|exec|quest)\s+)*func\b")


def _global_origins(idx: dict | None) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for g in (idx["api"]["globals"] if idx else []):
        out.setdefault(g["name"], set()).add(g["origin"])
    return out


def native_only_calls(files: list[Path], idx: dict | None, deps: list[str] | None = None) -> list[dict]:
    """Calls to engine functions that vanilla scripts never declare (the LogChannel trap).

    A native global is callable from redscript only through a declaration. Vanilla
    declares most; for the rest, a mod (often a logging-headers mod) adds `native func`.
    Code that compiles on the author's machine then fails for players without that mod.
    """
    origins = _global_origins(idx)
    if not origins:
        return []
    texts = [read_text(f) for f in files]
    own = {m.group(1) for t in texts for m in FUNC_DECL.finditer(t)}
    dep_names = {d.lower() for d in (deps or [])}
    findings = []
    for f, text in zip(files, texts):
        for i, line in enumerate(text.splitlines()):
            code = STRING_LIT.sub('""', line.split("//", 1)[0])
            if DECL_LINE.match(code):
                continue
            for m in CALL.finditer(code):
                name = m.group(1)
                o = origins.get(name)
                if not o or "native" not in o or "vanilla" in o or name in own:
                    continue
                declared_by = sorted(x[4:] for x in o if x.startswith("mod:"))
                if not declared_by:
                    findings.append({"level": "error", "file": str(f), "line": i + 1, "code": "RS-NATIVE-ONLY",
                                     "message": f"{name} is native-only: neither vanilla scripts nor any installed mod "
                                                f"declares it, so redscript cannot call it (use FTLog for logging, or "
                                                f"declare it with 'native func' and test that it resolves)"})
                elif not dep_names & {d.lower() for d in declared_by}:
                    findings.append({"level": "warning", "file": str(f), "line": i + 1, "code": "RS-NATIVE-VIA-MOD",
                                     "message": f"{name} has no vanilla declaration; it compiles here only because "
                                                f"{', '.join(declared_by)} {'declares' if len(declared_by) == 1 else 'declare'} it. "
                                                f"Players without such a mod get a compile error: require one "
                                                f"(script_dependencies) or avoid the call",
                                     "declared_by": declared_by})
    return findings


def static_check(files: list[Path], idx: dict | None, installed_version_hint: str | None = None,
                 deps: list[str] | None = None) -> list[dict]:
    """Check hook targets exist in the installed game, and flag syntax older compilers reject."""
    findings = native_only_calls(files, idx, deps)
    classes = idx["api"]["classes"] if idx else {}
    for f in files:
        lines = read_text(f).splitlines()
        for i, line in enumerate(lines):
            if re.search(r"\bcontinue\s*;", line.split("//", 1)[0]):
                findings.append({"level": "warning", "file": str(f), "line": i + 1, "code": "RS-CONTINUE",
                                 "message": "'continue' needs redscript 1.0+; 0.5.x compilers reject it (UNRESOLVED_REF)"})
            m = HOOK.match(line)
            if not m or not idx:
                continue
            kind, cls = m.group(1), m.group(2)
            member = None
            for j in range(i + 1, min(i + 8, len(lines))):
                nxt = lines[j].strip()
                mm = MEMBER.match(lines[j])
                if mm:
                    member = mm.group(2)
                    break
                if nxt and not nxt.startswith(("@", "//")):
                    break
            if kind == "replaceGlobal":
                continue
            if cls not in classes:
                close = difflib.get_close_matches(cls, list(classes), n=3)
                findings.append({"level": "error", "file": str(f), "line": i + 1, "code": "RS-NO-CLASS",
                                 "message": f"@{kind}({cls}): no class '{cls}' in the installed game or mods",
                                 "suggest": close})
                continue
            if kind in ("wrapMethod", "replaceMethod") and member:
                hit = idxmod.find_member(idx, cls, member)
                if not hit:
                    names = [fn["name"] for c in idxmod.class_chain(idx, cls) for fn in classes[c]["funcs"]]
                    findings.append({"level": "error", "file": str(f), "line": i + 1, "code": "RS-NO-METHOD",
                                     "message": f"@{kind}({cls}) {member}: no such method on {cls} or its parents",
                                     "suggest": difflib.get_close_matches(member, names, n=3)})
                elif hit.get("owner") != cls and hit.get("origin") != "native":
                    findings.append({"level": "warning", "file": str(f), "line": i + 1, "code": "RS-INHERITED",
                                     "message": f"{member} is declared on {hit['owner']}, not {cls}; wrap it there unless {cls} overrides it"})
            if kind in ("addMethod", "addField") and member:
                if idxmod.find_member(idx, cls, member) and not idxmod.find_member(idx, cls, member).get("origin", "").startswith("mod:"):
                    findings.append({"level": "error", "file": str(f), "line": i + 1, "code": "RS-ADD-EXISTS",
                                     "message": f"@{kind}({cls}) {member}: the game already has this member"})
    return findings
