"""Nexus Mods page kit from the manifest and CHANGELOG.md. Writes files; never uploads."""
from __future__ import annotations

import re
from pathlib import Path

from .project import changelog_entries, load_manifest
from .util import KNOWLEDGE_DIR, load_json

INSTALL_HINT = {
    "r6/scripts": "redscript",
    "r6/tweaks": "TweakXL",
    "bin/x64/plugins/cyber_engine_tweaks/mods": "Cyber Engine Tweaks",
    "archive/pc/mod": "archive",
    "red4ext/plugins": "RED4ext",
    "r6/input": "Input Loader",
    "r6/audioware": "Audioware",
    "mods/": "REDmod",
}
PRIVATE = re.compile(r"[A-Za-z]:\\|\\Users\\|/Users/|/home/")


def _bullets(lines: list[str]) -> list[str]:
    """CHANGELOG bullets with wrapped continuation lines joined into one bullet.

    A bullet starts at a `-`/`*` line; an indented line continues the bullet it
    follows. Any other line (a heading such as `Fixed`) ends the bullet, so
    section names never leak into the previous bullet's text.
    """
    out: list[str] = []
    have_bullet = False
    for ln in lines:
        stripped = ln.strip()
        if stripped.startswith(("-", "*")):
            out.append(re.sub(r"^[-*]\s*", "", stripped))
            have_bullet = True
        elif stripped and ln[:1] in (" ", "\t") and have_bullet:
            out[-1] = out[-1] + " " + stripped
        elif stripped:
            have_bullet = False
    return out


def _requirements(m: dict) -> list[dict]:
    reg = {f["id"]: f for f in load_json(KNOWLEDGE_DIR / "frameworks.json")["frameworks"]}
    out = []
    for r in m.get("requires", []):
        fw = reg.get(r["id"], {})
        out.append({"name": fw.get("name", r["id"]), "url": fw.get("nexus") or fw.get("repo") or "",
                    "min": r.get("min", ""), "optional": bool(r.get("optional"))})
    return out


def kit(root: Path) -> dict:
    m = load_manifest(root)
    entries = changelog_entries(root)
    reqs = _requirements(m)
    out = root / "dist" / "nexus" / m["version"]
    out.mkdir(parents=True, exist_ok=True)
    surfaces = sorted({v for k, v in INSTALL_HINT.items() if (root / "game" / k).exists()})
    summary = m.get("nexus", {}).get("summary") or m.get("description", m["name"])
    current = next((e for e in entries if e["version"] == m["version"]), None)
    lines = [f"[size=5][b]{m['name']}[/b][/size]", "", summary, ""]
    bullets = _bullets(current["lines"]) if current else []
    if bullets:
        lines += [f"[size=4][b]What's new in {m['version']}[/b][/size]", "[list]"]
        lines += ["[*]" + b for b in bullets]
        lines += ["[/list]", ""]
    lines += ["[size=4][b]Requirements[/b][/size]", "[list]"]
    for r in reqs:
        label = r["name"] + (f" {r['min']}+" if r["min"] else "") + (" (optional)" if r["optional"] else "")
        lines.append(f"[*][url={r['url']}]{label}[/url]" if r["url"] else f"[*]{label}")
    lines += ["[/list]", "", "[size=4][b]Installation[/b][/size]",
              "Install with Vortex or Mod Organizer 2, or extract the archive into the game folder "
              "(the folder that contains bin and r6).", ""]
    if m.get("game_patch"):
        lines.append(f"Built for Cyberpunk 2077 {m['game_patch']}.")
    description = "\n".join(lines).rstrip() + "\n"
    changelog = "\n\n".join(f"{e['version']}\n" + "\n".join(e["lines"]) for e in entries) + "\n"
    file_desc = f"{m['name']} {m['version']}" + (f" - {bullets[0].strip()}" if bullets else "")
    files = {"description.bbcode": description, "changelog.txt": changelog, "file-description.txt": file_desc + "\n",
             "summary.txt": summary[:350] + "\n"}
    leaks = []
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        if PRIVATE.search(text):
            leaks.append(name)
    return {"folder": str(out), "files": sorted(files), "requirements": reqs, "surfaces": surfaces,
            "private_path_in": leaks, "changelog_versions": [e["version"] for e in entries],
            "note": "Review before pasting. The forge never uploads; publishing is your step."}
