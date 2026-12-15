# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.9.0
Commit: 3936d25
Date: 2026-12-15
Assessor: claude-opus-5-5, the forge owner session that built 0.9.0, scored from runs it executed on this PC (game 2.51 installed, Python 3.14)
Verdict: solid
Bar: this forge's previous release v0.8.2 (full gate, CI on Windows and Linux, reproducible source zip) and the fleet standard (FLEET.md)

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: `cpforge doctor` exit 0, `game.version.patch` "2.51", `warnings` [] after `cpforge index` (97 s, 2.51 index); cmd: `cpforge api diff 2.5 2.51` exit 0 (13 members removed, 2 signatures changed); run: `cpforge res extract base\characters\base_entities\woman_base\woman_base.rig --serialize` wrote the rig (43,414 B) and its JSON from basegame_1_engine.archive in 42 s; cmd: `python tests/gate.py` real-game step: template verify with a scratch redscript compile ok |
| Output quality (look, feel, sound, craft against the bar) | 4 | cmd: piped `capabilities` 3.3 KB (was 26.5 KB indented), `--full` 8.8 KB; `doctor` 3.7 KB, `--full` 6.1 KB; ceilings asserted by `tests/test_fleet.py`; cmd: `cpforge chekc --json` exit 2, stderr empty, `next` "cpforge check --help" |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: suite 160 tests ok, including stubbed-exe patch labels, CRLF skill copy reported as drift, gone `WOLVENKIT_CLI`/`CYBERPUNK2077_ROOT` paths as warnings, `res extract` on a missing path or archive as exit 2, `new` recording the installed patch; seen: `res extract` picks the first vanilla archive when a path is in several (listed under `also_in`) |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: gate source-archive step: line endings match `.gitattributes`, zip identical twice; file: the agent contract lives in AGENTS.md only (SKILL.md points at `cpforge capabilities`) |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File Install.ps1` (PSModulePath cleared) exit 0, suite green, both skill copies replaced; cmd: `cpforge --version` 0.9.0 from another folder; `cpforge doctor` skills ok, install ok; cmd: gate runs `Install.ps1 -DryRun` under Windows PowerShell 5.1 and checks every file the docs name is in `git archive` |
| Evidence (what was really run or seen, not assumed) | 4 | run: every row above was executed this session; CI, CodeQL and the Release workflow have not run on 0.9.0 (not pushed) |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- No template or extracted resource has been loaded in game; compile and package are the strongest tiers this forge reaches by design.
- `res extract` takes 15 s per file (WolvenKit CLI start-up) and one file per call.

## Not checked
- In-game load and gameplay: the forge never launches the game.
- CI, CodeQL and the published release for 0.9.0 (not pushed yet).
- Lua syntax in the templates locally (no luajit on this PC; CI's templates job runs it).

## Next to raise the score
- Release 0.9.0 (PLAN R1) and confirm CI on Windows and Linux plus the asset digest.
