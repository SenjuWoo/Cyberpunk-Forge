"""The forge's own gate: python tests/gate.py [--quick]

One run of every check this checkout has, ending in one JSON document with a
`failures` list of {check, file, cause}. Exit 0 when the list is empty, 1
otherwise. CI runs the full gate; --quick (suite, command line, templates,
cold start) is the loop to iterate against. The full gate adds the source
archive (deterministic, documented files inside, line endings), the
installer's dry run under Windows PowerShell 5.1, and the installed game.

Steps that need something this machine lacks (the installed game, Git, a Lua
interpreter) are listed under `skipped` with the reason, never silently passed.
"""
from __future__ import annotations

import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
KINDS = ["redscript", "modsettings", "cet", "tweakxl", "input", "archivexl", "redmod", "audioware"]
# Milliseconds `cpforge --version` may cost on top of a bare interpreter start.
# 0.8.0 measures about 25 ms on a desktop; CI runners are several times slower.
COLD_START_BUDGET_MS = int(os.environ.get("CPFORGE_GATE_COLD_MS", "150"))


def env(home: Path | None = None) -> dict:
    e = dict(os.environ)
    e["PYTHONPATH"] = str(SRC) + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
    e["PYTHONIOENCODING"] = "utf-8"
    if home:
        e["CPFORGE_HOME"] = str(home)
    return e


def forge(args: list[str], cwd: Path, home: Path | None = None, timeout: int = 600):
    """(exit code, parsed JSON or None, stdout, stderr) of one real CLI run."""
    r = subprocess.run([sys.executable, "-m", "cpforge", *args], cwd=str(cwd), env=env(home),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    try:
        doc = json.loads(r.stdout)
    except ValueError:
        doc = None
    return r.returncode, doc, r.stdout, r.stderr


class Gate:
    def __init__(self) -> None:
        self.steps: list[dict] = []
        self.failures: list[dict] = []
        self.skipped: list[dict] = []
        self.numbers: dict = {}

    def step(self, name: str, fn) -> None:
        t = time.time()
        before = len(self.failures)
        try:
            why = fn()
        except Exception as e:  # a broken step is a failure of the gate, reported like any other
            self.fail(name, None, f"{type(e).__name__}: {e}")
            why = None
        if why:
            self.skipped.append({"step": name, "why": why})
            self.steps.append({"step": name, "result": "skipped", "why": why})
            return
        self.steps.append({"step": name, "result": "failed" if len(self.failures) > before else "ok",
                           "seconds": round(time.time() - t, 2)})

    def fail(self, check: str, file, cause: str) -> None:
        self.failures.append({"check": check, "file": file, "cause": str(cause).strip()[:900]})


def suite(g: Gate):
    r = subprocess.run([sys.executable, str(ROOT / "tests" / "run_tests.py")], cwd=str(ROOT), env=env(),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    lines = (r.stdout + r.stderr).splitlines()
    ran = next((ln for ln in lines if ln.startswith("Ran ")), "")
    g.numbers["suite"] = ran
    if r.returncode == 0:
        return
    bad = [i for i, ln in enumerate(lines) if ln.startswith(("FAIL:", "ERROR:"))]
    for i in bad:
        # unittest prints the traceback after the header; its last lines say what was wrong
        block = []
        for ln in lines[i + 2:]:
            if ln.startswith(("=====", "-----", "Ran ")):
                break
            block.append(ln.strip())
        why = " | ".join([b for b in block if b][-3:])
        test = lines[i].split("(")[-1].rstrip(")") if "(" in lines[i] else None
        g.fail("suite", test, f"{lines[i].split(' (')[0]}: {why}")
    if not bad:
        g.fail("suite", None, ran or "the suite did not run: " + " | ".join(lines[-3:]))


def command_line(g: Gate):
    """What an agent sees first: the version, the capability list, and a wrong command."""
    sys.path.insert(0, str(SRC))
    from cpforge import __version__
    with tempfile.TemporaryDirectory(prefix="cpforge-gate-") as td:
        home = Path(td)
        code, _, out, err = forge(["--version"], ROOT, home)
        if code != 0 or out.strip() != f"cpforge {__version__}":
            g.fail("command line", "src/cpforge/cli.py", f"--version gave exit {code}: {out.strip() or err.strip()}")
        for args in (["capabilities"], ["templates"], ["plan", "add", "a", "new", "clothing", "item"]):
            code, doc, _, err = forge(args, ROOT, home)
            if code != 0 or doc is None or err:
                g.fail("command line", "src/cpforge/cli.py",
                       f"{' '.join(args)}: exit {code}, json={doc is not None}, stderr={err[:120]!r}")
        code, doc, _, err = forge(["chekc"], ROOT, home)
        if code != 2 or doc is None or err or "check" not in json.dumps(doc):
            g.fail("command line", "src/cpforge/cli.py",
                   f"a wrong command must answer with JSON naming the closest one, exit 2, empty stderr; "
                   f"got exit {code}, json={doc is not None}, stderr={err[:120]!r}")


def templates(g: Gate):
    """Every template through the real CLI: scaffold, check, verify --quick, package (twice, same bytes)."""
    lua = os.environ.get("CPFORGE_LUA") or next((n for n in ("luajit", "lua", "luac") if shutil.which(n)), None)
    with tempfile.TemporaryDirectory(prefix="cpforge-gate-") as td:
        # The forge's own home, not a scratch one: with a game installed, check reads the
        # installed-tweak cache there, which costs seconds to build from nothing.
        work, home = Path(td), None
        args = ["new", "Gate Mod", "--out", "gate-mod", "--no-git"]
        for k in KINDS:
            args += ["--kind", k]
        code, doc, _, err = forge(args, work, home)
        if code != 0 or err:
            g.fail("templates", "src/cpforge/templates", f"new: exit {code} {err[:200] or doc}")
            return
        proj = work / "gate-mod"
        code, doc, out, err = forge(["check"], proj, home)
        if doc is None or err:
            g.fail("templates", None, f"check: exit {code}, no JSON or stderr not empty: {(err or out)[:200]}")
            return
        for e in doc.get("errors", []):
            g.fail("templates", e.get("file"), f"{e.get('code', '')}: {e.get('message', '')}")
        if lua and "lua syntax" not in doc.get("checked", []):
            g.fail("templates", "src/cpforge/check.py", f"{lua} is on this machine but lua syntax was not checked")
        if not lua:
            g.skipped.append({"step": "templates: lua syntax", "why": "no luajit/lua/luac on PATH (set CPFORGE_LUA)"})
        code, doc, out, err = forge(["verify", "--quick"], proj, home)
        if doc is None or err or doc.get("failures"):
            g.fail("templates", None, f"verify --quick: exit {code} {json.dumps((doc or {}).get('failures', out[:200]))}")
        shas = []
        for n in ("a", "b"):
            code, doc, out, err = forge(["package", "--out", str(work / n)], proj, home)
            if code != 0 or doc is None or err:
                g.fail("templates", None, f"package: exit {code} {(err or out)[:200]}")
                return
            shas.append(doc.get("sha256"))
        if shas[0] != shas[1] or not shas[0]:
            g.fail("templates", "src/cpforge/package.py", f"two packages of the same tree differ: {shas}")


def cold_start(g: Gate):
    def median(cmd: list[str]) -> float:
        times = []
        for _ in range(7):
            t = time.perf_counter()
            subprocess.run(cmd, env=env(), capture_output=True, cwd=str(ROOT))
            times.append((time.perf_counter() - t) * 1000)
        return statistics.median(times)

    bare = median([sys.executable, "-c", "pass"])
    ver = median([sys.executable, "-m", "cpforge", "--version"])
    with tempfile.TemporaryDirectory(prefix="cpforge-gate-") as td:
        os.environ["CPFORGE_HOME"] = td
        try:
            cap = median([sys.executable, "-m", "cpforge", "capabilities"])
        finally:
            del os.environ["CPFORGE_HOME"]
    g.numbers["cold_start_ms"] = {"python": round(bare), "version": round(ver), "capabilities": round(cap),
                                  "budget_over_python": COLD_START_BUDGET_MS}
    for name, ms in (("--version", ver), ("capabilities", cap)):
        if ms - bare > COLD_START_BUDGET_MS:
            g.fail("cold start", "src/cpforge/cli.py",
                   f"{name} costs {ms - bare:.0f} ms over a bare interpreter (budget {COLD_START_BUDGET_MS}); "
                   "something is imported or scanned before the command needs it")


def source_archive(g: Gate):
    """The release asset is `git archive` of a commit: it must come out the same twice."""
    if not shutil.which("git") or not (ROOT / ".git").exists():
        return "not a Git checkout"
    import hashlib
    with tempfile.TemporaryDirectory(prefix="cpforge-gate-") as td:
        digests = []
        for n in ("a.zip", "b.zip"):
            out = Path(td) / n
            r = subprocess.run(["git", "archive", "--format=zip", "--prefix=Cyberpunk-Forge/", "-o", str(out), "HEAD"],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode != 0:
                g.fail("source archive", None, r.stderr)
                return None
            digests.append(hashlib.sha256(out.read_bytes()).hexdigest())
        g.numbers["source_zip_bytes"] = (Path(td) / "a.zip").stat().st_size
        if digests[0] != digests[1]:
            g.fail("source archive", ".gitattributes", "git archive of HEAD gave different bytes twice")
        # Everything AGENTS.md, README and the skill name must be inside the asset.
        import zipfile
        sys.path.insert(0, str(ROOT / "tests"))
        from test_fleet import documented_files
        with zipfile.ZipFile(Path(td) / "a.zip") as z:
            shipped = {n[len("Cyberpunk-Forge/"):] for n in z.namelist()}
        for name in sorted(documented_files()):
            if name not in shipped and not any(s.startswith(name.rstrip("/") + "/") for s in shipped):
                g.fail("source archive", name, "named in the docs but not in git archive of HEAD (commit it)")
    r = subprocess.run(["git", "ls-files", "--eol"], cwd=str(ROOT), capture_output=True, text=True)
    for ln in r.stdout.splitlines():
        info, _, path = ln.partition("\t")
        crlf = path.lower().endswith((".bat", ".cmd", ".ps1"))
        if "w/mixed" in info or (crlf and "w/lf" in info) or (not crlf and "w/crlf" in info):
            g.fail("source archive", path, f"line endings: {' '.join(info.split())} (scripts for cmd/PowerShell CRLF, the rest LF)")
    return None


def installer_dry_run(g: Gate):
    """The documented installer under Windows PowerShell 5.1 (what START-HERE.bat runs), -DryRun.

    PSModulePath is cleared for the child, as a 5.1 started from PowerShell 7 would
    otherwise inherit 7's module path.
    """
    exe = shutil.which("powershell.exe") if os.name == "nt" else None
    if not exe:
        return "no Windows PowerShell 5.1 on this machine"
    e = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    r = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "Install.ps1"), "-DryRun"],
                       cwd=str(ROOT), env=e, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=180, stdin=subprocess.DEVNULL)
    out = r.stdout + r.stderr
    if r.returncode != 0 or "Dry run" not in out or "built from" not in out or r.stderr.strip():
        lines = [ln for ln in out.splitlines() if ln.strip()]
        g.fail("installer dry run", "Install.ps1", f"exit {r.returncode}: " + " | ".join(lines[:3] + ["..."] + lines[-6:]))
    return None


def real_game(g: Gate):
    """Against the installed game: doctor, then a scratch compile of the redscript template."""
    with tempfile.TemporaryDirectory(prefix="cpforge-gate-") as td:
        work = Path(td)
        code, doc, out, err = forge(["doctor"], work)
        if code not in (0, 1) or doc is None or err:
            g.fail("real game", "src/cpforge/doctor.py", f"doctor: exit {code} {(err or out)[:200]}")
            return None
        game = doc.get("game") or {}
        if not game.get("root"):
            return "game not found on this machine (set CP2077_ROOT)"
        g.numbers["game"] = game.get("version")
        if code == 1:  # findings about this machine (a stale index, a missing framework), not about the forge
            g.numbers["doctor_problems"] = [p.get("problem") for p in doc.get("problems", [])]
        code, doc, _, err = forge(["new", "Gate Compile", "--kind", "redscript", "--kind", "modsettings",
                                   "--out", "gc", "--no-git"], work)
        if code != 0:
            g.fail("real game", None, f"new: exit {code} {err[:200]}")
            return None
        code, doc, out, err = forge(["verify"], work / "gc")
        if doc is None or err:
            g.fail("real game", None, f"verify: exit {code} {(err or out)[:200]}")
            return None
        for f in doc.get("failures", []):
            g.fail("real game: " + f.get("check", ""), f.get("file"), f.get("cause", ""))
        if os.name == "nt" and not any("compile" in s["step"] and s["result"] == "ok" for s in doc["steps"]):
            g.fail("real game", "src/cpforge/verify.py", f"the compile step did not run: {doc['steps']}")
    return None


def main(argv: list[str]) -> int:
    quick = "--quick" in argv
    unknown = [a for a in argv if a not in ("--quick", "--compact")]
    if unknown:
        print(json.dumps({"error": f"unknown argument: {unknown[0]}", "usage": "python tests/gate.py [--quick] [--compact]"}))
        return 2
    g = Gate()
    t = time.time()
    g.step("suite", lambda: suite(g))
    g.step("command line", lambda: command_line(g))
    g.step("templates", lambda: templates(g))
    g.step("cold start", lambda: cold_start(g))
    if quick:
        for name in ("source archive", "installer dry run", "real game"):
            g.skipped.append({"step": name, "why": "--quick"})
    else:
        g.step("source archive", lambda: source_archive(g))
        g.step("installer dry run", lambda: installer_dry_run(g))
        g.step("real game", lambda: real_game(g))
    out = {"ok": not g.failures, "quick": quick, "seconds": round(time.time() - t, 1), "steps": g.steps,
           "failures": g.failures, "skipped": g.skipped, "numbers": g.numbers}
    print(json.dumps(out, **({"separators": (",", ":")} if "--compact" in argv else {"indent": 2})))
    return 0 if not g.failures else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
