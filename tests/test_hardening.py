"""0.8.0 audit regressions: path confinement, uncut diffs, JSON usage errors, caches, pruning, verify."""
from __future__ import annotations

import gzip
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cpforge import ROOT, Base, run_cli  # noqa: E402

from cpforge import cli, deploy, doctor, index, package, project, tweakdb, util  # noqa: E402


def raw_cli(*argv) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class UsageTests(Base):
    def test_wrong_command_lines_answer_in_json_with_a_way_forward(self):
        code, out, err = raw_cli("docter")
        d = json.loads(out)
        self.assertEqual((code, err), (2, ""))
        self.assertEqual(d["did_you_mean"][0], "doctor")
        self.assertIn("cpforge doctor --help", d["fix"])
        code, out, err = raw_cli("api")
        d = json.loads(out)
        self.assertEqual((code, err), (2, ""))
        self.assertIn("usage: cpforge api", d["usage"])
        self.assertIn("cpforge api --help", d["fix"])
        code, out, err = raw_cli()
        self.assertEqual((code, err), (2, ""))
        self.assertIn("capabilities", json.loads(out)["fix"])

    def test_pick_and_compact(self):
        code, out, _ = raw_cli("hash", "base\\x.mesh", "--pick", "hashes.0.fnv1a64", "--compact")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), f"{util.resource_hash('base/x.mesh'):016x}")
        self.assertNotIn("\n", out.strip())
        code, d = run_cli("doctor", "--pick", "forge.version,payload.status")
        self.assertEqual(d, {"forge.version": cli.__version__, "payload.status": "ok"})
        code, d = run_cli("doctor", "--pick", "game.nope")
        self.assertEqual(code, 2)
        self.assertIn("game has: status", d["fix"])  # the keys that do exist are listed

    def test_log_keeps_the_error_and_stays_bounded(self):
        run_cli("knowledge", "no-such-doc")
        log = self.home / "logs" / "cpforge.log"
        last = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(last["exit"], 2)
        self.assertIn("no-such-doc", last["error"])
        log.write_bytes(b"x" * (cli.LOG_LIMIT + 1))
        run_cli("templates")
        self.assertLess(log.stat().st_size, 1000)
        self.assertTrue((self.home / "logs" / "cpforge.log.1").is_file())

    def test_startup_imports_nothing_a_command_does_not_need(self):
        code = ("import sys; import cpforge.cli; print([m for m in ('yaml', 'traceback', 'hashlib', 'gzip', "
                "'subprocess', 'difflib', 'cpforge.index', 'cpforge.tweakdb', 'cpforge.game') if m in sys.modules])")
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
        self.assertEqual(r.stdout.strip(), "[]", r.stderr)


class PathConfinementTests(Base):
    def new(self):
        out = self.tmp / "proj"
        project.new_project("Test Mod", ["redscript"], out)
        return out

    def test_receipt_cannot_reach_outside_the_game_or_project(self):
        out = self.new()
        deploy.deploy(out, self.game)
        victim = self.tmp / "victim.txt"
        victim.write_text("keep me", encoding="utf-8")
        payload = self.tmp / "payload.txt"
        payload.write_text("planted", encoding="utf-8")
        receipt = out / deploy.RECEIPT
        r = json.loads(receipt.read_text(encoding="utf-8"))
        r["files"].append({"path": "../victim.txt", "sha256": util.sha256_file(victim), "backup": None})
        receipt.write_text(json.dumps(r), encoding="utf-8")
        code, d = run_cli("undeploy", "--project", str(out))
        self.assertEqual(code, 2, d)
        self.assertIn("outside", d["error"])
        self.assertEqual(victim.read_text(encoding="utf-8"), "keep me")
        self.assertTrue((self.game / "r6/scripts/TestMod/TestMod.reds").is_file())  # nothing was half done
        # A backup outside the project's own backup folder is never copied into the game.
        r["files"][-1] = {"path": "r6/scripts/Planted.reds", "sha256": "0" * 64, "backup": str(payload)}
        receipt.write_text(json.dumps(r), encoding="utf-8")
        u = deploy.undeploy(out)
        self.assertFalse((self.game / "r6/scripts/Planted.reds").exists())
        self.assertEqual(u["backups_missing"][0]["path"], "r6/scripts/Planted.reds")

    def test_undeploy_restores_originals_after_the_project_moved(self):
        out = self.new()
        target = self.game / "r6/scripts/TestMod/TestMod.reds"
        target.parent.mkdir(parents=True)
        target.write_text("ORIGINAL", encoding="utf-8")
        deploy.deploy(out, self.game, force=True)
        receipt = out / deploy.RECEIPT
        r = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertFalse(Path(r["files"][0]["backup"]).is_absolute())
        # A receipt written before 0.8.0 holds the absolute path of the old location.
        r["files"][0]["backup"] = str(out / r["files"][0]["backup"])
        receipt.write_text(json.dumps(r), encoding="utf-8")
        moved = self.tmp / "renamed project"
        out.rename(moved)
        u = deploy.undeploy(moved)
        self.assertEqual(u["restored"], ["r6/scripts/TestMod/TestMod.reds"])
        self.assertEqual(target.read_text(encoding="utf-8"), "ORIGINAL")

    def test_bump_does_not_follow_a_version_file_out_of_the_project(self):
        out = self.new()
        outside = self.tmp / "outside.txt"
        outside.write_text('version = "0.1.0"', encoding="utf-8")
        m = json.loads((out / "cpforge.json").read_text(encoding="utf-8"))
        m["version_files"] = [{"path": "../outside.txt", "pattern": r'version = "(?P<v>[^"]+)"'}]
        (out / "cpforge.json").write_text(json.dumps(m), encoding="utf-8")
        b = project.bump(out, "patch")
        self.assertEqual(b["skipped"][0]["why"], "path is outside the project")
        self.assertEqual(outside.read_text(encoding="utf-8"), 'version = "0.1.0"')


class DiffTests(Base):
    def test_limit_shortens_the_printout_not_the_hook_check(self):
        index.build(self.game)
        index._CACHE.clear()
        (self.home / "index" / "unknown").rename(self.home / "index" / "3.0.80.51928")
        script = self.game / "tools/redmod/scripts/core/player.script"
        text = script.read_text(encoding="utf-8")
        text = text.replace("\tpublic const function GetHealth() : Float\n\t{\n\t\treturn m_health;\n\t}\n", "")
        text = text.replace("\tvar m_health : Float;\n", "").replace(
            "\tprotected event OnAction( action : ListenerAction, consumer : ListenerActionConsumer )\n\t{\n\t}\n", "")
        script.write_text(text, encoding="utf-8")
        index.build(self.game)
        index._CACHE.clear()
        (self.home / "index" / "unknown").rename(self.home / "index" / "3.0.88.46235")
        out = self.tmp / "proj"
        project.new_project("Hook Mod", ["redscript"], out, "T", "d")
        (out / "game/r6/scripts/HookMod/Hooks.reds").write_text(
            "@wrapMethod(PlayerPuppet)\nprotected cb func OnAction(action: ListenerAction, consumer: ListenerActionConsumer) "
            "-> Bool {\n  return wrappedMethod(action, consumer);\n}\n", encoding="utf-8")
        code, r = run_cli("api", "diff", "3.0.80.51928", "3.0.88.46235", "--project", str(out), "--limit", "1")
        self.assertEqual(r["summary"]["members_removed"], 3)
        self.assertEqual(len(r["members_removed"]), 1)
        self.assertNotIn("OnAction", [m["member"] for m in r["members_removed"]])  # cut from the printout ...
        self.assertEqual([h["member"] for h in r["project_hooks_affected"]], ["OnAction"])  # ... still found
        self.assertEqual(code, 1)


class IndexStorageTests(Base):
    def test_sections_load_on_demand_and_a_schema_3_file_is_converted(self):
        built = index.build(self.game)
        d = index.index_dir(self.game)
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["api.json.gz", "meta.json", "tweaks.json.gz"])
        index._CACHE.clear()
        idx = index.load(self.game)
        self.assertNotIn("api", dict.keys(idx))  # nothing big read yet
        self.assertIn("PlayerPuppet", idx["api"]["classes"])
        # Back to the single file 0.7 wrote.
        legacy = {k: built[k] for k in built}
        legacy["schema"] = 3
        shutil.rmtree(d)
        d.mkdir(parents=True)
        with gzip.open(d / "index.json.gz", "wt", encoding="utf-8") as f:
            json.dump(legacy, f)
        index._CACHE.clear()
        code, r = run_cli("api", "class", "PlayerPuppet")
        self.assertEqual(code, 0, r)
        self.assertFalse((d / "index.json.gz").exists())
        self.assertTrue((d / "meta.json").is_file())

    def test_doctor_says_when_mods_changed_since_the_index(self):
        index.build(self.game)
        code, d = run_cli("doctor")
        self.assertNotIn("stale", d["game"]["index"])
        mod = self.game / "r6/scripts/NewMod"
        mod.mkdir(parents=True)
        (mod / "a.reds").write_text("// new\n", encoding="utf-8")
        code, d = run_cli("doctor")
        self.assertIn("1 now", d["game"]["index"]["stale"])
        self.assertEqual(d["game"]["index"]["fix"], "cpforge index")


class TweakScanTests(Base):
    def write(self, name, text):
        p = self.game / "r6/tweaks" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def test_each_file_is_parsed_once_and_again_only_when_it_changes(self):
        a = self.write("ModA/a.yaml", "Items.A:\n  $base: Items.GenericFaceClothing\n  price: 1\n")
        self.write("ModB/b.yaml", "Items.A.price: 2\nItems.B:\n  tags:\n    - !append x\n")
        self.write("ModC/bad.yaml", "Items.C: [unclosed\n")
        calls = []
        real = tweakdb.parse_yaml
        tweakdb.parse_yaml = lambda p: (calls.append(Path(p).name), real(p))[1]
        self.addCleanup(setattr, tweakdb, "parse_yaml", real)
        self.assertEqual(tweakdb.installed_yaml_records(self.game),
                         {"Items.A": ["r6/tweaks/ModA/a.yaml"], "Items.B": ["r6/tweaks/ModB/b.yaml"]})
        self.assertEqual(sorted(calls), ["a.yaml", "b.yaml", "bad.yaml"])
        tweakdb._SCANS.clear()  # as a new process: the cache file answers
        del calls[:]
        code, c = run_cli("conflicts", "--what", "tweaks")
        self.assertEqual(calls, [])
        self.assertEqual([x["field"] for x in c["tweaks"]["clashes"]], ["Items.A.price"])
        self.assertEqual(c["tweaks"]["unreadable"][0]["file"], "r6/tweaks/ModC/bad.yaml")
        a.write_text("Items.A:\n  price: 2\nItems.New:\n  $type: Clothing\n", encoding="utf-8")
        tweakdb._SCANS.clear()
        self.assertIn("Items.New", tweakdb.installed_yaml_records(self.game))
        self.assertEqual(calls, ["a.yaml"])
        # A damaged cache file is rebuilt, not trusted and not fatal.
        cache = next((self.home / "cache").glob("tweaks-*.json.gz"))
        cache.write_bytes(b"garbage")
        tweakdb._SCANS.clear()
        self.assertIn("Items.New", tweakdb.installed_yaml_records(self.game))

    def test_tab_after_a_value_reads_like_the_game_reads_it(self):
        p = self.write("Tabbed/t.yaml", "Items.T:\n  $type: Clothing\t\n  price: 5 \t# note\n")
        self.assertEqual(tweakdb.parse_yaml(p)["Items.T"]["price"], 5)
        yaml, _, fast = tweakdb.yaml_loader()
        if fast:  # the pure-Python fallback must agree with libyaml
            tweakdb.yaml_loader.cache_clear()
            saved = yaml.CSafeLoader
            del yaml.CSafeLoader
            try:
                self.assertFalse(tweakdb.yaml_loader()[2])
                self.assertEqual(tweakdb.parse_yaml(p)["Items.T"]["price"], 5)
            finally:
                yaml.CSafeLoader = saved
                tweakdb.yaml_loader.cache_clear()


class PruneTests(Base):
    def test_package_and_bump_keep_the_current_package_and_one_rollback(self):
        out = self.tmp / "proj"
        project.new_project("Test Mod", ["redscript"], out)
        keep_me = out / "dist" / "notes.txt"
        for expected in ("0.1.0", "0.1.1", "0.1.2"):
            res = package.build(out)
            self.assertTrue(Path(res["zip"]).name.endswith(f"{expected}.zip"))
            keep_me.write_text("mine", encoding="utf-8")
            project.bump(out, "patch")
        res = package.build(out)  # 0.1.3
        dist = sorted(p.name for p in (out / "dist").iterdir() if p.is_file())
        self.assertEqual(dist, ["TestMod-0.1.3.receipt.json", "TestMod-0.1.3.zip", "TestMod-0.1.3.zip.sha256", "notes.txt"])
        self.assertEqual([p.name for p in (out / "dist/known-good").iterdir()], ["TestMod-0.1.2.zip"])
        self.assertIn("TestMod-0.1.2.zip", res["pruned"])
        # A package built without a bump in between still leaves one rollback.
        m = json.loads((out / "cpforge.json").read_text(encoding="utf-8"))
        m["version"] = "0.2.0"
        (out / "cpforge.json").write_text(json.dumps(m), encoding="utf-8")
        package.build(out)
        self.assertEqual([p.name for p in (out / "dist/known-good").iterdir()], ["TestMod-0.1.3.zip"])
        # --out is the caller's folder: nothing there is removed.
        other = self.tmp / "elsewhere"
        other.mkdir()
        (other / "TestMod-0.0.1.zip").write_bytes(b"old")
        self.assertNotIn("pruned", package.build(out, other))
        self.assertTrue((other / "TestMod-0.0.1.zip").is_file())


class VerifyTests(Base):
    def test_verify_gathers_failures_and_says_what_it_skipped(self):
        out = self.tmp / "proj"
        code, _ = run_cli("new", "Test Mod", "--kind", "redscript", "--kind", "tweakxl", "--out", str(out), "--no-git")
        code, v = run_cli("verify", "--quick", "--project", str(out))
        self.assertEqual((code, v["ok"], v["failures"]), (0, True, []), v)
        self.assertEqual([s["step"] for s in v["skipped"]], ["redscript compile"])
        self.assertEqual(list((out / "dist").glob("*")) if (out / "dist").is_dir() else [], [])  # nothing left behind
        (out / "game/r6/tweaks/TestMod/TestMod.yaml").write_text("Items.X: [unclosed\n", encoding="utf-8")
        (out / "game/r6/scripts/TestMod/key.reds").write_text('// sk-ant-' + "a" * 40 + "\n", encoding="utf-8")
        code, v = run_cli("verify", "--quick", "--project", str(out))
        self.assertEqual(code, 1)
        checks = {(f["check"], f["file"]) for f in v["failures"]}
        self.assertIn(("check", "game/r6/tweaks/TestMod/TestMod.yaml"), checks)
        self.assertIn(("package", "r6/scripts/TestMod/key.reds"), checks)
        for f in v["failures"]:
            self.assertTrue(f["cause"] and "\n" not in f["cause"])


@unittest.skipUnless(shutil.which("git"), "git not installed")
class GitStartTests(Base):
    def test_new_starts_a_repository_unless_told_not_to(self):
        out = self.tmp / "proj"
        env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        saved = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        self.addCleanup(lambda: [os.environ.pop(k) if v is None else os.environ.__setitem__(k, v) for k, v in saved.items()])
        code, d = run_cli("new", "Git Mod", "--out", str(out))
        self.assertEqual(d["git"], {"started": True, "committed": True}, d)
        self.assertEqual(project.git_state(out)["clean"], True)
        # Adding a kind to it leaves the existing repository alone.
        code, d = run_cli("new", "Git Mod", "--kind", "cet", "--out", str(out), "--force")
        self.assertEqual(d["git"]["started"], False)
        receipt = json.loads(Path(package.build(out)["zip"]).with_suffix(".receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["source"]["clean"], False)
        code, d = run_cli("new", "Plain", "--out", str(self.tmp / "plain"), "--no-git")
        self.assertFalse((self.tmp / "plain/.git").exists())


class DoctorInstallTests(Base):
    def test_a_launcher_that_points_elsewhere_is_a_named_problem(self):
        code, d = run_cli("doctor")
        self.assertEqual(d["install"]["status"], "not installed")
        launcher = self.home / "bin" / "cpforge.cmd"
        launcher.parent.mkdir(parents=True)
        launcher.write_text('@echo off\r\n"C:\\Old Place\\Cyberpunk Forge\\cpforge.cmd" %*\r\n', encoding="utf-8")
        code, d = run_cli("doctor")
        self.assertEqual((code, d["install"]["status"]), (1, "stale"))
        self.assertIn("Install.ps1", d["problems"][0]["fix"])
        launcher.write_text(f'@echo off\r\n"{ROOT}\\cpforge.cmd" %*\r\n', encoding="utf-8")
        self.assertEqual(doctor.launcher_status(self.home)["status"], "ok")


class PinTests(unittest.TestCase):
    def test_the_sdk_pin_has_one_source(self):
        import re
        cmake = (util.TEMPLATES_DIR / "red4ext/source/red4ext/CMakeLists.txt").read_text(encoding="utf-8")
        sha = re.search(r"GIT_TAG\s+([0-9a-f]{40})\b", cmake).group(1)
        for mirror in (util.TEMPLATES_DIR / "red4ext/template.json", util.KNOWLEDGE_DIR / "red4ext.md",
                       util.KNOWLEDGE_DIR / "facts.json"):
            self.assertIn(sha[:7], mirror.read_text(encoding="utf-8"), mirror.name)

    def test_companion_manifest_matches_the_checkout(self):
        m = json.loads((ROOT / "uabs-companion.json").read_text(encoding="utf-8"))
        self.assertEqual((m["schema"], m["id"]), (1, "cyberpunk-forge"))
        for marker in m["entry"]["markers"] + [x["launcher"] for x in m["entry"]["launch"]]:
            self.assertTrue((ROOT / marker).exists(), marker)
        self.assertEqual(m["entry"]["capabilities"]["skills"], [p.name for p in (ROOT / "skills").iterdir()])
