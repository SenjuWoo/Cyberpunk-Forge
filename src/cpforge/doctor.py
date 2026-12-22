"""Health check. CLI health, forge payload, game discovery and toolchain are separate sections."""
from __future__ import annotations

import json
import os
import platform
import shutil
import sys
from pathlib import Path

from . import __version__
from . import index as idxmod
from .game import behind_patch, find_game, frameworks, game_version, inventory, tools
from .project import templates
from .util import KNOWLEDGE_DIR, PKG_DIR, TEMPLATES_DIR, ForgeError, home_dir

REQUIRED_KNOWLEDGE = ("facts.json", "frameworks.json", "routes.json", "errors.json")
CORE = ("redscript", "red4ext", "cet", "archivexl", "tweakxl", "codeware")


def launcher_status(home: Path) -> dict:
    """Does the `cpforge` launcher Install.ps1 wrote still point at the checkout that is running?

    A checkout that was moved or renamed leaves the launcher on PATH pointing at
    the old folder; the command then fails everywhere except from the checkout.
    """
    launcher = home / "bin" / "cpforge.cmd"
    here = PKG_DIR.parents[1]
    if not launcher.is_file():
        return {"status": "not installed", "note": "running from the checkout; Install.ps1 puts cpforge on PATH"}
    try:
        text = launcher.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return {"status": "unknown", "launcher": str(launcher), "error": str(e)}
    if os.path.normcase(str(here)) in os.path.normcase(text):
        return {"status": "ok", "launcher": str(launcher), "checkout": str(here)}
    return {"status": "stale", "launcher": str(launcher), "checkout": str(here),
            "fix": f'run Install.ps1 from {here} (the launcher names another folder)'}


SKILL = "cyberpunk-forge"


def _tree_hashes(d: Path) -> dict[str, str]:
    """SHA-256 of every file below d, keyed by its lower-case relative path."""
    import hashlib
    out = {}
    for p in sorted(d.rglob("*")):
        if p.is_file():
            out[p.relative_to(d).as_posix().lower()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def skill_copies(source: Path | None = None, targets: list[Path] | None = None) -> list[dict]:
    """Installed copies of this forge's skill compared with the checkout by content hash (never by a version stamp).

    Targets are the agent skill folders Install.ps1 writes to; a folder whose agent
    is not on this PC (no skills folder) is not listed.
    """
    source = source or PKG_DIR.parents[1] / "skills" / SKILL
    if targets is None:
        user = Path(os.environ.get("USERPROFILE") or Path.home())
        targets = [user / ".claude" / "skills", user / ".agents" / "skills"]
    if not source.is_dir():
        return []
    want = _tree_hashes(source)
    out = []
    for t in targets:
        if not t.is_dir():
            continue
        dest = t / SKILL
        if not dest.is_dir():
            out.append({"path": str(dest), "status": "missing"})
            continue
        try:
            have = _tree_hashes(dest)
        except OSError as e:
            out.append({"path": str(dest), "status": "unreadable", "error": str(e)})
            continue
        differ = sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))
        out.append({"path": str(dest), "status": "ok" if not differ else "drift", **({"differ": differ} if differ else {})})
    return out


def configured_paths() -> list[dict]:
    """Environment variables the forge reads that name a path which is no longer there."""
    from .game import _registry, is_game_root
    gone = []
    for env in ("CP2077_ROOT", "CYBERPUNK2077_ROOT"):
        v = os.environ.get(env)
        if v and not is_game_root(Path(v)):
            gone.append({"env": env, "value": v, "why": "no bin/x64/Cyberpunk2077.exe there"})
    for t in _registry("frameworks.json")["tools"]:
        v = os.environ.get(t.get("env") or "")
        if v and not Path(v).is_file() and not shutil.which(v):
            gone.append({"env": t["env"], "value": v, "why": "neither a file nor a command on PATH"})
    return gone


BRIEF_LIST = 20  # inventory rows printed without --full


def run(game_arg: str | None = None, require_game: bool = False, full: bool = False) -> tuple[dict, int]:
    """Forge health (`problems`, exit 1) apart from what this PC lacks (`warnings`, each with its fix, exit 0).

    Without `full` the per-framework links and roles and long inventory lists are left
    out so the report stays a few KB; `--full` prints everything.
    """
    report: dict = {"forge": {"version": __version__, "python": platform.python_version(), "platform": sys.platform,
                              "home": str(home_dir())}}
    problems = []
    warnings: list[dict] = []
    # 0. forge home: under MSIX virtualization (a shell the Claude desktop app started) index, build
    # dependencies and logs written here land in the package's LocalCache, unseen by other programs.
    from . import appdata_guard
    from .util import home_status
    home = home_dir()
    local = os.environ.get("LOCALAPPDATA")
    status = home_status()
    why = None
    if status["status"] == "fallback":
        # home_dir() already moved off AppData because creating it there would have been redirected.
        report["home"] = {"path": str(home), **status}
    else:
        try:
            # Only a home inside %LOCALAPPDATA% can be virtualized; the probe goes inside the forge's AppData folder, or the AppData root while that folder is missing.
            under = bool(local) and os.path.normcase(str(home)).startswith(
                os.path.normcase(local.rstrip("\\/")) + os.sep)
            why = appdata_guard.check(Path(local)) if under and Path(local).is_dir() else None
            report["home"] = {"status": "redirected" if why else "ok", "path": str(home)}
        except OSError as e:
            report["home"] = {"status": "unknown", "path": str(home), "error": str(e)}
    if why:
        report["home"].update(reason=why, fix="run cpforge (and Install.ps1) from a terminal the Claude desktop "
                                              "app did not start, or set CPFORGE_HOME outside AppData")
    report["install"] = launcher_status(home)
    if report["install"]["status"] == "stale":
        problems.append({"section": "install", "problem": "the cpforge launcher on PATH points at another folder",
                         "fix": report["install"]["fix"]})
    # 1. CLI / toolchain
    py_ok = sys.version_info >= (3, 10)
    try:
        import yaml
        yaml_ok, libyaml = True, hasattr(yaml, "CSafeLoader")
    except ImportError:
        yaml_ok, libyaml = False, False
    report["cli"] = {"status": "ok" if py_ok and yaml_ok else "fail", "python_3_10_plus": py_ok, "pyyaml": yaml_ok,
                     "libyaml": libyaml}
    if yaml_ok and not libyaml:
        report["cli"]["note"] = "PyYAML has no libyaml loader here: tweak scans work but run about five times slower"
    if not py_ok:
        problems.append({"section": "cli", "problem": "Python 3.10+ required", "fix": "install Python 3.10 or newer"})
    if not yaml_ok:
        problems.append({"section": "cli", "problem": "PyYAML missing", "fix": "pip install pyyaml (or run Install.ps1)"})
    # 2. payload
    payload_bad = []
    for name in REQUIRED_KNOWLEDGE:
        p = KNOWLEDGE_DIR / name
        try:
            json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            payload_bad.append(f"{name}: {e}")
    tpls = templates() if TEMPLATES_DIR.is_dir() else {}
    if not tpls:
        payload_bad.append("templates/ missing or empty")
    report["payload"] = {"status": "ok" if not payload_bad else "fail", "templates": sorted(tpls),
                         "knowledge_docs": len(list(KNOWLEDGE_DIR.glob("*.md"))), "problems": payload_bad}
    if payload_bad:
        problems.append({"section": "payload", "problem": "; ".join(payload_bad), "fix": "reinstall or git checkout the forge"})
    # 3. game
    try:
        root, how, checked = find_game(game_arg)
    except ForgeError as e:
        root, how, checked = None, "", [str(e)]
    if root is None:
        report["game"] = {"status": "missing", "checked": checked,
                          "fix": "pass --game <folder with bin/x64/Cyberpunk2077.exe> or set CP2077_ROOT"}
        if require_game:
            problems.append({"section": "game", "problem": "game not found", "fix": report["game"]["fix"]})
        else:
            warnings.append({"section": "game", "warning": "Cyberpunk 2077 not found: game lookups, compile and "
                             "deploy are unavailable", "fix": report["game"]["fix"]})
    else:
        fws = frameworks(root)
        missing_core = [f["id"] for f in fws if f["id"] in CORE and not f["installed"]]
        version = game_version(root)
        # The header only: the index sections are megabytes the doctor has no use for.
        meta = idxmod.read_meta(idxmod.index_dir(root))
        if meta and meta.get("schema") == idxmod.INDEX_SCHEMA:
            index = {"built": meta["built"], "counts": meta["counts"]}
            stale = idxmod.staleness(root, meta)
            if stale:
                index.update(stale=stale, fix="cpforge index")
                warnings.append({"section": "game.index", "warning": f"API index is stale: {stale}", "fix": "cpforge index"})
        else:
            index = {"built": None, "fix": "cpforge index"}
            what = "was built by another forge version" if meta else "does not exist"
            warnings.append({"section": "game.index", "warning": f"the API and TweakDB index for game build "
                             f"{version.get('exe_file_version') or 'unknown'} {what}; api, tweak show and "
                             "conflicts need it", "fix": "cpforge index"})
        if not version.get("patch") and version.get("exe_file_version"):
            warnings.append({"section": "game.version", "warning": f"game build {version['exe_file_version']} has no "
                             "patch label", "fix": "add it to game.versions in src/cpforge/knowledge/facts.json"})
        if missing_core:
            warnings.append({"section": "game.frameworks", "warning": "core frameworks not installed: "
                             + ", ".join(missing_core), "fix": "install them from the links in cpforge doctor --full"})
        behind = behind_patch(fws, version.get("patch"))
        if behind:
            warnings.append({"section": "game.frameworks.patch", "warning": f"older than game patch {version['patch']} "
                             "needs, so mods built on them may not load: "
                             + ", ".join(f"{b['id']} {b['version']} (needs {b['needs']})" for b in behind),
                             "fix": "update them, RED4ext first: " + " ".join(b["get"] + "/releases" for b in behind)})
        inv = inventory(root)
        if not full and len(inv["redmod_deployed"]) > BRIEF_LIST:
            inv["redmod_deployed_total"] = len(inv["redmod_deployed"])
            inv["redmod_deployed"] = inv["redmod_deployed"][:BRIEF_LIST]
        if not full:
            fws = [{k: f[k] for k in ("id", "installed", "version")} for f in fws]
        report["game"] = {"status": "ok" if not missing_core else "warn", "root": str(root), "found_by": how,
                          "version": version, "frameworks": fws, "missing_core": missing_core,
                          "index": index, "inventory": inv}
    # 4. tools (optional; a missing one only limits what can be checked)
    tl = tools()
    report["tools"] = tl if full else [{"id": t["id"], "path": t["path"]} for t in tl]
    report["tools_note"] = "optional: WolvenKit CLI packs archives, luajit/luac checks Lua syntax, CMake builds RED4ext plugins"
    if os.name != "nt":
        report["tools_note"] += "; redscript compile and file versions need Windows"
    # 5. what Install.ps1 put elsewhere on this PC, and paths the user configured
    report["skills"] = skill_copies()
    for s in report["skills"]:
        if s["status"] != "ok":
            warnings.append({"section": "skills", "warning": f"installed skill {s['path']} differs from this checkout "
                             f"({', '.join(s['differ'])})" if s["status"] == "drift"
                             else f"installed skill {s['path']} is {s['status']}",
                             "fix": f"run Install.ps1 from {PKG_DIR.parents[1]}"})
    for g in configured_paths():
        warnings.append({"section": "config", "warning": f"{g['env']}={g['value']}: {g['why']}",
                         "fix": f"point {g['env']} at an existing path or unset it"})
    report["problems"] = problems
    report["warnings"] = warnings
    report["ok"] = not problems
    if not full:
        report["full"] = "cpforge doctor --full adds framework roles and links, tool roles and every inventory row"
    return report, (0 if not problems else 1)
