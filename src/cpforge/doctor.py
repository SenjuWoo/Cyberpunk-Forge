"""Health check. CLI health, forge payload, game discovery and toolchain are separate sections."""
from __future__ import annotations

import json
import os
import platform
import sys
from pathlib import Path

from . import __version__
from . import index as idxmod
from .game import find_game, frameworks, game_version, inventory, tools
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


def run(game_arg: str | None = None, require_game: bool = False) -> tuple[dict, int]:
    report: dict = {"forge": {"version": __version__, "python": platform.python_version(), "platform": sys.platform,
                              "home": str(home_dir())}}
    problems = []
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
        fws = frameworks(root)
        missing_core = [f["id"] for f in fws if f["id"] in CORE and not f["installed"]]
        # The header only: the index sections are megabytes the doctor has no use for.
        meta = idxmod.read_meta(idxmod.index_dir(root))
        if meta and meta.get("schema") == idxmod.INDEX_SCHEMA:
            index = {"built": meta["built"], "counts": meta["counts"]}
            stale = idxmod.staleness(root, meta)
            if stale:
                index.update(stale=stale, fix="cpforge index")
        else:
            index = {"built": None, "fix": "cpforge index"}
        report["game"] = {"status": "ok" if not missing_core else "warn", "root": str(root), "found_by": how,
                          "version": game_version(root), "frameworks": fws, "missing_core": missing_core,
                          "index": index, "inventory": inventory(root)}
    # 4. tools (optional; a missing one only limits what can be checked)
    report["tools"] = tools()
    report["tools_note"] = "optional: WolvenKit CLI packs archives, luajit/luac checks Lua syntax, CMake builds RED4ext plugins"
    if os.name != "nt":
        report["tools_note"] += "; redscript compile and file versions need Windows"
    report["problems"] = problems
    report["ok"] = not problems
    return report, (0 if not problems else 1)
