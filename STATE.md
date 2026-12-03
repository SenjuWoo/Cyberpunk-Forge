# STATE

Version: **0.8.0** (2026-12-03)
Last known good release: 0.8.0 (v0.8.0, 7ea7dd1); rollback: v0.7.2 (5184467)

NEXT ACTION: none open. Pick from "Next (after 0.8.0)" in PLAN.md, or the open
items below.

## Goal

A local, agent-friendly toolkit for every kind of Cyberpunk 2077 mod:
redscript, CET, TweakXL, ArchiveXL, RED4ext, Input Loader, Mod Settings,
Audioware, REDmod. Facts come from the installed game.

## Build, run, check

- Run from the checkout: `cpforge.cmd <command>`; installed: `cpforge <command>`.
- Install or repair (also after moving the folder): `Install.ps1`.
- Gate: `python tests/gate.py` (`--quick` while iterating). Suite alone:
  `python tests/run_tests.py`.
- Version: `src/cpforge/__init__.py`; mirrors CHANGELOG top entry, this file,
  `skills/cyberpunk-forge/SKILL.md`.
- Log: `%LOCALAPPDATA%\CyberpunkForge\logs\cpforge.log` (one JSON line per
  run with exit code, seconds and error text; 1 MB cap, `.1` kept).
- Plan and evidence per task: `PLAN.md`. Decisions: `DECISIONS.md`.

## Done (0.8.0) - upgrade audit

Baseline on 8f9ebb6 (game 2.5, Python 3.14): installed `cpforge` exit 127
after the checkout was renamed; suite 101 tests. Rows and evidence: PLAN.md.

- Correctness: launcher and `cpforge.cmd` survive a moved checkout and doctor
  reports a stale launcher; `api diff --project` uses the full removal lists;
  receipt and manifest paths are confined; PATH edits keep `%VAR%` entries;
  usage errors are JSON; 16 installed YAML files with a tab after a value
  are read; damaged receipts, index and cache files are exit 2 or rebuilt.
- Speed (same machine, before -> after): `tweak show` 50.7 s -> 0.6 s,
  `conflicts` 47.9 s -> 1.7 s, `index` 70 s -> 15 s, `doctor` 1.05 s -> 0.5 s,
  `tweak search` 1.1 s -> 0.5 s, cold start about 130 ms -> 90 ms
  (`--version` 135 ms -> 38 ms). Old and new `api search`, `api class` and
  `tweak search` outputs compared equal on indexes built by each version.
- New: `verify`, `--pick`, `--compact`, `new` starts Git, stale-index report,
  one-rollback pruning, bounded log with error text, installer creates the
  real AppData folder from a redirected shell, `tests/gate.py`, release
  manifest, CI on Python 3.15.

- Released: CI 11/11 green on 7ea7dd1 (Windows and Linux, Python 3.10, 3.13,
  3.14, 3.15; templates, install, RED4ext build). Tag v0.8.0 published by the
  Release workflow. Source zip SHA-256 e7d27882...f8fcd0 = GitHub digest =
  `.sha256` asset = local `TZ=UTC git archive` of 7ea7dd1; manifest: 105 files,
  0 mismatches against the zip (hash shown is the rebuilt zip, see below). Open alerts: Dependabot 0, code scanning 0,
  secret scanning 0. `Install.ps1` exit 0 (134 tests); from another folder
  `cpforge --version` 0.8.0 and `cpforge doctor` ok, exit 0; index rebuilt.
- History rewritten 2026-12-03 from the 0.7.2 commit on, to take a machine
  path out of two old STATE.md versions (one line; no code changed). Commit
  ids from there on are new: v0.7.2 1c7cd0a -> 5184467, v0.8.0 f8af0ec ->
  7ea7dd1; the trees of v0.8.0 and main are identical to before. The source
  zips of both releases were rebuilt from the new commits (`git archive`
  records the commit id in the zip) and replaced, with their `.sha256` and the
  0.8.0 manifest: 0.7.2 bebaf1d3...aa17ec, 0.8.0 e7d27882...f8fcd0. CI and the
  gate evidence in PLAN.md were run on the same trees under the old ids.
- Independent verifier: first pass FAIL (junctions blocked undeploy, `new
  --force` committed existing files, wrong-shape files gave exit 3, rollback
  choice), all fixed with regression tests; second pass PASS. CI then found two
  more: help on Python 3.15 (argparse passes a file to `_get_formatter`) and
  `Get-FileHash` missing when Windows PowerShell is started from PowerShell 7.

## Open items

- No template has been loaded in game (no game launch by design); in-game load
  and gameplay stay the user's test.
- The game runs redscript 0.5.x; templates were compiled on 1.0.2 in scratch
  only, not on 1.0.4.
- `doctor` shows the redscript version as null: `scc_lib.dll` and `scc.exe`
  carry no version resource; the version is known only after a compile
  (`compiler_version`).
- Installer paths not exercised by a test: a real AppData redirect with the
  folder missing (the WMI route is unit-tested with a stub), PowerShell 7
  locally (CI runs it).
- Four installed YAML files fail in both YAML loaders (malformed); they are
  reported by `conflicts`, not hidden.

## Earlier releases (details in CHANGELOG.md and the Git history)

- 0.7.2 (5184467): forge home never lands in a package cache; fallback home.
- 0.7.1 (06c5691): installers stop when AppData writes are redirected.
- 0.7.0 (ac7e03d): redscript 1.0 compile through `scc_lib.dll`; SDK pin a34f0ad.
- 0.6.x: routing fixes, README presentation, full audit (21 defects fixed).
