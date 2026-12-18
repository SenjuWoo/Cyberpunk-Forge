# STATE

Version: **0.9.1** (2026-12-17, released)
Last known good release: 0.9.1 (tag v0.9.1 at 6b59443; CI run 50213565417
(all 11 jobs, including the RED4ext template build on SDK a8387fd) and
CodeQL run 50213564210 green on that commit; open Dependabot, code scanning
and secret scanning alerts 0; Release run 50213842856 published
`Cyberpunk-Forge-0.9.1-source.zip` SHA-256 `dd91a3568483c51c2f369861bceebefa96469e36077d455535f647e8e83a195a`,
identical to a local `TZ=UTC git archive`; manifest 111 files verified
against the zip). Installed with `Install.ps1` under Windows PowerShell 5.1:
exit 0, 161 tests ok (a first run stopped once on an installer test that did
not fail again, PLAN N8); `cpforge --version` 0.9.1, `cpforge doctor` ok, problems [], warnings [], both
installed skill copies `ok`, launcher `ok`. Rollback: v0.9.0 (7799af5).

After 0.9.1 on main (maintainer runbook only, no release): AGENTS.md gained the learning-loop rule (2026-12-18): lessons are judged on their merits, and what is learned about another owner's work goes to that owner through the bundle's `lesson.py drop`.

NEXT ACTION: pick an open row in `PLAN.md`.

## Goal

A local, agent-friendly toolkit for every kind of Cyberpunk 2077 mod:
redscript, CET, TweakXL, ArchiveXL, RED4ext, Input Loader, Mod Settings,
Audioware, REDmod. Facts come from the installed game.

## Build, run, check

- Run from the checkout: `cpforge.cmd <command>`; installed: `cpforge <command>`.
- Install or repair (also after moving the folder): `Install.ps1`
  (`START-HERE.bat` runs it under Windows PowerShell).
- Gate: `python tests/gate.py` (`--quick` while iterating); suite alone:
  `python tests/run_tests.py`. Counts and timings: see the gate output.
- Version: `src/cpforge/__init__.py`; mirrors: CHANGELOG top entry, this file,
  `skills/cyberpunk-forge/SKILL.md`.
- Log: `%LOCALAPPDATA%\CyberpunkForge\logs\cpforge.log` (one JSON line per run,
  1 MB cap, `.1` kept).
- Records: `PLAN.md` open rows, `QUALITY.md` scores, `DECISIONS.md`,
  `CHANGELOG.md` (history).

## Map

- `src/cpforge/` the CLI and its modules (table in `AGENTS.md`);
  `knowledge/` facts and docs; `templates/` project templates.
- `forge_mcp.py` opt-in MCP bridge; `skills/cyberpunk-forge/` the agent skill.
- `tests/` suite, gate, agent contract, fleet checks; `tools/` PATH edits and
  release manifest; `.github/workflows/` CI and Release.

## Open limits

- This PC's game is 2.51 (exe 3.0.88.65183, ProductVersion 2.51); its index
  was built 2026-12-15 (97 s). The 2.5 index (3.0.88.46235) is kept:
  `api diff 2.5 2.51` gives 2 classes and 13 members removed, 2 signatures
  changed (`InstigatorSlotPrereq.OnRegister`, `PlayerDevelopmentData.ActivateNewPerk`),
  20 TweakDB records added. Mods hooking those need a check.
- No template has been loaded in game (no game launch by design); in-game load
  and gameplay stay the user's test.
- The game runs redscript 0.5.x; the redscript templates compile clean on it
  and, in scratch (a copy of the vanilla bundle plus the release's
  `scc_lib.dll`), on 1.0.2 and 1.0.5. On 1.0.5 the installed Mod Settings
  plugin's own scripts log 22 non-fatal errors (listed as `blocking_mods`;
  the compile still writes its output and the project passes).
- The RED4ext template targets game 2.51 (SDK a8387fd, DLL runtime
  3.0.88.65183, built here with CMake and MSVC). This PC's frameworks predate
  2.51 support (RED4ext 1.31.1, ArchiveXL 1.28.12, TweakXL 1.12.2; 2.51 support
  came in RED4ext 1.32.0, ArchiveXL 1.29.0, TweakXL 1.13.0).
- Vehicle notes stay on ArchiveXL 1.28 and TweakXL 1.12 (held in
  `upstreams.json`) until an in-game test runs on 1.29 / 1.13.
- `doctor` shows the redscript version as null: `scc_lib.dll` and `scc.exe`
  carry no version resource.
- Installer paths without a test: a real AppData redirect with the folder
  missing (the WMI route is unit-tested with a stub).
- Four installed YAML files fail in both YAML loaders (malformed third-party
  files); `conflicts` reports them.
- `res extract` takes the first vanilla archive that holds a path when several
  do (it lists the others under `also_in`; `--archive` picks one).

## Dead ends

- `python -m cpforge` as the companion doctor: fails outside the venv
  (src layout); the manifest names the `cpforge` launcher.
- The venv's editable install records an absolute `src` path; `cpforge.cmd`
  puts `src` first on `PYTHONPATH` so a moved checkout keeps working.
