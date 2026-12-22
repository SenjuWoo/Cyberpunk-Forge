"""Fleet standard checks: bounded listings, doctor warnings and skill drift, the 2.51 patch label,
documented files that ship, the companion manifest, and the public-text guard."""
from __future__ import annotations

import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from cpforge import doctor, game, index  # noqa: E402
from test_cpforge import make_game, run_cli  # noqa: E402

CEILING = 8 * 1024


def cli(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    e = dict(os.environ, PYTHONIOENCODING="utf-8", **(env or {}))
    e["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src")] + ([e["PYTHONPATH"]] if e.get("PYTHONPATH") else []))
    return subprocess.run([sys.executable, "-m", "cpforge", *args], cwd=ROOT, env=e, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300, stdin=subprocess.DEVNULL)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


HAS_GIT = bool(shutil.which("git")) and (ROOT / ".git").exists()


class ListingTests(unittest.TestCase):
    def test_default_listings_stay_under_the_byte_ceiling(self):
        with tempfile.TemporaryDirectory(prefix="cpforge-test-") as td:
            for args in (["capabilities"], ["doctor"], ["templates"], ["knowledge"], ["facts"], ["api", "versions"],
                         ["plan", "make a drivable car with working headlights"]):
                r = cli(*args, env={"CPFORGE_HOME": td})
                self.assertIn(r.returncode, (0, 1), f"{args}: {r.stdout[:300]} {r.stderr[:300]}")
                size = len(r.stdout.encode("utf-8"))
                self.assertLess(size, CEILING, f"{' '.join(args)} printed {size} bytes")
                self.assertEqual(r.stdout.count("\n"), 1, f"{args}: piped output is one compact line")

    def test_capabilities_is_brief_and_full_lists_options(self):
        brief = json.loads(cli("capabilities").stdout)
        self.assertLess(len(json.dumps(brief, separators=(",", ":"))), 6000)
        self.assertTrue(all("args" not in c for c in brief["commands"]))
        self.assertIn("--full", brief["more"])
        api = next(c for c in brief["commands"] if c["command"] == "api")
        self.assertEqual(api["requires"], ["action", "query*"])
        full = json.loads(cli("capabilities", "--full").stdout)
        api = next(c for c in full["commands"] if c["command"] == "api")
        names = [a["name"] for a in api["args"]]
        self.assertIn("--limit", names)
        self.assertNotIn("--pick", names)  # global options are listed once, under "global"

    def test_usage_error_under_json_is_one_envelope(self):
        for args, nxt in ((["chekc", "--json"], "cpforge check --help"), (["--json"], "cpforge doctor"),
                          (["api", "nope", "--json"], "cpforge api --help")):
            r = cli(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertEqual(r.stderr, "", args)
            doc = json.loads(r.stdout)
            for k in ("error", "fix", "next"):
                self.assertTrue(doc.get(k), f"{args}: no {k}")
            self.assertEqual(doc["next"], nxt)

    def test_help_and_version_start_nothing(self):
        for args in (["--help"], ["doctor", "--help"], ["--version"]):
            r = cli(*args)
            self.assertEqual((r.returncode, r.stderr), (0, ""), args)


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cpforge-test-"))
        self.game = make_game(self.tmp / "Cyberpunk 2077")
        self.user = self.tmp / "user"
        self.env = mock.patch.dict(os.environ, {"CPFORGE_HOME": str(self.tmp / "home"), "CP2077_ROOT": str(self.game),
                                                "USERPROFILE": str(self.user)})
        self.env.start()
        index._CACHE.clear()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sections(self, rep):
        return [w["section"] for w in rep["warnings"]]

    def test_missing_index_is_a_warning_not_a_problem(self):
        code, rep = run_cli("doctor")
        self.assertEqual((code, rep["ok"], rep["problems"]), (0, True, []))
        w = next(w for w in rep["warnings"] if w["section"] == "game.index")
        self.assertEqual(w["fix"], "cpforge index")
        index.build(self.game)
        index._CACHE.clear()
        self.assertNotIn("game.index", self.sections(run_cli("doctor")[1]))

    def test_missing_game_is_a_named_warning(self):
        with mock.patch.dict(os.environ, {"CP2077_ROOT": ""}), mock.patch.object(game, "candidates", lambda: []):
            code, rep = run_cli("doctor")
        self.assertEqual(code, 0)
        self.assertIn("game", self.sections(rep))

    def test_unknown_build_takes_the_patch_from_the_exe(self):
        with mock.patch.object(game, "file_version", lambda p: "3.0.99.1"), \
                mock.patch.object(game, "product_version", lambda p: "2.6"):
            v = game.game_version(self.game)
        self.assertEqual((v["patch"], v["patch_source"], v["note"]), ("2.6", "exe", None))
        with mock.patch.object(game, "file_version", lambda p: "3.0.99.1"), \
                mock.patch.object(game, "product_version", lambda p: None):
            v = game.game_version(self.game)
            self.assertIsNone(v["patch"])
            self.assertIn("facts.json", v["note"])
            self.assertIn("game.version", self.sections(doctor.run()[0]))
        with mock.patch.object(game, "file_version", lambda p: "3.0.88.65183"):
            self.assertEqual(game.game_version(self.game)["patch"], "2.51")

    def test_frameworks_older_than_the_game_patch_are_a_warning(self):
        # After a game update the old loaders are still installed, so "installed" alone read as healthy.
        for rel in ("red4ext/RED4ext.dll", "red4ext/plugins/ArchiveXL/ArchiveXL.dll"):
            (self.game / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.game / rel).write_bytes(b"")

        def versions(exe, red4ext):
            return lambda p: {"Cyberpunk2077.exe": exe, "RED4ext.dll": red4ext, "ArchiveXL.dll": "1.29.0.40000"}.get(p.name)

        def warned(exe, red4ext):
            with mock.patch.object(game, "file_version", versions(exe, red4ext)):
                return next((w for w in doctor.run()[0]["warnings"] if w["section"] == "game.frameworks.patch"), None)

        w = warned("3.0.88.65183", "1.31.1.0")
        self.assertIn("red4ext 1.31.1.0 (needs 1.32.0)", w["warning"])
        self.assertNotIn("archivexl", w["warning"])
        self.assertIsNone(warned("3.0.88.65183", "1.32.0.0"))
        self.assertIsNone(warned("3.0.88.46235", "1.31.1.0"), "2.5 runs RED4ext 1.31")

    def test_new_project_requires_versions_that_run_on_its_patch(self):
        from cpforge import project
        for exe, want in (("3.0.88.65183", "1.29.0"), ("3.0.88.46235", "1.28.0")):
            with mock.patch.object(game, "file_version", lambda p, exe=exe: exe):
                project.new_project("Patch Mod", ["archivexl"], self.tmp / exe)
            m = json.loads((self.tmp / exe / "cpforge.json").read_text(encoding="utf-8"))
            self.assertEqual({r["id"]: r["min"] for r in m["requires"]}["archivexl"], want)

    def test_new_project_records_the_installed_patch(self):
        from cpforge import project
        with mock.patch.object(game, "file_version", lambda p: "3.0.99.1"), \
                mock.patch.object(game, "product_version", lambda p: "2.6"):
            project.new_project("Patch Mod", ["redscript"], self.tmp / "a")
        self.assertEqual(json.loads((self.tmp / "a/cpforge.json").read_text(encoding="utf-8"))["game_patch"], "2.6")
        with mock.patch.dict(os.environ, {"CP2077_ROOT": ""}), mock.patch.object(game, "candidates", lambda: []):
            project.new_project("Patch Mod", ["redscript"], self.tmp / "b")
        self.assertEqual(json.loads((self.tmp / "b/cpforge.json").read_text(encoding="utf-8"))["game_patch"],
                         project.DEFAULT_PATCH)

    def test_skill_copies_are_compared_by_content(self):
        src = ROOT / "skills" / doctor.SKILL
        claude, agents, absent = self.user / ".claude/skills", self.user / ".agents/skills", self.user / ".x/skills"
        shutil.copytree(src, claude / doctor.SKILL)
        agents.mkdir(parents=True)
        rows = {Path(r["path"]).parent: r for r in doctor.skill_copies(src, [claude, agents, absent])}
        self.assertEqual(rows[claude]["status"], "ok")
        self.assertEqual(rows[agents]["status"], "missing")
        self.assertNotIn(absent, rows)
        f = claude / doctor.SKILL / "SKILL.md"
        f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))  # same text, other bytes: still drift
        self.assertEqual(doctor.skill_copies(src, [claude])[0], {"path": str(claude / doctor.SKILL), "status": "drift",
                                                                 "differ": ["skill.md"]})
        rep = doctor.run()[0]
        self.assertTrue(rep["ok"])
        self.assertIn("skills", self.sections(rep))

    def test_configured_path_that_is_gone_is_a_warning(self):
        with mock.patch.dict(os.environ, {"WOLVENKIT_CLI": str(self.tmp / "gone" / "WolvenKit.CLI.exe"),
                                          "CYBERPUNK2077_ROOT": str(self.tmp / "gone")}):
            rep = doctor.run()[0]
        text = json.dumps([w for w in rep["warnings"] if w["section"] == "config"])
        self.assertIn("WOLVENKIT_CLI", text)
        self.assertIn("CYBERPUNK2077_ROOT", text)
        self.assertTrue(rep["ok"])


DOC_FILES = ("AGENTS.md", "README.md", "CLAUDE.md", "skills/cyberpunk-forge/SKILL.md")
TOP_DIRS = ("src/", "tests/", "tools/", "skills/", "docs/", ".github/")
ROOT_FILE = re.compile(r"^(?:[A-Z][A-Z_-]+\.md|[\w-]+\.(?:ps1|cmd|bat)|forge_mcp\.py|pyproject\.toml|uabs-companion\.json)$")


def documented_files() -> set[str]:
    """Repository files the agent docs, README and skill name in backticks or links."""
    names = set()
    for doc in DOC_FILES:
        text = (ROOT / doc).read_text(encoding="utf-8")
        for tok in re.findall(r"`([^`\s]+)`|\]\(([^)\s#]+)\)", text):
            tok = (tok[0] or tok[1]).rstrip("/.,")
            if tok.startswith(TOP_DIRS) and "<" not in tok and "*" not in tok:
                names.add(tok)
            elif ROOT_FILE.match(tok):
                names.add(tok)
    return names


class ShipTests(unittest.TestCase):
    @unittest.skipUnless(HAS_GIT, "needs a Git checkout")
    def test_every_documented_file_is_tracked_and_exported(self):
        names = documented_files()
        self.assertIn("forge_mcp.py", names)
        self.assertIn("QUALITY.md", names)
        tracked = set(git("ls-files").splitlines())
        for n in sorted(names):
            hit = n in tracked or any(t.startswith(n.rstrip("/") + "/") for t in tracked)
            self.assertTrue(hit, f"{n} is named in the docs but not tracked, so the release zip lacks it")
        attrs = git("check-attr", "export-ignore", "--", *sorted(names))
        self.assertNotIn(": set", attrs)

    def test_claude_md_is_the_pointer_and_agents_holds_the_contract(self):
        self.assertEqual((ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLess(len(agents.encode("utf-8")), 6 * 1024)
        self.assertIn("## Agent contract", agents)
        skill = (ROOT / "skills/cyberpunk-forge/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("Agent contract", skill)
        self.assertNotIn("``", agents + skill)

    def test_companion_doctor_names_the_forge_launcher(self):
        m = json.loads((ROOT / "uabs-companion.json").read_text(encoding="utf-8"))["entry"]
        argv = m["doctor"]["entrypoint"]
        launchers = {x["name"]: x["launcher"] for x in m["launch"]}
        self.assertIn(argv[0], launchers)
        self.assertTrue((ROOT / launchers[argv[0]]).is_file())
        self.assertEqual(m["capabilities"]["mcp"], (ROOT / "forge_mcp.py").is_file())


class PublicTextTests(unittest.TestCase):
    """Tracked text names only SenjuWoo: no personal name, user name, home path or drive layout."""

    @unittest.skipUnless(HAS_GIT, "needs a Git checkout")
    def test_tracked_text_has_no_personal_details(self):
        words = set()
        for v in (os.environ.get("USERNAME"), os.environ.get("USER"), Path.home().name, getpass.getuser(),
                  git("config", "user.name").strip(), git("config", "user.email").split("@")[0].strip()):
            if v and len(v) >= 3 and "senjuwoo" not in v.lower() and v.lower() not in ("runner", "runneradmin", "root"):
                words.add(v.lower())
        patterns = [re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!Public\b|Default\b|<)[A-Za-z]", re.I),
                    re.compile(r"(?<![\w$])/(?:home|Users)/[A-Za-z]"),
                    re.compile(r"\b[D-Z]:[\\/]+[A-Za-z]{2,}")]
        patterns += [re.compile(r"\b" + re.escape(w) + r"\b", re.I) for w in words]
        bad = []
        for name in git("ls-files").splitlines():
            p = ROOT / name
            if p.suffix.lower() in (".png", ".wav", ".ico") or not p.is_file():
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            for pat in patterns:
                m = pat.search(text)
                if m:
                    bad.append(f"{name}: {m.group(0)!r}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
