# Plan

## 0.8.1 (inbox lessons of 2026-12-04, folded 2026-12-05)

Nine open lesson files, each reproduced or verified before folding; none
rejected outright, two with their mechanism corrected (L3 scope, L8 cause).

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| L1 | `nexus` joins wrapped CHANGELOG bullets (continuation lines were dropped) | complete | - | cmd:python tests/run_tests.py | repro: wrapped bullet kept whole after fix (was dropped before); test_nexus_kit |
| L2 | `vehicles.md` section 11: scratch CET probe (spawn + open parts, read component `GetLocalToWorld()`; slots do not move for hood/trunk) | complete | - | cmd:cpforge api search DynamicEntitySpec/GetLocalToWorld/LoadLastCheckpoint | API names found in the 2.5 index (Codeware `DynamicEntitySpec`; vanilla `GetLocalToWorld`, `LoadLastCheckpoint`); lesson's 3-run measurements recorded as shipped-car evidence |
| L3 | Optional `@if(ModuleExists(...))` patches: compile twice (with the optional mod added); `check` names uncovered guards as a gap | complete | - | cmd:python tests/run_tests.py | installed GenerativeTexting patch + BetterPhoneUI 1.3.0 `module BetterPhoneUI.API` verified on disk; test_moduleexists_guard_names_the_compile_gap |
| L4 | Blender 5.x has no working Collada importer: numpy DAE reader fallback in `vehicles.md` section 5 | complete | - | cmd:blender --background collada_import probe | Blender 5.3.0: calling `bpy.ops.wm.collada_import` fails ("could not be found"); reader shape from the lesson's shipped-car evidence |
| L5 | Probe discipline: gate on `GetSimTime` advancing 3 s, foreground window, no-mod control run (`vehicles.md` section 11) | complete | - | cmd:cpforge api search GetSimTime/IsPausedState | both APIs in the 2.5 index; frozen-sim behaviour from the lesson's 11-launch evidence |
| L6 | `check` flags engine gear lists over 8 entries (`VEHICLE-GEARS`, YAML + `.tweak`) | complete | - | cmd:python tests/run_tests.py | repro: 9-entry YAML list flagged after fix (clean before); vanilla counted on 2.5: 28 non-empty lists of 6-8 entries; test_engine_gear_list_over_eight_is_an_error |
| L7 | Gear `maxSpeed` is physical m/s (km/h / 3.6 / 2): facts.json `vehicle.gear_maxspeed` (docs tier) + `vehicles.md` | complete | - | cmd:cpforge facts vehicle.gear_maxspeed | vanilla top-gear maxSpeeds counted on 2.5: 29-45; conversion itself docs-tier, not measured in game |
| L8 | `res check` accepts a folder or `.txt` list file (many-files failure was the `.cmd` launcher's command-line limit, not WolvenKit batching: calls are per-file) | complete | - | cmd:python tests/run_tests.py | repro via installed `cpforge.cmd`: 60 files / 10,889 chars -> "The command line is too long"; test_res_cli_accepts_folder_and_list_file |
| L9 | `res check` ignores WolvenKit's empty handle (`HandleRefId -1`), which vanilla rigs carry | complete | - | cmd:cpforge res check woman_base.rig --no-game | extracted vanilla `woman_base.rig` (one `-1` in `ikSetups`): ok=false before, ok=true after; test_res_null_handle_is_not_dangling |
| R1 | Release 0.8.1: push, CI green on the commit, tag, asset hashes, install, doctor | complete | all rows | cmd:python tests/gate.py | cmd:python tests/gate.py @ 0276da5 exit=0 (full gate local, failures []; CI 14/14 on 0276da5, Release 15/15; zip SHA-256 7278025a...a1c9 = GitHub digest = local rebuild; manifest 105 files 0 mismatches; Install.ps1 exit 0, launcher 0.8.1) |

## 0.8.0 upgrade (audit of 2026-12-03)

Ranked by cost to the user: broken or untrue, fragile, slow or wasteful, untidy.
A row is `complete` only when its Verify passed; Evidence records the command,
commit and exit code.

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| A1 | Installed `cpforge` survives a moved or renamed checkout: `cpforge.cmd` always runs this checkout's `src`, the AppData launcher calls it, doctor reports a launcher that points elsewhere | complete | - | cmd:python tests/gate.py --quick | cmd:python tests/gate.py --quick @ 8e08320 exit=0 |
| A2 | `api diff --project` judges hooks against the full removal lists, not the `--limit` cut | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| A3 | `undeploy`, `deploy` and `bump` refuse receipt or manifest paths that leave the game folder or the project | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| A4 | Install/Uninstall edit the user PATH without expanding `%VAR%` entries (REG_EXPAND_SZ kept) | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| A5 | A wrong command line answers with JSON on stdout (error, closest command, usage), exit 2, empty stderr | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| B1 | Invocation log: bounded size, records the error text of a failed run | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| B2 | Doctor says when installed scripts changed since the index was built | complete | C2 | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| B3 | Install from a shell an MSIX app started creates the real AppData folder (WMI) instead of stopping | complete | A4 | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| B4 | `package`, `bump` and the installer keep current plus one rollback and report what they removed | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| B5 | `uabs-companion.json`; RED4ext.SDK pin in one lock file checked by a test | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| B6 | One gate (`tests/gate.py`, `--quick`) run locally and by CI, ending in a `failures` list; release publishes a manifest | complete | - | cmd:python tests/gate.py | cmd:python tests/gate.py @ 8e08320 exit=0 |
| C1 | Installed TweakXL YAML: libyaml loader plus a per-file cache in the forge home (`tweak show`, `conflicts`, `check`) | complete | - | cmd:python tests/gate.py --quick | cmd:python tests/gate.py --quick @ 8e08320 exit=0 |
| C2 | Index stored in sections and loaded on demand; doctor and `api versions` read the small header only | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| C3 | Cold start: nothing imported or scanned before a command needs it | complete | - | cmd:python tests/gate.py --quick | cmd:python tests/gate.py --quick @ 8e08320 exit=0 |
| C4 | `--compact` and `--pick <path>` on every command (smaller output for agents) | complete | A5 | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| D1 | `cpforge verify [--quick]` for a project: every check, one `failures` list | complete | C1 | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| D2 | `cpforge new` starts the project as a Git repository | complete | - | cmd:python tests/run_tests.py | cmd:python tests/run_tests.py @ 8e08320 exit=0 |
| D3 | CI matrix on current Pythons (3.15 added); docs, skill, STATE trimmed and in step | complete | all | cmd:python tests/gate.py | cmd:python tests/gate.py @ 8e08320 exit=0 |
| D4 | Release 0.8.0: push, CI green on the commit, tag, asset hashes, install, doctor | complete | all | cmd:cpforge doctor | cmd:cpforge doctor @ 7ea7dd1 exit=0 (installed launcher; CI run 47227455360 green; zip SHA-256 e7d27882...f8fcd0 matches) |

## Decisions (findings behind the rows)

Baseline 2026-12-03 on 8f9ebb6, game 2.5 (3.0.88.46235), Python 3.14.10:
suite 101/101 in 8.8 s; installed `cpforge` exit 127.

- **A1** The checkout was renamed `Cyberpunk Forge` -> `Cyberpunk-Forge`.
  `cpforge --version` -> exit 127 ("its target is gone"); the AppData launcher
  names the old folder; `.venv\Lib\site-packages\__editable__.cyberpunk_forge-0.7.2.pth`
  names the old `src`, so `cpforge.cmd:8` (`.venv python -m cpforge`) fails with
  ModuleNotFoundError. The suite stayed green because it imports `src` itself.
- **A2** `cli.py:85` passes `--limit` (default 60) to `index.diff`, which cuts
  `classes_removed` / `members_removed`; `index.affected_hooks` (index.py:427)
  then reads the cut lists. A patch removing more than 60 members hides hooks.
- **A3** `deploy._remove` (deploy.py:134,144) joins receipt paths to the game
  root and copies `backup` over them unchecked: a project folder received with a
  crafted `.cpforge/deploy-receipt.json` writes outside the game on `undeploy`.
  `project.bump` (project.py:200) does the same with `version_files[].path`.
- **A4** Install.ps1:73 / Uninstall.ps1:27 read the user PATH with
  `GetEnvironmentVariable` (expanded) and write it back, turning every
  `%VAR%` entry into a literal.
- **A5** argparse prints usage to stderr and exits 2 with no JSON.
- **B1** `cli._log` appends forever (66 KB so far) and stores no error text, so
  the log cannot explain a failure.
- **B2** The index is silent about mods installed after it was built
  (built 2026-11-14; `conflicts` and hook checks read it).
- **B3** Forge standard: create the top-level AppData folder through a
  WMI-started process when redirected; 0.7.2 stops with exit 4 instead.
- **B4** `bump` copies every old zip to `dist/known-good` and never prunes;
  `package` keeps every zip; the installer keeps every skill backup (6 files).
- **C1** `installed_yaml_records` parses 1,764 files (31.5 MB) with the pure
  Python loader: 51.9 s. `tweak show` 50.7 s, `conflicts` 47.9 s. libyaml
  (`CSafeLoader`, in the wheel: `yaml.__with_libyaml__` True) 10.0 s, same
  documents; a scandir walk with sizes and mtimes costs 24 ms, so a cache is
  nearly free to validate.
- **C2** `index.json.gz` holds 57 MB of JSON: 0.46 s to load for every command
  that touches it; doctor loads it to print eight counts (1.05 s);
  `stored_versions` loads every stored index in full. The tweak section alone
  loads in 71 ms.
- **C3** `--version` 135 ms against 43 ms for bare Python. Cause (profiled):
  argparse builds a help formatter per `add_argument` and `add_subparsers`
  (imports shutil and, on 3.14, the colour theme), for all 27 subcommands.
  The `home_dir()` glob over the package folders costs 9 ms and stays: it is
  the stale-copy check from 0.7.2.
- Not defects after checking: archive scans (1,749 archives in 1.9 s),
  tweakdb.bin read (0.36 s), deterministic package, compile driver.
- Researched 2026-12-03 (GitHub releases): redscript 1.0.4, RED4ext 1.31.1,
  SDK head still a34f0ad (the pin), CET 1.38.1, TweakXL 1.12.2, ArchiveXL
  1.28.13, Codeware 1.21.6, WolvenKit 9.1.1, PyYAML 6.0.4, Python 3.15
  released, 3.10 end of life 2026-10. Game 2.5 is still the latest patch.

## Next (after 0.8.0)

- Opt-in MCP server exposing the same commands (stdio, started by the user's
  agent only when needed).
- WolvenKit CLI integration beyond `pack` and `convert` (used by `res`):
  `cpforge res extract <vanilla path>` to unbundle a reference resource.
- Phantom Liberty / Dogtown helpers (district and fast-travel data from the
  install).
- Vehicles: mark hood, trunk and window animation on an own animset once
  confirmed in game (doors are); then a `vehicle` template (base-car copy + record + listing),
  and the car project's generic tools as commands: glb reader/writer with the
  WolvenKit tangent sign, rig editor that keeps bone order, handle re-id and
  compiledData rebuild for `.app`, `.phys` affine fit, light placement from
  vertex-colour zones.
- `res check`: light zones per light submesh (needs the vertex colours from the
  mesh buffer, not in the JSON).
- Field-type check for `.tweak` and YAML values against the record schema.
- Scratch compile of the templates on redscript 1.0.4 (tested on 1.0.2).
- Redscript version in `doctor` without a compile (the DLL has no version
  resource; the C API may expose one).
- Verifier notes kept as low: the no-libyaml tab fallback leaves a line with an
  apostrophe in an unquoted value unreadable; two first reads of a schema-3
  index at the same moment can make one of them report "unreadable" once.

## Not planned

- Downloading mods, frameworks or game files.
- Uploading to Nexus (the forge writes the kit; publishing stays manual).
