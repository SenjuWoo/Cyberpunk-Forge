# STATE

Version: **0.9.0** (2026-12-15, committed locally, not yet pushed or tagged)
Last known good release: 0.8.2 (tag v0.8.2 at e855d8d; CI run 48940514841
green on that commit; the tag was first pushed on 5ef903e and re-pointed, so
the Release workflow ran twice). Rollback: v0.8.1 (0276da5).

NEXT ACTION: release 0.9.0 by `AGENTS.md` "Release" (push, CI and CodeQL green
on the SHA, tag, asset digest, `Install.ps1`, `cpforge doctor` with both
installed skill copies `ok`).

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
- The game runs redscript 0.5.x; templates were compiled on 1.0.2 in scratch
  only, not on 1.0.4.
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
