# STATE

Version: **0.7.2** (2026-12-01)
Last known good release: 0.7.2 (v0.7.2, 1c7cd0a)

## Goal

A local, agent-friendly toolkit for every kind of Cyberpunk 2077 mod:
redscript, CET, TweakXL, ArchiveXL, RED4ext, Input Loader, Mod Settings,
Audioware, REDmod. Facts come from the installed game.

## Done (0.7.2) - runtime home never lands in the package cache

- Measured (agent shell writes, Terminal panel reads): with the real
  %LOCALAPPDATA%\CyberpunkForge present, a new file in logs\, an append to
  cpforge.log and a new subfolder all landed in the real folder; nothing in
  the package cache. A new file directly under %LOCALAPPDATA% is redirected
  (guard probe, exit 4 in 0.7.1). Probe files removed afterwards.
- appdata_guard probes inside the home when it exists (0.7.1 probed the root
  and blocked agent-shell installs that would have landed correctly).
- util.home_dir(): if the AppData home is missing and creating it would be
  redirected, use %USERPROFILE%\.cyberpunk-forge; home_status() / doctor
  report `fallback` with reason and fix. Real check with a non-existent home
  name: agent shell -> fallback to %USERPROFILE%\.cyberpunk-forge; Terminal
  panel -> stays in AppData; real home -> ok on both, guard null on both.
  101 tests (7 new). Verifier: Linux skips, stale package-cache copy forces the
  probe, a failing check never breaks home_dir(), doc wording - fixed.

- Released: CI 9/9 (Linux cells run the Windows-only home tests as skips)
  green on 1c7cd0a; tag v0.7.2 published; zip SHA-256 172e595e...5a5213 =
  GitHub digest = .sha256 asset = local `TZ=UTC git archive`. Alerts 0/0/0.
  Installed from the Terminal panel (101 tests); from Z:\tmp `cpforge --help`
  exit 0, `cpforge doctor` 0.7.2 ok (home ok), exit 0. The agent-shell doctor
  run at 21:05:26 is in the real logs\cpforge.log; no package-cache copy and no
  fallback folder exist.

## Done (0.7.1) - MSIX AppData redirect repair

- Cause: installs run from shells the Claude desktop app (MSIX package
  Claude_pzs8sxrjxfjjc) started wrote %LOCALAPPDATA% into
  Packages\Claude_pzs8sxrjxfjjc\LocalCache\Local\CyberpunkForge. Seen from the
  app's Terminal panel (unpackaged): real home had only logs\cpforge.log
  (509 B); the redirected copy had bin\cpforge.cmd, deps\ (10,674 files, the
  RED4ext.SDK fetch), index\3.0.88.46235\index.json.gz (3.8 MB), logs\cpforge.log
  (66 KB) and skill-backup\ (2 old SKILL.md copies) - 10,679 files, 233,345,762
  bytes. The agent shell reported "no package" from GetCurrentPackageFullName
  yet resolved both paths to the same file ID (merged view).
- Guard: src/cpforge/appdata_guard.py (package API + path + write probe);
  Install.ps1 and Uninstall.ps1 run it before any AppData write and exit 4 with
  one line (Uninstall also stops when the check cannot run, unless -SkipRedirectCheck); doctor has a `home` section, probed only when the home is under %LOCALAPPDATA%. 10 tests, written failing first; verifier findings (probe cleanup on glob error, tests after __main__, Uninstall fail-open, doctor probe outside AppData) fixed.
  Agent shell: guard exit 4, Install.ps1 exit 4, launcher untouched.
- Repair from the Terminal panel: real home backed up, Install.ps1 exit 0
  (92 tests), restored the index and the redirected log history (as
  logs\cpforge-msix-redirected.log); deps\ not restored (cpforge build
  re-fetches), skill-backup\ not restored (old skill copies, in git history).
  From Z:\tmp with the redirected copy renamed away: `cpforge --help` exit 0,
  `cpforge doctor` exit 0, home ok. Redirected copy then copied to
  Z:\tmp\cpforge-msix\redirected-backup-20261201 (counts and bytes equal) and
  deleted from LocalCache.

- Released: CI (9 jobs; the install job runs Install twice + Uninstall through
  the guard) green on 06c5691; tag v0.7.1 published by the Release workflow;
  downloaded zip SHA-256 30cea0b3...14088e = GitHub digest = .sha256 asset =
  local `TZ=UTC git archive` of 06c5691. Open alerts: code scanning 0,
  Dependabot 0, secret 0. Installed from the Terminal panel (94 tests); from
  Z:\tmp: `cpforge --help` exit 0, `cpforge doctor` 0.7.1 ok (home ok, game 2.5),
  exit 0; no redirected CyberpunkForge folder in the package cache.
- (Superseded by 0.7.2: with the real home present, agent-shell writes land in
  place; see the 0.7.2 section above.)

## Done (0.7.0) - redscript 1.0 compile, SDK pin a34f0ad

- RED4ext template on SDK a34f0ad (upstream head, 2026-11-13): `cpforge build`
  exit 0 with MSVC 19.52, FetchContent checkout verified at a34f0ad. Out-of-game
  load probe (LoadLibrary + Supports/Query via ctypes): exports Main/Query/
  Supports, Supports=1, runtime 3.0.88.46235 = installed exe. `include/RED4ext/Api`,
  RED4ext.hpp, Version.hpp, CMakeLists.txt and cmake/ have identical tree SHAs at
  0f5eba4 and a34f0ad. Not loaded in game (no game launch).
- redscript 1.0.2 (official release zip, SHA-256 matches GitHub digest; used in
  scratch only, the game keeps 0.5.x): the forge's `scc.exe` driver was broken
  on 1.0 (root = two folders above the scratch, -outputCacheFile ignored, modal
  error box per failure; the owner saw four). New driver: scc_lib.dll C API in a
  child process, popup off, game-like scratch root, plugin .reds copied, 1.0
  migration prompt answered Cancel on a hidden desktop (verified: no visible
  window, `dialogs_declined: ["REDscript migration"]`).
- Templates redscript, modsettings, input (+ cet, tweakxl in one project):
  0 errors and output written on 1.0.2 (fake root with only Mod Settings' .reds)
  and on the installed 0.5.32. Injected UNRESOLVED call maps to the project file
  line 16 on both. With all 15 installed plugins on 1.0.2 the project is clean
  but the compile fails in BlurBegone, Codeware, ECCNative, LizziesBDs, Torrent
  (installed versions not 1.0-ready); `check` reports one RS-COMPILER naming them.
- Minimum redscript for those templates raised 0.5.31 -> 1.0.2. 84 tests.
- Verifier (independent): one defect (unmarked `--keep` folder with `plugins/`
  was cleared) fixed with a regression test, plus non-dict child reply, stdout
  framing, hint wording, README alt text.
- Released: CI (9 jobs, incl. red4ext-template build on windows-latest with
  a34f0ad) green on ac7e03d; tag v0.7.0 published by the Release workflow;
  downloaded zip SHA-256 2f6bd3f1...6319d9 = GitHub asset digest = the .sha256
  asset = local `TZ=UTC git archive` of ac7e03d. Open alerts: code scanning 0,
  Dependabot 0, secret 0. Installed with Install.ps1 (84 tests); `cpforge
  doctor` 0.7.0 ok, exit 0.
- Open: no in-game load of any template; the game itself still runs redscript
  0.5.x (1.0.2 was tested in scratch only); doctor reports the redscript
  version as null (it only knows it after a compile: `compiler_version`).

## Done (0.6.2) - whole-word garment routing

- 0.6.1 regression: `skirt` matched inside "outskirts". Garment words moved to
  a whole-word `words` list on the new-asset route (plurals s/es), weight 2.
  "add a skirt to a vendor" -> new-asset; "a camp in the outskirts" and
  "horseshoes for a quest" -> not new-asset. 77 tests.
- Released: CI (9 jobs) + CodeQL green on f98acbc; tag v0.6.2 published by the
  Release workflow; downloaded zip SHA-256 b00e6135...740ee9 matches a local
  `TZ=UTC git archive` of f98acbc. Open alerts: code scanning 0, Dependabot 0,
  secret 0.

## Done (0.6.1) - README presentation and audit

- Released: CI + CodeQL green on 7bd3760; tag v0.6.1 published by the Release
  workflow; downloaded zip SHA-256 cfefc824...ef043 matches a local
  `TZ=UTC git archive` of 7bd3760. Docs follow-up 32dc073: CI + CodeQL green.
  Open alerts after both pushes: code scanning 0, Dependabot 0, secret 0.

- Baseline: 74/74 tests, doctor ok on 2.5 (exit 0).
- Field report closed: `cpforge.cmd` venv branch returned the pre-run
  errorlevel (always 0); regression test runs a temp copy against a venv
  without cpforge and expects non-zero (Windows only).
- `plan "add a new jacket to a vendor"` (the README example) routed to
  tweak-data only; garment keywords added to new-asset, test added (76 tests).
- README rewritten to the fleet presentation layout; every example command was
  run against the 2.5 install. Images in `docs/presentation/` are generated by
  the shared presentkit spec (`Cyberpunk-Forge.json`) from real cpforge runs;
  mark in `docs/icon.svg`.

## Done (0.6.0) - full audit

- Baseline before the audit: 53/53 tests, doctor ok on 2.5, CI green, 0 alerts.
- 21 defects found and fixed, each with a regression test first (74 tests now):
  deploy wrote through Vortex hard links into staging (live install: every
  sampled r6/scripts file has nlink > 1); redeploy overwrote game-folder edits;
  failed deploy left no receipt; undeploy dropped the receipt when the game
  folder was unreachable; compile flattened folders and skipped loose .reds;
  timeout ran `taskkill /IM scc.exe` machine-wide; `--keep` cleared foreign
  folders; 10 exit-3 crashes on ordinary bad input; inventory/log globbing
  (files counted as mods, `[` in path); template escaping; `new --force`
  identity; silent version mirrors; secret scan skipped under a `build` parent
  and double-reported Anthropic keys; stale tool env var; `conflicts` without
  index; `validate` memory; setuptools license deprecation.
- Real 2.5 install: doctor ok (redscript mods 347 + 1 loose, was 349);
  `check --compile` on redscript+modsettings+input+tweakxl+cet: 0 errors;
  two same-named .reds in two folders both staged and compiled by scc; an
  injected UNRESOLVED_FN maps to the exact project file and line.
- Not changed (suspicion only): `logs --mod` falls back to all sources when no
  error line names the mod (intentional per code); RS-INHERITED skips natives.

## Done (0.5.1)

- vehicles.md: doors verified on the Sonata's own animset (owner, 0.9.2);
  wheel fix verified by the CET probe; hood/trunk/windows not verified (owner's
  keybind for them did not work, not a mod issue).

## Done (0.5.0)

- `res check` .ent animset/rig pairing (RES-ENT-ANIMSET-RIG, RES-ENT-DEPS),
  reading the project's own .anims via a resolver. Sonata 0.9.2 .ent clean; the
  same .ent pointed at the Hella animset (the 0.9.0 bug) flagged; vanilla clean.
- vehicles.md: animset lesson, CET slot probe, fuel port, in-game results
  (Sonata in-game tests 1 and 2).

## Done (0.4.0)

- `cpforge res check|inspect|roundtrip` (resource.py), calibrated on 79 real
  files (the Sonata car build + vanilla Archer Hella): all clean, 0 unresolved
  references; roundtrip byte-identical on the car's .app, .ent and 2 meshes; a
  copied appearance with repeated handles is flagged and WolvenKit indeed fails
  on it (RedFileDto).
- `check`: TWEAK-RESOURCE, VEHICLE-NOT-LISTED; YAML/`tweak exists` consult the
  vanilla .tweak source index (Vehicle.vehicle_list false positive gone).
  `cpforge check` on the Sonata project: 0 errors, 0 warnings.
- `knowledge/vehicles.md` rewritten from the car project's lessons doc.

## Done (0.3.0)

- `vehicle` route + `knowledge/vehicles.md`, seeded from the Sonata vehicle
  project's verified findings (its steps 1-4). Remaining sections (ent/app,
  light components, shadow/proxy, burnt, TweakXL record, VCD) arrive from that
  project as it reaches them.
- WolvenKit CLI auto-discovery (dotnet tools folder, Reverse THIS! kit folder).
- v0.2.0 published by the tag workflow; its zip rebuilt locally with TZ=UTC is
  byte-identical.

## Done (0.2.0)

- `.tweak` structural check + base/reference checks (parser `tweaksrc.py`,
  0 findings on 2753 vanilla and 71 installed mod files of 2.5).
- Native-only call check (`RS-NATIVE-ONLY`, `RS-NATIVE-VIA-MOD`): 0 findings on
  all installed mods' .reds; a scratch project calling `LogChannel` on the 2.5
  install gets `RS-NATIVE-VIA-MOD` naming the 4 mods that declare it.
- `cpforge api versions` / `api diff <old> <new> [--project]`.
- Index schema 3 (base-less and dotted .tweak records: 76,338 on 2.5).
- CI: installer run twice + uninstall on Windows; tag-driven release workflow.

## Done (0.1.0)

- CLI (25 commands, JSON, exit codes 0/1/2/3), skill, installer/uninstaller.
- Index of the installed game (REDmod scripts + metadata.json + installed
  .reds + vanilla .tweak sources). On a 2.5 install: 2112 script files, 2576
  .reds, 24.8k classes, 75k tweak records, 7.7k mod hooks, ~36 s.
- Readers verified against a 2.5 install: archive index (exact index-size
  match, 39/39 ArchiveXL factory hashes), tweakdb.bin (196k records; type keys
  match Murmur3 of type names), REDmod tweakdb .str names.
- Templates: redscript, modsettings, cet, tweakxl, archivexl, input, red4ext,
  audioware, redmod.

## Evidence

| Claim | Tier | How |
|---|---|---|
| Offline suite | tool-validated | `python tests/run_tests.py` (fake game tree) |
| redscript templates compile | tool-validated | `cpforge check --compile` on 2.5: 0 errors on redscript 0.5.32 (installed) and 1.0.2 (scratch root) |
| Compile driver on redscript 1.0 | tool-validated | scc_lib child process: success, injected error (file+line), foreign-mod failure and declined migration all exercised on 1.0.2; no visible dialog |
| RED4ext template builds | tool-validated | `cpforge build` locally (MSVC 19.52, SDK commit a34f0ad) produced the DLL; CI builds it on windows-latest |
| RED4ext template DLL ABI | tool-validated (out of game) | ctypes load probe: Supports=1, runtime 3.0.88.46235 |
| Templates load in game | not tested | no in-game load of any template yet |
| WolvenKit pack step | tool-validated | `cpforge build` on an archivexl project with the auto-discovered WolvenKit CLI 9.1: exit 0, the forge's archive reader finds the packed resource |
| Lua syntax check | CI only | luajit in the Ubuntu CI job; not on the dev machine |
| .tweak parser | tool-validated | every vanilla and installed .tweak file of a 2.5 install parses with 0 findings; synthetic errors located by line in tests |
| Native-only call check | tool-validated | 0 findings over installed mods; LogChannel in a scratch project flagged on 2.5 |
| api diff | tool-validated (synthetic) | offline test with two stored indexes; on the dev machine only the 2.5 index exists, so no real patch-to-patch diff yet |
| Install twice / uninstall | CI | `install` job on windows-latest |
| Deploy hard-link safety | tool-validated (synthetic) | offline test with an `os.link` pair; not run against the live Vortex folder (game folder is read-only for the forge's own tests) |
| Compile staging (0.6.0) | tool-validated | real scc.exe on 2.5: nested + same-named files compile, diagnostics map back |
| res check / inspect | tool-validated | 79 real resources (car build + vanilla Hella) clean; synthetic rule tests offline |
| res roundtrip | tool-validated | WolvenKit 9.1 on the dev machine; not in CI (no WolvenKit there) |
| Vehicle knowledge | in-game (partial) | Sonata tests 1-2: summon, paints, lights, plate, doors (also on the own animset), crash deformation, wheel placement after the animset fix (probe matches the rig); hood/trunk/windows on the own animset not verified |

## Next

See PLAN.md. Vehicle intel: the Sonata car-mod session sends verified findings;
fold each into vehicles.md, and into checks or templates where it generalises.

## Run / build

- Tests: `python tests/run_tests.py`
- Logs: invocation log in the forge home (`%LOCALAPPDATA%\CyberpunkForge\logs`); compile log in `<keep>/r6/logs/redscript_rCURRENT.log` with `--keep`
- From source: `cpforge.cmd <command>`; installed: `cpforge <command>`
- Release: bump `__version__`, CHANGELOG.md, this file; push main; CI green on
  the exact commit; push tag `vX.Y.Z`; the Release workflow publishes the zip
  and its SHA-256.
