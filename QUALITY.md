# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.9.3
Commit: 6c5d20b8e923
Date: 2026-12-25
Assessor: claude-opus-5-6, forge owner session, scored from runs on this PC (game 2.51 installed, Python 3.14); 0.9.3 was also checked by an independent reviewer, whose four findings are fixed
Verdict: solid
Bar: this forge's previous release v0.9.1 (full gate, reproducible source zip) and the fleet standard (FLEET.md)

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: `cpforge new` with eight kinds, then `cpforge verify`: check + compile + package + deploy preview ok in 3.6 s; cmd: `cpforge build` on a two-file red4ext project with SDK f9b8e14: DLL built (CMake + MSVC), its `Query` reports runtime 3.0.88.65183; cmd: `python tests/gate.py` real-game step ok |
| Output quality (look, feel, sound, craft against the bar) | 4 | seen: `cpforge doctor` on this PC names seven loaders older than game 2.51 with the release each needs (0.9.1 said `warnings: []`); cmd: capabilities 77 ms; listing ceilings asserted by `tests/test_fleet.py` |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: suite 163 tests ok (0.9.3); run: the script templates compiled with the real redscript 1.0.2, 1.0.5 and 1.0.6; run: the installer's folder helper with a mkdir delayed 7 s: old code gave up after 5 s, new code returned the folder after 7 s |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: gate source-archive step: line endings match `.gitattributes`, zip identical twice; file: template, red4ext doc, facts, DECISIONS and `upstreams.json` name the same SDK commit |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: gate runs `Install.ps1 -DryRun` under Windows PowerShell 5.1 and checks every file the docs name is in `git archive`; 0.9.2 was installed on this PC that way; the 0.9.3 install follows its release |
| Evidence (what was really run or seen, not assumed) | 4 | run: the gate on the final 0.9.3 tree, failures []; rows that name no version carry their 0.9.2 evidence; NOT RUN: the game itself with redscript 1.0.6 |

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
