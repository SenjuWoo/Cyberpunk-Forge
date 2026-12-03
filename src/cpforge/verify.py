"""One run of every check a project has, ending in one list of what failed.

`cpforge verify` is what to run before a release, `cpforge verify --quick` while
iterating (no compile). Each step reports ok, skipped (with the reason) or its
failures; `failures` gathers them as {check, file, cause} so nobody reads the
whole report to find what broke.
"""
from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

from .util import ForgeError


def _cause(item: dict) -> str:
    text = f"{item.get('code', '')}: {item.get('message', '')}".strip(": ")
    return text.splitlines()[0][:300] if text else "failed"


def verify(root: Path, game_arg: str | None = None, quick: bool = False) -> dict:
    from . import check, deploy, package
    from .game import find_game
    from .project import load_manifest

    m = load_manifest(root)
    steps, failures, skipped = [], [], []

    def step(name: str, fn):
        t = time.time()
        try:
            found = fn() or []
            state = "failed" if found else "ok"
        except ForgeError as e:
            found = [{"check": name, "file": None, "cause": f"{e}" + (f" (fix: {e.fix})" if e.fix else "")}]
            state = "failed"
        failures.extend(found)
        steps.append({"step": name, "result": state, "seconds": round(time.time() - t, 2)})

    def skip(name: str, why: str):
        skipped.append({"step": name, "why": why})
        steps.append({"step": name, "result": "skipped", "why": why})

    try:
        game = find_game(game_arg)[0]
    except ForgeError:
        game = None
    compile_ok = bool(game) and os.name == "nt" and not quick
    report: dict = {}

    def run_check():
        report.update(check.check_project(root, game_arg, compile_ok))
        return [{"check": "check", "file": e.get("file"), "cause": _cause(e)} for e in report["errors"]]

    step("check" + (" + compile" if compile_ok else ""), run_check)
    if not compile_ok and (root / "game" / "r6" / "scripts").is_dir():
        skip("redscript compile", "--quick" if quick else "needs Windows and the installed game")

    def run_package():
        with tempfile.TemporaryDirectory(prefix="cpforge-verify-") as td:
            res = package.build(root, Path(td))
            return [{"check": "package", "file": e.get("file"), "cause": _cause(e)} for e in res["validation"]["errors"]]

    step("package + zip validation", run_package)

    if game:
        def run_deploy():
            res = deploy.deploy(root, game, dry_run=True)
            return [{"check": "deploy preview", "file": f, "cause": res["error"]}
                    for f in res.get("blocked", []) + res.get("changed_since_deploy", [])]

        step("deploy preview", run_deploy)
    else:
        skip("deploy preview", "game not found (pass --game <folder> or set CP2077_ROOT)")

    return {"project": m["id"], "version": m["version"], "ok": not failures, "quick": quick, "steps": steps,
            "failures": failures, "skipped": skipped, "warnings": len(report.get("warnings", [])),
            "gaps": report.get("gaps", []),
            "evidence": "static" + (" + compile" if compile_ok else "") + " + package; not an in-game test",
            "detail": "cpforge check prints every warning; cpforge deploy --dry-run lists the files"}
