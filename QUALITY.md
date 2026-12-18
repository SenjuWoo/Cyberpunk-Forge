# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.9.1
Commit: f4fcd94
Date: 2026-12-17
Assessor: claude-opus-5-5, the forge owner session that built 0.9.1, scored from runs it executed on this PC (game 2.51 installed, Python 3.14)
Verdict: solid
Bar: this forge's previous release v0.9.0 (full gate, CI on Windows and Linux, reproducible source zip) and the fleet standard (FLEET.md)

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: `cpforge compile` / `check --compile` / `verify` on a fresh redscript + modsettings + input project against a scratch root with redscript 1.0.5's `scc_lib.dll`: ok, errors 0 (before the fix: 2 LESS_VISIBLE_OVERRIDE in the settings file); same project ok on 1.0.2 and on the game's own compiler; cmd: `cpforge build` on a fresh red4ext project with SDK a8387fd: exit 0 in 107 s (CMake + MSVC 19.52), the DLL's `Query` reports runtime 3.0.88.65183, sdk 1.1.0; cmd: `python tests/gate.py` real-game step ok |
| Output quality (look, feel, sound, craft against the bar) | 4 | cmd: gate command-line and cold-start steps ok (capabilities 90 ms); listing ceilings asserted by `tests/test_fleet.py`; unchanged since 0.9.0 apart from the two templates |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: suite 161 tests ok, including `test_settings_system_overrides_stay_public`; seen: on redscript 1.0.5 the installed Mod Settings plugin logs 22 non-fatal errors, reported under `blocking_mods` while the project still passes |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: gate source-archive step: line endings match `.gitattributes`, zip identical twice; file: SDK pin, template note, red4ext doc, facts and DECISIONS name the same commit a8387fd |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: gate runs `Install.ps1 -DryRun` under Windows PowerShell 5.1 and checks every file the docs name is in `git archive`; the 0.9.1 install on this PC runs after the release (recorded in STATE.md) |
| Evidence (what was really run or seen, not assumed) | 4 | run: every row above was executed this session; CI, CodeQL and the Release workflow run on the pushed commit before the tag |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- No template or extracted resource has been loaded in game; compile and package are the strongest tiers this forge reaches by design.
- The RED4ext template's 2.51 DLL was built and queried, not loaded: this PC's RED4ext is 1.31.1, older than the 1.32.0 that runs on 2.51.
- `res extract` takes 15 s per file (WolvenKit CLI start-up) and one file per call.

## Not checked
- In-game load and gameplay: the forge never launches the game.
- Vehicle notes on ArchiveXL 1.29 and TweakXL 1.13 (held in `upstreams.json` until an in-game test).
- Lua syntax in the templates locally (no luajit on this PC; CI's templates job runs it).

## Next to raise the score
- An in-game load of the templates on 2.51 with current frameworks (the user's test).
