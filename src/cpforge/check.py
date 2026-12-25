"""Validate a project against the installed game. Every check reports what it covered and what it skipped."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from . import index as idxmod
from . import redscript, tweaksrc
from .archive import read_archive
from .game import find_game, find_tool
from .package import ALLOWED_ROOTS, scan_file
from .project import SEMVER, load_manifest, read_version_mirror
from .tweakdb import TweakDB, installed_yaml_records, parse_yaml, references, yaml_records
from .util import KNOWLEDGE_DIR, ForgeError, iter_files, load_json, rel, resource_hash


class Report:
    def __init__(self):
        self.errors, self.warnings, self.gaps, self.checked = [], [], [], []

    def add(self, level, code, msg, file=None, line=None, **kw):
        item = {"code": code, "message": msg}
        if file:
            item["file"] = file
        if line:
            item["line"] = line
        item.update(kw)
        (self.errors if level == "error" else self.warnings).append(item)

    def gap(self, what, why):
        self.gaps.append({"check": what, "why": why})

    def done(self, what):
        if what not in self.checked:
            self.checked.append(what)


def _lua_check(files: list[Path], rep: Report, root: Path):
    tool = find_tool("luajit")
    events = set(load_json(KNOWLEDGE_DIR / "facts.json")["facts"]["cet.events"]["value"])
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"registerForEvent\s*\(\s*['\"](\w+)['\"]", text):
            if m.group(1) not in events:
                rep.add("error", "CET-EVENT", f"unknown CET event '{m.group(1)}' (known: {', '.join(sorted(events))})",
                        rel(f, root), text.count("\n", 0, m.start()) + 1)
    rep.done("cet events")
    if not tool:
        rep.gap("lua syntax", "no luajit/luac on PATH (set CPFORGE_LUA to one)")
        return
    for f in files:
        name = Path(tool).name.lower()
        try:
            if "luajit" in name:
                with tempfile.TemporaryDirectory() as td:
                    cmd = [tool, "-b", str(f), str(Path(td) / "out.bc")]
                    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=60)
            else:
                p = subprocess.run([tool, "-p", str(f)], capture_output=True, text=True, errors="replace", timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            rep.gap("lua syntax", f"{tool} could not be run ({e.__class__.__name__}: {e})")
            return
        if p.returncode != 0:
            rep.add("error", "LUA-SYNTAX", (p.stderr or p.stdout).strip()[:300], rel(f, root))
    rep.done("lua syntax")


def _tweak_check(files: list[Path], rep: Report, root: Path, game: Path | None, idx: dict | None):
    tdb = TweakDB(game) if game else None
    known_types = set(idx["record_types"].values()) if idx else set()
    project_records: dict[str, str] = {}
    parsed = []
    for f in files:
        try:
            doc = parse_yaml(f) or {}
            recs = yaml_records(f, doc)
            parsed.append((f, recs, doc))
            for name in recs["records"]:
                project_records[name] = rel(f, root)
        except ForgeError as e:
            rep.add("error", "TWEAK-YAML", str(e), rel(f, root))
        except Exception as e:  # PyYAML errors carry line info in str(e)
            rep.add("error", "TWEAK-YAML", f"YAML does not parse: {str(e)[:300]}", rel(f, root))
    rep.done("tweak yaml syntax")
    if not tdb:
        rep.gap("tweak references", "game not found, cannot check record names")
        return
    installed = installed_yaml_records(game)
    sources = idx["tweak_records"] if idx else {}
    packages = {n.split(".")[0] for n in sources}

    def exists(name: str) -> bool:
        # Some vanilla records live only in the .tweak sources, not in tweakdb.bin (Vehicle.vehicle_list on 2.5).
        return name in project_records or tdb.exists(name) or name in installed or name in sources

    for f, recs, doc in parsed:
        fr = rel(f, root)
        for name, r in recs["records"].items():
            t = r["type"]
            if t and known_types:
                bare = re.sub(r"^gamedata|_Record$", "", str(t))
                if bare not in known_types:
                    rep.add("error", "TWEAK-TYPE", f"{name}: unknown $type '{t}'", fr)
            if r["base"] and not exists(str(r["base"])):
                rep.add("error", "TWEAK-BASE", f"{name}: $base '{r['base']}' is not in TweakDB or any installed tweak", fr)
            if not t and not r["base"] and not exists(name) and not r["instances"]:
                rep.add("error", "TWEAK-NEW-NO-TYPE", f"{name}: new record needs $type or $base", fr)
            for ref in references(doc.get(name)):
                if ref.split(".")[0] in packages and not exists(ref):
                    rep.add("warning", "TWEAK-REF", f"{name}: '{ref}' looks like a record name but does not exist", fr)
        for flat in recs["flats"]:
            owner = flat.rsplit(".", 1)[0]
            if "." in flat and not exists(owner) and owner.split(".")[0] in packages:
                rep.add("warning", "TWEAK-FLAT", f"flat '{flat}': record '{owner}' not found", fr)
    rep.done("tweak references (" + ", ".join(tdb.sources) + ")")


def _red_tweak_check(files: list[Path], rep: Report, root: Path, game: Path | None, idx: dict | None,
                     yaml_files: list[Path]):
    """RED .tweak files: structure always; bases and record references when the game is known."""
    parsed = []
    project_records: set[str] = set()
    for f in files:
        p = tweaksrc.parse_file(f)
        if p["error"]:
            e = p["error"]
            rep.add("error", e["code"], e["message"], rel(f, root), e["line"])
            continue
        parsed.append((f, p))
        project_records |= set(tweaksrc.full_names(p))
    for y in yaml_files:
        try:
            project_records |= set(yaml_records(y)["records"])
        except Exception:  # reported by the YAML check
            pass
    rep.done("tweak source syntax")
    if not game:
        rep.gap("tweak source bases", "game not found, cannot check base records")
        return
    tdb = TweakDB(game)
    known = set(idx["tweak_records"]) if idx else set()
    types = set(idx["record_types"].values()) if idx else set()
    installed = set(installed_yaml_records(game))
    for f in iter_files(game / "r6/tweaks", (".tweak",)):
        installed |= set(tweaksrc.full_names(tweaksrc.parse_file(f)))
    packages = {n.split(".")[0] for n in known | installed}

    def exists(name: str) -> bool:
        return name in project_records or name in known or name in installed or tdb.exists(name)

    for f, p in parsed:
        fr = rel(f, root)
        for name, r in p["records"].items():
            b = r["base"]
            if not b:
                continue
            if re.sub(r"^gamedata|_Record$", "", b) in types:
                continue
            if not any(exists(c) for c in tweaksrc.base_candidates(p, b)):
                rep.add("warning", "TWEAK-SRC-BASE", f"{name}: base '{b}' is not a record type, a TweakDB record or an "
                        f"installed tweak (looked in: {', '.join(tweaksrc.base_candidates(p, b))})", fr, r["line"])
        for s, line in p["strings"]:
            if tweaksrc.looks_like_record(s) and s.split(".")[0] in packages and not exists(s):
                rep.add("warning", "TWEAK-SRC-REF", f"'{s}' looks like a record name but does not exist", fr, line)
    rep.done("tweak source bases and references")


def _strings(value) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return [value] if isinstance(value, str) else []


def _yaml_gear_lists(value) -> list[int]:
    """Lengths of every `gears` list in a parsed tweak doc (nested key or flat dotted key)."""
    out: list[int] = []
    if isinstance(value, dict):
        for k, v in value.items():
            if str(k).rsplit(".", 1)[-1] == "gears" and isinstance(v, list):
                out.append(len(v))
            out += _yaml_gear_lists(v)
    elif isinstance(value, list):
        for v in value:
            out += _yaml_gear_lists(v)
    return out


def _tweak_gear_lists(text: str) -> list[tuple[int, int]]:
    """(entry count, line) for each `gears = [...]` assignment in a .tweak source.

    Entries are counted as the top-level records in the list (commas inside a
    gear record sit one brace deeper and do not count; a trailing comma after
    the last record is not an entry).
    """
    try:
        tokens, _, _ = tweaksrc.tokenize(text)
    except tweaksrc.TweakSyntaxError:
        return []
    out: list[tuple[int, int]] = []
    i = 0
    while i < len(tokens):
        kind, val, _line = tokens[i]
        if kind == "word" and val == "gears" and i + 2 < len(tokens) \
                and tokens[i + 1][1] == "=" and tokens[i + 2][1] == "[":
            bdepth = cdepth = separators = records = 0
            nonempty = False
            last = ""
            j = i + 2
            while j < len(tokens):
                v = tokens[j][1]
                if v == "[":
                    bdepth += 1
                elif v == "]":
                    bdepth -= 1
                    if bdepth == 0:
                        break
                elif v == "{":
                    if bdepth == 1 and cdepth == 0:
                        records += 1
                    cdepth += 1
                    nonempty = True
                elif v == "}":
                    cdepth -= 1
                elif v == "," and bdepth == 1 and cdepth == 0:
                    separators += 1
                elif bdepth >= 1:
                    nonempty = True
                if v not in ("[", "]"):
                    last = v
                j += 1
            # Vanilla gear lists are records and may end with a trailing comma:
            # count records when there are any, else commas (adjusted for trailing).
            count = records if records else (separators if last == "," else separators + 1) if nonempty else 0
            out.append((count, tokens[i + 2][2]))
            i = j
        i += 1
    return out


_MODULE_GUARD = re.compile(r"""@if\s*\(\s*ModuleExists\(\s*["']?([\w.]+)["']?\s*\)\s*\)""")


def _module_guards(files: list[Path]) -> list[str]:
    """Modules named in @if(ModuleExists(...)) guards: code compiled only when that module exists."""
    found = set()
    for f in files:
        found |= set(_MODULE_GUARD.findall(f.read_text(encoding="utf-8", errors="replace")))
    return sorted(found)


def _tweak_resources_and_vehicles(yaml_files: list[Path], tweak_files: list[Path], rep: Report, root: Path,
                                  game: Path | None):
    """Resource paths named in tweaks must exist; a new player car must be in Vehicle.vehicle_list."""
    from . import resource as R
    refs: dict[str, tuple[str, int | None]] = {}  # path -> (file, line)
    player_cars: dict[str, str] = {}               # record -> file
    listed: set[str] = set()
    gear_lists = 0

    def gear_error(count: int, file: str, line: int | None = None):
        # Nine gears crashed three of three spawns in a shipped car mod; eight spawned clean.
        # Vanilla gear lists have 6 to 8 entries (reverse + up to 7 forward).
        if count > 8:
            rep.add("error", "VEHICLE-GEARS", f"engine gear list has {count} entries; the engine accepts at most 8 "
                    "(reverse + 7 forward) - more corrupts memory when the vehicle spawns", file, line)

    for y in yaml_files:
        try:
            doc = parse_yaml(y) or {}
        except Exception:  # reported by the YAML check
            continue
        if not isinstance(doc, dict):
            continue
        for n in _yaml_gear_lists(doc):
            gear_lists += 1
            gear_error(n, rel(y, root))
        for key, val in doc.items():
            for s in _strings(val):
                if s.lower().endswith(R.RESOURCE_EXTS) and ("\\" in s or "/" in s):
                    refs.setdefault(s, (rel(y, root), None))
            key = str(key)
            if key == "Vehicle.vehicle_list.list":
                listed |= set(_strings(val))
            elif isinstance(val, dict) and re.match(r"^Vehicle\.\w+_player$", str(val.get("$base") or "")):
                player_cars[key] = rel(y, root)
    for t in tweak_files:
        p = tweaksrc.parse_file(t)
        if p["error"]:
            continue
        for n, line in _tweak_gear_lists(t.read_text(encoding="utf-8", errors="replace")):
            gear_lists += 1
            gear_error(n, rel(t, root), line)
        for s, line in p["strings"]:
            if s.lower().endswith(R.RESOURCE_EXTS) and ("\\" in s or "/" in s):
                refs.setdefault(s, (rel(t, root), line))
        for name, r in tweaksrc.full_names(p).items():
            if r["base"] and re.match(r"^(Vehicle\.)?\w+_player$", r["base"]) and name.startswith("Vehicle."):
                player_cars[name] = rel(t, root)
    for car, f in sorted(player_cars.items()):
        if car not in listed:
            rep.add("warning", "VEHICLE-NOT-LISTED", f"{car} is based on a player car but is not appended to "
                    "Vehicle.vehicle_list.list, so the game will not offer it (add `Vehicle.vehicle_list.list: "
                    f"[!append {car}]`)", f)
    if player_cars:
        rep.done("vehicle records")
    if gear_lists:
        rep.done("vehicle gear lists")
    if not refs:
        return
    project: set[int] = set()
    src = root / "source" / "archive"
    if src.is_dir():
        project |= set(R.tree_hashes(src))
    for a in (root / "game").rglob("*.archive"):
        try:
            project |= set(read_archive(a, with_names=False).hashes)
        except ForgeError:
            pass
    pending = {s: v for s, v in refs.items() if resource_hash(s) not in project}
    if pending and not game:
        rep.gap("tweak resource paths", f"{len(pending)} path(s) not in this project; game not found to look further")
        return
    if pending:
        found = R.game_hashes(game)
        for s, (f, line) in sorted(pending.items()):
            if resource_hash(s) not in found:
                rep.add("warning", "TWEAK-RESOURCE", f"'{s}' is not in this project's source/archive or built archive, "
                        "nor in any game or installed archive", f, line)
    rep.done(f"tweak resource paths ({len(refs)})")


def _xl_check(files: list[Path], rep: Report, root: Path):
    for f in files:
        try:
            doc = parse_yaml(f) or {}
        except Exception as e:
            rep.add("error", "XL-YAML", f"does not parse: {str(e)[:300]}", rel(f, root))
            continue
        if not isinstance(doc, dict):
            rep.add("error", "XL-YAML", "top level must be a mapping (factories:, localization:, ...)", rel(f, root))
            continue
        arc_path = f.with_name(f.name[: -len(".xl")])
        factories = doc.get("factories") or []
        loc = doc.get("localization") or {}
        onscreens = (loc.get("onscreens") if isinstance(loc, dict) else None) or {}
        if not isinstance(factories, list) or not isinstance(onscreens, dict):
            rep.add("error", "XL-YAML", "factories must be a list of paths and localization.onscreens a mapping of "
                    "language to path", rel(f, root))
            continue
        # A language may list one file or several.
        paths = [str(p) for p in factories]
        for p in onscreens.values():
            paths += [str(x) for x in p] if isinstance(p, list) else [str(p)]
        if not arc_path.is_file():
            rep.gap(f"archive contents for {rel(f, root)}", "the .archive is not built yet (pack it with WolvenKit)")
            continue
        try:
            arc = read_archive(arc_path)
        except ForgeError as e:
            rep.add("error", "XL-ARCHIVE", str(e), rel(arc_path, root))
            continue
        for p in paths:
            if not arc.contains(p):
                rep.add("error", "XL-MISSING", f"'{p}' is not inside {arc_path.name}", rel(f, root))
    if files:
        rep.done("archivexl files")


def _xml_check(files: list[Path], rep: Report, root: Path):
    for f in files:
        try:
            tree = ET.parse(f)
        except ET.ParseError as e:
            rep.add("error", "INPUT-XML", f"not well-formed XML: {e}", rel(f, root))
            continue
        r = tree.getroot()
        if r.tag != "bindings":
            rep.add("error", "INPUT-ROOT", f"root element is <{r.tag}>, Input Loader expects <bindings>", rel(f, root))
        for ctx in r.iter("context"):
            if not ctx.get("name"):
                rep.add("error", "INPUT-CONTEXT", "<context> without name", rel(f, root))
    if files:
        rep.done("input xml")


def check_project(root: Path, game_arg: str | None = None, compile_scripts: bool = False) -> dict:
    rep = Report()
    m = load_manifest(root)
    if not SEMVER.match(m["version"]):
        rep.add("error", "MANIFEST-VERSION", f"version '{m['version']}' is not semantic (X.Y.Z)", "cpforge.json")
    if not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", m["id"]):
        rep.add("error", "MANIFEST-ID", "id must be letters, digits, underscore", "cpforge.json")
    rep.done("manifest")
    game_dir = root / "game"
    files = list(iter_files(game_dir)) if game_dir.is_dir() else []
    if not files:
        rep.add("error", "LAYOUT-EMPTY", "no files under game/")
    for f in files:
        r = f.relative_to(game_dir).as_posix()
        if not r.startswith(ALLOWED_ROOTS):
            rep.add("warning", "LAYOUT-ROOT", "file outside the usual game folders", "game/" + r)
        for s in scan_file(f, r):
            rep.add("error", "SECRET", f"looks like a {s['kind']} ({s['match']})", "game/" + r, s["line"])
    for f in iter_files(root / "source"):
        # Build output is skipped: a `build` folder inside source/, not one the project happens to live under.
        if "build" not in f.relative_to(root).parts:
            for s in scan_file(f, f.name):
                rep.add("warning", "SECRET-SOURCE", f"looks like a {s['kind']} in source/", rel(f, root), s["line"])
    rep.done("layout and secrets")
    for vf in m.get("version_files", []):
        found, why = read_version_mirror(root, vf)
        if found is None:
            rep.add("error" if why.startswith("pattern is not") else "warning",
                    "VERSION-FILE-MISSING" if why == "file not found" else "VERSION-PATTERN",
                    f"version mirror {vf.get('path')}: {why}; cpforge bump cannot keep it in step", "cpforge.json")
        elif found != m["version"]:
            rep.add("error", "VERSION-MISMATCH", f"{vf['path']} says {found}, cpforge.json says {m['version']}")
    rep.done("version mirrors")

    game = None
    try:
        game, _, _ = find_game(game_arg)
    except ForgeError as e:
        rep.gap("installed game", str(e))
    idx = idxmod.load(game, required=False) if game else None
    if game and not idx:
        rep.gap("hook targets and record types", "no index for this game version: run cpforge index")

    reds = [f for f in files if f.suffix == ".reds"]
    if reds:
        deps = [str(d) for d in (m.get("script_dependencies") or [])] + [str(r.get("id", "")) for r in m.get("requires", [])]
        for fnd in redscript.static_check(reds, idx, deps=deps):
            fnd["file"] = rel(Path(fnd["file"]), root)
            (rep.errors if fnd.pop("level") == "error" else rep.warnings).append(fnd)
        rep.done("redscript static" + (" + hook targets" if idx else ""))
        # A compile with script_dependencies never compiles @if(ModuleExists(...)) code against
        # the optional module it guards on, so errors hiding there pass unseen. Name that gap
        # instead of letting the compile look complete (cpforge knowledge redscript).
        compile_deps = {str(d).lower() for d in (m.get("script_dependencies") or [])}
        uncovered = [g for g in _module_guards(reds) if g.split(".")[0].lower() not in compile_deps]
        if uncovered:
            rep.gap("redscript compile against optional modules",
                    f"@if(ModuleExists(...)) guards {', '.join(uncovered)}, which the compile's "
                    f"script_dependencies ({', '.join(sorted(compile_deps)) or 'none'}) do not include: that code is "
                    "not compiled against them. Compile once more with them added, e.g. "
                    "cpforge compile --deps <OptionalFolder>,<script_dependencies>")
        if compile_scripts:
            if not game or os.name != "nt":
                rep.gap("redscript compile", "needs Windows and the installed game")
            else:
                res = redscript.compile_scripts(game, redscript.project_script_dirs(root), m["id"],
                                                m.get("script_dependencies") or [])
                for d in res["errors"]:
                    rep.add("error", "RS-COMPILE", d["message"] + (" " + " | ".join(d["detail"][:3]) if d["detail"] else ""),
                            d.get("file"), d.get("line"), compiler_code=d.get("code"))
                if res.get("missing_dependencies"):
                    rep.add("error", "RS-DEPS", "script dependencies not installed: " + ", ".join(res["missing_dependencies"]))
                if not res.get("ok") and not res["errors"] and not res.get("missing_dependencies"):
                    rep.add("error", "RS-COMPILER", res.get("hint") or "compiler failed without diagnostics",
                            log_tail=res.get("log_tail"), blocking_mods=res.get("blocking_mods") or None)
                rep.done("redscript compile (scc_lib" + (f" {res['compiler_version']}" if res.get("compiler_version")
                                                       else "") + ")")
                if res.get("warnings_note"):
                    rep.gap("redscript warnings", res["warnings_note"])
        else:
            rep.gap("redscript compile", "not requested (add --compile)")
    lua = [f for f in files if f.suffix == ".lua"]
    if lua:
        _lua_check(lua, rep, root)
    yamls = [f for f in files if f.suffix in (".yaml", ".yml") and "r6/tweaks" in f.as_posix()]
    if yamls:
        _tweak_check(yamls, rep, root, game, idx)
    red_tweaks = [f for f in files if f.suffix == ".tweak"]
    if red_tweaks:
        _red_tweak_check(red_tweaks, rep, root, game, idx, yamls)
    if yamls or red_tweaks:
        _tweak_resources_and_vehicles(yamls, red_tweaks, rep, root, game)
    _xl_check([f for f in files if f.name.endswith(".archive.xl")], rep, root)
    _xml_check([f for f in files if f.suffix == ".xml" and "r6/input" in f.as_posix()], rep, root)
    for info in [f for f in files if f.name == "info.json" and "/mods/" in "/" + f.relative_to(game_dir).as_posix()]:
        rep.done("redmod info.json")
        try:
            data = load_json(info)
        except (OSError, ValueError) as e:
            rep.add("error", "REDMOD-INFO", f"info.json is not valid JSON: {str(e)[:200]}", rel(info, root))
            continue
        if not isinstance(data, dict):
            rep.add("error", "REDMOD-INFO", "info.json must be a JSON object with name and version", rel(info, root))
            continue
        for k in ("name", "version"):
            if not data.get(k):
                rep.add("error", "REDMOD-INFO", f"info.json needs '{k}'", rel(info, root))
    for y in [f for f in files if f.suffix in (".yaml", ".yml") and "r6/audioware" in f.as_posix()]:
        rep.done("audioware manifests")
        try:
            doc = parse_yaml(y) or {}
        except Exception as e:
            rep.add("error", "AUDIOWARE-YAML", f"does not parse: {str(e)[:200]}", rel(y, root))
            continue
        sfx = (doc.get("sfx") or {}) if isinstance(doc, dict) else None
        if not isinstance(sfx, dict):
            rep.add("error", "AUDIOWARE-YAML", "expected a mapping with 'sfx:' mapping event names to entries",
                    rel(y, root))
            continue
        for key, entry in sfx.items():
            fname = entry.get("file") if isinstance(entry, dict) else None
            if fname and not (y.parent / fname).is_file():
                rep.add("warning", "AUDIOWARE-FILE", f"sfx '{key}': file '{fname}' not found next to the manifest", rel(y, root))
    if "red4ext" in m.get("kinds", []):
        dll = game_dir / "red4ext" / "plugins" / m["id"] / f"{m['id']}.dll"
        if not dll.is_file():
            rep.gap("red4ext plugin", "DLL not built yet: cpforge build")
    return {"project": m["id"], "version": m["version"], "ok": not rep.errors, "errors": rep.errors,
            "warnings": rep.warnings, "gaps": rep.gaps, "checked": rep.checked,
            "evidence": "tool-validated (static)" + (" + compile" if compile_scripts else "") + "; not a runtime test"}
