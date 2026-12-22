"""Forge projects: manifest, scaffolding from templates, version bumps.

Project layout:
  cpforge.json   manifest (name, id, version, kinds, requirements, version files)
  game/          runtime files at their game-relative paths; this is what ships
  source/        anything that builds into game/ (C++ plugin, WolvenKit project)
  CHANGELOG.md   per-version notes (never packaged)
  dist/          packages, receipts, Nexus kit (git-ignored)
  .cpforge/      deploy receipts and backups (git-ignored)
"""
from __future__ import annotations

import datetime
import json
import re
import shutil
from pathlib import Path

from . import __version__
from .game import needed_for_patch, version_tuple
from .util import TEMPLATES_DIR, ForgeError, inside, load_json, save_json

MANIFEST = "cpforge.json"
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")
TEXT_SUFFIXES = {".reds", ".lua", ".yaml", ".yml", ".xl", ".xml", ".json", ".md", ".txt", ".cpp", ".hpp", ".h",
                 ".cmake", ".gitignore", ".tweak", ".csv", ".ini", ".bat", ".ps1"}


DEFAULT_PATCH = "2.51"  # newest patch the forge was checked against; used when no game is found


def _installed_patch() -> str:
    """The installed game's patch label for a new manifest (the Nexus kit prints it), else DEFAULT_PATCH."""
    try:
        from .game import find_game, game_version
        root = find_game(None)[0]
        return (game_version(root).get("patch") if root else None) or DEFAULT_PATCH
    except (ForgeError, OSError, KeyError, ValueError):
        return DEFAULT_PATCH


def make_id(name: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", name)
    ident = "".join(p[:1].upper() + p[1:] for p in parts)
    if not ident:
        raise ForgeError(f"cannot make a mod id from '{name}'", "use letters or digits in the name")
    if ident[0].isdigit():
        ident = "Mod" + ident
    return ident


def templates() -> dict[str, dict]:
    out = {}
    for d in sorted(TEMPLATES_DIR.iterdir()):
        meta = d / "template.json"
        if meta.is_file():
            info = load_json(meta)
            info["path"] = d
            out[d.name] = info
    return out


def find_project(start: str | Path | None) -> Path:
    p = Path(start or ".").resolve()
    for cand in [p, *p.parents]:
        if (cand / MANIFEST).is_file():
            return cand
    raise ForgeError(f"no {MANIFEST} in {p} or its parents", "run inside a project, pass --project, or create one: cpforge new")


def load_manifest(root: Path) -> dict:
    m = load_json(root / MANIFEST)
    for key in ("name", "id", "version"):
        if not m.get(key):
            raise ForgeError(f"{MANIFEST} is missing '{key}'")
    return m


# Free-text values land inside string literals; each file type gets its own escaping so a name
# with quotes or backslashes still gives valid JSON, Lua and redscript.
FREE_TEXT = ("NAME", "DESCRIPTION", "AUTHOR")


def _escape(value: str, suffix: str) -> str:
    if suffix == ".json":
        return json.dumps(value)[1:-1]
    if suffix in (".lua", ".reds", ".cpp", ".hpp", ".h"):
        out = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
        return out.replace("'", "\\'") if suffix == ".lua" else out
    return value.replace("\n", " ")


def _render(text: str, values: dict, suffix: str = "") -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", _escape(v, suffix) if k in FREE_TEXT else v)
    return text


def new_project(name: str, kinds: list[str], out_dir: Path, author: str = "", description: str = "",
                force: bool = False) -> dict:
    available = templates()
    unknown = [k for k in kinds if k not in available]
    if unknown:
        raise ForgeError(f"unknown template(s): {', '.join(unknown)}", "available: " + ", ".join(available))
    root = out_dir
    if root.exists() and any(root.iterdir()) and not force:
        raise ForgeError(f"{root} is not empty", "choose an empty folder or pass --force to add files to it")
    manifest_path = root / MANIFEST
    existing = load_manifest(root) if manifest_path.is_file() else None
    # Adding kinds to an existing project keeps its identity: files are named after the manifest's id.
    if existing:
        name, ident = existing["name"], existing["id"]
        author = author or existing.get("author", "")
        description = description or existing.get("description", "")
        version = existing["version"]
    else:
        ident, version = make_id(name), "0.1.0"
    values = {"NAME": name, "ID": ident, "AUTHOR": author or "Unknown", "VERSION": version,
              "YEAR": str(datetime.date.today().year), "DESCRIPTION": description or name,
              "ID_LOWER": ident.lower(), "FORGE_VERSION": __version__}
    written, skipped = [], []
    requires: dict[str, dict] = {}
    version_files: list[dict] = []
    for kind in kinds:
        tdir: Path = available[kind]["path"]
        for src in sorted(tdir.rglob("*")):
            if src.is_dir() or src.name == "template.json":
                continue
            relp = src.relative_to(tdir).as_posix().replace("__ID__", ident)
            dest = root / relp
            if dest.exists():
                skipped.append(relp)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            if src.suffix.lower() in TEXT_SUFFIXES or src.name in (".gitignore",):
                dest.write_text(_render(src.read_text(encoding="utf-8"), values, src.suffix.lower()),
                                encoding="utf-8", newline="\n")
            else:
                shutil.copy2(src, dest)
            written.append(relp)
        for r in available[kind].get("requires", []):
            requires.setdefault(r["id"], r)
        for vf in available[kind].get("version_files", []):
            version_files.append({"path": vf["path"].replace("__ID__", ident), "pattern": vf["pattern"]})
    # A template's minimum is raised to the first release that runs on the project's game patch.
    patch = (existing or {}).get("game_patch") or _installed_patch()
    for r in list(requires.values()):
        need = needed_for_patch(r["id"], patch)
        if need and version_tuple(r.get("min")) < version_tuple(need):
            requires[r["id"]] = {**r, "min": need}
    if existing:
        manifest = existing
        manifest["kinds"] = sorted(set(manifest.get("kinds", [])) | set(kinds))
        have = {r["id"] for r in manifest.get("requires", [])}
        manifest.setdefault("requires", []).extend(r for r in requires.values() if r["id"] not in have)
        have_vf = {(v.get("path"), v.get("pattern")) for v in manifest.get("version_files", [])}
        manifest.setdefault("version_files", []).extend(
            v for v in version_files if (v["path"], v["pattern"]) not in have_vf)
    else:
        manifest = {"schema": 1, "name": name, "id": ident, "version": "0.1.0", "author": values["AUTHOR"],
                    "description": values["DESCRIPTION"], "kinds": kinds, "game_patch": patch,
                    "requires": list(requires.values()), "script_dependencies": [],
                    "version_files": version_files, "nexus": {"mod_id": None, "summary": ""},
                    "created_with": f"cpforge {__version__}"}
    save_json(manifest_path, manifest)
    for extra, body in ((".gitignore", "dist/\n.cpforge/\nsource/red4ext/build/\n*.log\n"),
                        ("CHANGELOG.md", f"# Changelog\n\n## 0.1.0 - {datetime.date.today().isoformat()}\n- First version.\n")):
        p = root / extra
        if not p.exists():
            p.write_text(body, encoding="utf-8", newline="\n")
            written.append(extra)
    return {"project": str(root), "id": ident, "kinds": manifest["kinds"], "written": written, "skipped": skipped,
            "next": ["cpforge check --project " + str(root), "cpforge package --project " + str(root)]}


def read_version_mirror(root: Path, vf: dict) -> tuple[str | None, str]:
    """(version found, "") or (None, why it could not be read) for one manifest version_files entry."""
    try:
        p = inside(root, vf.get("path") or "", "version_files path")
    except ForgeError:
        return None, "path is outside the project"
    if not vf.get("path") or not p.is_file():
        return None, "file not found"
    try:
        rx = re.compile(vf.get("pattern", ""))
    except re.error as e:
        return None, f"pattern is not a valid regular expression ({e})"
    if "v" not in rx.groupindex:
        return None, "pattern is not usable: it has no (?P<v>...) group"
    hit = rx.search(p.read_text(encoding="utf-8", errors="replace"))
    if not hit:
        return None, "pattern no longer matches the file"
    return hit.group("v"), ""


def bump(root: Path, part: str) -> dict:
    m = load_manifest(root)
    old = m["version"]
    mm = SEMVER.match(old)
    if SEMVER.match(part):
        new = part
    elif mm and part in ("major", "minor", "patch"):
        a, b, c = (int(x) for x in mm.groups())
        new = {"major": f"{a + 1}.0.0", "minor": f"{a}.{b + 1}.0", "patch": f"{a}.{b}.{c + 1}"}[part]
    else:
        raise ForgeError(f"cannot bump '{old}' with '{part}'", "use major, minor, patch or an explicit X.Y.Z")
    changed = []
    # Keep the last good package before the version moves.
    kept, pruned = None, []
    dist = root / "dist"
    old_zip = dist / f"{m['id']}-{old}.zip"
    if old_zip.is_file():
        kg = dist / "known-good"
        kg.mkdir(parents=True, exist_ok=True)
        shutil.copy2(old_zip, kg / old_zip.name)
        kept = str(kg / old_zip.name)
        # One rollback: the package just kept replaces the ones kept by earlier bumps.
        pruned = prune_packages(kg, m["id"], keep={old})
    skipped = []
    for vf in m.get("version_files", []):
        found, why = read_version_mirror(root, vf)
        if found is None:
            skipped.append({"path": vf.get("path"), "why": why})
            continue
        p = inside(root, vf["path"], "version_files path")
        text = p.read_text(encoding="utf-8")
        hit = re.compile(vf["pattern"]).search(text)
        text = text[: hit.start("v")] + new + text[hit.end("v"):]
        p.write_text(text, encoding="utf-8", newline="\n")
        changed.append(vf["path"])
    m["version"] = new
    save_json(root / MANIFEST, m)
    changed.append(MANIFEST)
    cl = root / "CHANGELOG.md"
    if cl.is_file():
        text = cl.read_text(encoding="utf-8")
        if f"## {new}" not in text:
            head = f"## {new} - {datetime.date.today().isoformat()}\n- \n\n"
            idx = text.find("## ")
            text = text[:idx] + head + text[idx:] if idx >= 0 else text + "\n" + head
            cl.write_text(text, encoding="utf-8", newline="\n")
            changed.append("CHANGELOG.md")
    out = {"old": old, "new": new, "changed": changed, "known_good": kept, "pruned": pruned, "skipped": skipped,
           "next": f"write the CHANGELOG.md entry, cpforge verify, cpforge package, then commit and `git tag v{new}`"}
    if skipped:
        out["warning"] = "some version mirrors were not updated: fix their path or pattern in cpforge.json"
    return out


PACKAGE_FILE = r"-(\d+\.\d+\.\d+[^/\\]*?)(?:\.zip|\.zip\.sha256|\.receipt\.json)$"


def prune_packages(folder: Path, mod_id: str, keep: set[str]) -> list[str]:
    """Delete this mod's package files (<id>-<version>.zip, .zip.sha256, .receipt.json) of versions not in keep.

    Only files the forge names this way are touched; returns what was removed.
    """
    removed = []
    rx = re.compile("^" + re.escape(mod_id) + PACKAGE_FILE)
    for f in sorted(folder.iterdir()) if folder.is_dir() else []:
        hit = rx.match(f.name) if f.is_file() else None
        if hit and hit.group(1) not in keep:
            f.unlink()
            removed.append(f.name)
    return removed


def _git(root: Path, *args: str) -> tuple[int, str]:
    import subprocess
    try:
        p = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)
    return p.returncode, (p.stdout + p.stderr).strip()


def git_start(root: Path, name: str) -> dict:
    """Start the project as a Git repository with a first commit (one source tree; releases are tags).

    Left alone when the folder already belongs to a repository. Every outcome is
    reported; none of them fails `cpforge new`.
    """
    code, out = _git(root, "rev-parse", "--is-inside-work-tree")
    if code == 127:
        return {"started": False, "why": "git was not found on PATH", "fix": "install Git, then: git init"}
    if code == 0 and out.splitlines()[-1:] == ["true"]:
        return {"started": False, "why": "the folder is already inside a Git repository"}
    code, out = _git(root, "init", "--quiet")
    if code != 0:
        return {"started": False, "why": out[-200:]}
    _git(root, "add", "-A")
    code, out = _git(root, "commit", "--quiet", "-m", f"Start {name} (cpforge {__version__})")
    if code != 0:
        return {"started": True, "committed": False, "why": out[-200:],
                "fix": 'set git user.name and user.email, then: git commit -m "Start"'}
    return {"started": True, "committed": True}


def git_state(root: Path) -> dict | None:
    """Commit and cleanliness of the project's repository for a build receipt; None when it has none."""
    code, top = _git(root, "rev-parse", "--show-toplevel")
    if code != 0 or not top or Path(top.splitlines()[-1]).resolve() != Path(root).resolve():
        return None  # no repository of its own (a parent's repository says nothing about this project)
    code, head = _git(root, "rev-parse", "HEAD")
    _, dirty = _git(root, "status", "--porcelain")
    return {"commit": head if code == 0 else None, "clean": not dirty}


def changelog_entries(root: Path) -> list[dict]:
    cl = root / "CHANGELOG.md"
    if not cl.is_file():
        return []
    out, cur = [], None
    for line in cl.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^##\s+v?(\d+\.\d+\.\d+\S*)(?:\s*[-(]\s*(.*?)\)?)?\s*$", line)
        if m:
            cur = {"version": m.group(1), "date": (m.group(2) or "").strip(), "lines": []}
            out.append(cur)
        elif cur is not None and line.strip():
            cur["lines"].append(line.rstrip())
    return out
