# Changelog

## 0.9.3 - 2026-12-25

Checked with redscript 1.0.6: the script templates compile clean on 1.0.2, 1.0.5 and 1.0.6.

Fixed

- `cpforge logs` and `cpforge compile` showed no warnings for a game with
  redscript 1.0.6, also when two mods replaced the same method: that compiler
  writes only fatal errors to its log. Both now say so in `warnings_note`, and
  `check --compile` and `verify` list it as a gap. The note names what still
  finds such clashes: `redscript-cli lint`, and `cpforge conflicts` for mods
  that are in the game.

Changed

- What the forge knows about the compiler is stated per version: which errors
  each one hides, the migration box (1.0.6 leaves it out when the error popup
  is off), and how it reads `-outputCacheFile`.

## 0.9.2 - 2026-12-22

Added

- `cpforge doctor` warns about installed frameworks that are older than the
  first release for the installed game patch, with the version each one needs
  and where to get it (RED4ext, CET, ArchiveXL, TweakXL, Codeware, Mod
  Settings, Input Loader). After the 2.51 update it still said everything was
  fine with 2.5-era loaders in place.
- `cpforge plan` knows weapon names (pistol, rifle, shotgun, katana, ...): a
  new weapon is routed to the new-asset surface with TweakXL as second.

Fixed

- `cpforge new` wrote minimum framework versions that do not run on the game
  patch it recorded (ArchiveXL 1.28 for a 2.51 mod), and the Nexus kit repeated
  them. The minimum now follows the patch.
- The installer gave up after five seconds when it had to create the forge
  folder from outside a packaged app on a busy PC, and stopped with
  "redirected". It waits until that command has finished.
- A mistyped command that resembles nothing is answered with
  `cpforge capabilities` instead of an unrelated command.
- The native-plugin route and the README named game 2.5 as the SDK target; it
  is 2.51.

Changed

- RED4ext template: RED4ext.SDK pin moved from a8387fd to f9b8e14, which adds a
  missing inline in a header. A two-file plugin builds on it and its DLL reports
  runtime 3.0.88.65183.

## 0.9.1 - 2026-12-17

Fixed

- The modsettings template declared `OnAttach`/`OnDetach` `private`. The
  compiled bundle declares them public, and redscript 1.0.5 reports the
  override as `LESS_VISIBLE_OVERRIDE`, so `cpforge compile` and
  `check --compile` failed on a fresh project. Both are `public` now (template
  and the Mod Settings doc); the three redscript templates compile clean on
  redscript 1.0.2, 1.0.5 and the game's own 0.5.x compiler.

Changed

- RED4ext template: RED4ext.SDK pin moved from a34f0ad to a8387fd
  (2026-12-17, SDK 1.1.0), which declares game 2.51 (runtime 3.0.88.65183).
  A plugin built on the old pin declared 2.5 and is refused on a 2.51 game.
  The template builds and its DLL reports runtime 3.0.88.65183. The template
  now asks for RED4ext 1.32.0, the first release that runs on 2.51.
- `upstreams.json`: redscript tested on 1.0.5 and the SDK pin above; ArchiveXL
  1.29 and TweakXL 1.13 are held at the versions the vehicle notes were built
  with until an in-game test runs on them.

## 0.9.0 - 2026-12-15

Fixed

- The game's 2.51 update (exe 3.0.88.65183) showed `patch: null`. The build is
  in the version table now, and a build the table does not know is labelled
  from the exe's own ProductVersion (`game.version.patch_source`: `table` or
  `exe`).
- `cpforge new` wrote `game_patch: 2.5` into every manifest (and the Nexus
  kit's "Built for" line). It records the installed game's patch now, 2.51
  when no game is found.
- `cpforge doctor` said `ok` with no hint while the API index for the
  installed build was missing, so `api` lookups then failed. Doctor now has a
  `warnings` list (each with its `fix`) for a missing or stale index, an
  unlabelled build, missing core frameworks, no game found, installed skill
  copies that differ from the checkout (compared by content hash) and
  configured paths (`CP2077_ROOT`, `WOLVENKIT_CLI`, ...) that are gone.
  `problems` and the exit code still mean the forge itself is broken.
- `cpforge capabilities` printed 26 KB although the agent docs called it
  brief. It now lists each command with its required arguments (3 KB);
  `--full` adds every option, without repeating the global ones.
- The companion manifest's doctor entry (`python -m cpforge doctor`) failed
  outside the venv; it names the `cpforge` launcher now, and it reports the
  MCP bridge.

Added

- `cpforge res extract <resource path> [--out <folder>] [--archive <file>]
  [--serialize]`: unbundles one file from the game's own archives with the
  WolvenKit CLI (`unbundle --hash`), optionally with its WolvenKit JSON.
- Output is compact JSON when piped (indented at a terminal). A usage error
  carries `next`, the command to run next. `cpforge doctor --full` adds
  framework links, tool roles and every inventory row; the default report
  stays a few KB.
- `CLAUDE.md` points at `AGENTS.md`, the one home of the agent contract; the
  skill no longer repeats it. `QUALITY.md` records the scored state.
- The gate checks that every file the docs name is in the release zip and runs
  `Install.ps1 -DryRun` under Windows PowerShell 5.1. `Install.ps1` builds the
  venv from the base interpreter.

## 0.8.2 - 2026-12-11

AI-first contract: --json accepted on every command, capabilities and plan on every forge, an opt-in stdio MCP bridge (python forge_mcp.py: plan, capabilities, doctor, run), and an agent-contract test in the suite.

## 0.8.1 - 2026-12-05

Fixed

- `cpforge nexus` dropped the continuation lines of wrapped CHANGELOG bullets,
  so "What's new" sentences ended mid-phrase. Wrapped bullets are now joined
  into one bullet (section headings still stay out of the list).
- `cpforge res check` flagged WolvenKit's empty handle (`HandleRefId -1`) as a
  dangling reference, so unmodified vanilla rigs that carry one failed. A null
  handle is no longer reported.
- `cpforge res check` on many files failed with "The command line is too
  long" (through the `.cmd` launcher, about 40 long paths is enough). It now
  accepts a folder or a `.txt` list file (one path per line) as well as files.
- `cpforge check` now flags an engine gear list over 8 entries
  (`VEHICLE-GEARS`): nine entries corrupt memory on vehicle spawn, and every
  vanilla list has 6 to 8 (reverse + up to 7 forward).

Added

- `cpforge check` names `@if(ModuleExists(...))` guards its compile does not
  cover as a gap (`redscript compile against optional modules`): guarded code
  is not compiled against the optional mod by a `script_dependencies` compile,
  so errors inside the guard passed unseen. Compile once more with the
  optional mod added (`cpforge compile --deps ...`).
- Knowledge from shipped car mods: proving door/hood/trunk/window motion with
  a scratch CET probe (component transforms, not slots) and gating probes on
  simulation time; Blender 5.x has no Collada importer, so a `.dae`-only
  source is read with a small numpy reader; gear `maxSpeed` is physical m/s
  (fact `vehicle.gear_maxspeed`, docs-tier).

## 0.8.0 - 2026-12-03

Fixed

- `cpforge` kept working only until its folder was moved or renamed: the
  launcher and the venv's editable install both stored the old path. The
  checkout's `cpforge.cmd` now always runs its own `src`, the launcher on PATH
  hands over to it, and `cpforge doctor` reports a launcher that points at
  another folder (with the fix) instead of saying everything is fine.
- `api diff --project` judged hooks against the removal lists after `--limit`
  had cut them, so a patch that removed more than 60 members could hide broken
  hooks. Hooks are now checked against the full lists.
- `undeploy`, `deploy` and `bump` followed paths from the deploy receipt and
  the manifest wherever they pointed. A path that leaves the game folder or
  the project is now refused, and backup locations are stored relative to the
  project so a moved project still restores its backups.
- `Install.ps1` and `Uninstall.ps1` rewrote the user PATH from its expanded
  form, turning `%VAR%` entries into literal text. They now edit the raw
  registry value, keep its type and tell running programs about the change.
- A wrong command line printed argparse usage on stderr. It now answers like
  every other failure: JSON on stdout with the error, the closest command
  (`did_you_mean`), the usage line and a `fix`; exit 2.
- Installed TweakXL files that put a tab after a value (16 of 1,764 on the test
  install) were skipped as unreadable by `tweak show`, `conflicts` and `check`;
  they are read now, the way the game reads them.
- A damaged or hand-edited deploy receipt, index file or cache file is a named
  failure with a `fix` (exit 2) or is rebuilt, never an internal error.

Faster

- Installed TweakXL YAML is parsed with libyaml and cached per file in the
  forge home (checked by size and modification time). On a 2.5 install with
  1,764 YAML files: `tweak show` 50.7 s to 0.6 s, `conflicts` 47.9 s to 1.7 s
  (the first run after mods change re-reads only the changed files),
  `index` 70 s to 15 s.
- The index is stored in sections and loaded on demand: `doctor` 1.05 s to
  0.5 s, `tweak search` 1.1 s to 0.5 s, `api versions` reads headers only. An
  existing index is converted in place the first time it is read.
- Start-up: only the requested command's arguments are built and no help
  formatter is created unless help is printed. About 40 ms less on every
  command; `--version` answers at interpreter speed.

Added

- `cpforge verify [--quick]`: every check a project has (check, compile,
  package, zip validation, deploy preview) in one run that ends in a
  `failures` list of `{check, file, cause}`.
- `--pick <path>` and `--compact` on every command: print one part of the
  result (`cpforge doctor --pick game.version.patch`) or the JSON without
  indentation.
- `cpforge new` starts the project as a Git repository with a first commit
  (`--no-git` to skip; skipped when the folder already had files or belongs to
  a repository); `bump` names the tag to create. The package receipt records
  the commit it was built from (`source`).
- `capabilities` lists `--pick` and `--compact` under `global`.
- `uabs-companion.json` describes the forge to the companion tool bundle.
- `doctor` reports when installed scripts changed since the index was built,
  and whether the fast YAML parser is in use.
- `package`, `bump` and the installer keep the current result plus one
  rollback and report what they removed. The installer makes no backup of an
  agent skill that is already identical.
- The invocation log records the error text of a failed run and is capped at
  1 MB (one previous file kept).
- `Install.ps1` run from a shell whose new AppData folders are redirected (one
  started by a packaged app) now creates the real folder itself and continues;
  it stops with exit 4 only when that fails.
- `python tests/gate.py [--quick]`: the forge's own gate (suite, command line,
  every template through the real CLI, cold-start budget, reproducible source
  archive, and against an installed game a doctor run and a template compile).
  CI and the release workflow run it; CI also runs on Python 3.15.
- Releases attach a manifest with the size and SHA-256 of every file in the
  source zip.

## 0.7.2 - 2026-12-01

- The forge's data folder can no longer end up in the Claude desktop app's
  private package cache. Measured from both sides: in a shell the app started,
  a new folder directly under `%LOCALAPPDATA%` is redirected into
  `Packages\<package>\LocalCache\Local`, but writes inside a folder that
  already exists there (a new file, an append, a new subfolder) land in place.
- `appdata_guard` now probes where the forge writes: inside
  `%LOCALAPPDATA%\CyberpunkForge` when it exists, else the AppData root. In
  0.7.1 it always probed the root, so it also stopped installs and updates
  from such a shell after the real folder existed, when their writes would
  have landed correctly.
- When `%LOCALAPPDATA%\CyberpunkForge` does not exist yet and creating it would
  be redirected, the forge uses `%USERPROFILE%\.cyberpunk-forge` for its index,
  logs and build dependencies, which every program can see. `cpforge doctor`
  reports `home: fallback` with the reason and the fix (run `Install.ps1` from
  a terminal the app did not start; the forge then uses the AppData folder).

## 0.7.1 - 2026-12-01

- `Install.ps1` and `Uninstall.ps1` stop before touching AppData when the
  shell's AppData writes are redirected by MSIX package virtualization (a shell
  the Claude desktop app started). There, the launcher, index and build
  dependencies landed in `%LOCALAPPDATA%\Packages\<package>\LocalCache\Local`:
  the forge looked installed inside the app and was missing everywhere else.
  The installer now prints one line saying to run it from a terminal the app
  did not start, and exits 4.
- The check (`appdata_guard.py`, standard library only) uses the package API,
  the path, and a probe file: the package API alone reported "no package" in
  an agent shell whose writes were still redirected.
- `cpforge doctor` has a `home` section (checked only when the forge home is
  under `%LOCALAPPDATA%`): `ok`, or `redirected` with the reason
  and the fix.

## 0.7.0 - 2026-12-01

- `cpforge compile` and `check --compile` work with redscript 1.0. They now
  drive the game's compiler library (`engine/tools/scc_lib.dll`, redscript
  0.5.28 or newer) in a child process instead of `scc.exe`. With redscript 1.0,
  `scc.exe` looked for the game two folders above the scratch, ignored
  `-outputCacheFile` and opened a modal "REDscript error" box on every failed
  compile; the library route turns that box off.
- The scratch is a game-like root (`<tmp>/r6/scripts`, `<tmp>/r6/cache`), and
  plugin-shipped `.reds` are copied into it. redscript 1.0 rewrites scripts in
  place when it migrates them, so live plugin folders (hard-linked into
  mod-manager staging) are never handed to it. Its "REDscript migration" prompt
  cannot be turned off: the compile runs on a hidden desktop and the forge
  answers Cancel, so nothing is rewritten; the result lists it in
  `dialogs_declined`.
- Diagnostics: the redscript 1.0 log layout (`error[CODE]: ...` plus a
  ` --> file:line:col` line) is parsed and mapped back to the project file and
  line. When only other mods fail, the project gets no error of its own: the
  result names them in `blocking_mods` and `check` reports one RS-COMPILER
  finding that says the project's files were clean. `compiler_version` reports
  the compiler that ran (1.0 logs it).
- Templates: redscript, modsettings and input declare redscript 1.0.2 as the
  minimum (was 0.5.31); all three compile clean on 1.0.2 and on 0.5.32.
- RED4ext template: RED4ext.SDK pin moved from 0f5eba4 to a34f0ad
  (2026-11-13). Same `Api` headers and CMake files; the template builds and the
  DLL reports runtime 3.0.88.46235 (game 2.5).

## 0.6.2 - 2026-11-25

- `cpforge plan`: garment words (jacket, coat, shirt, skirt, hat, glasses and
  the rest) now match whole words only, plurals included. In 0.6.1 "skirt"
  matched inside "outskirts" and sent location requests to the new-asset
  route. A garment word now names the asset outright, so "add a skirt to a
  vendor" routes to new-asset first, with tweak-data as also relevant, and
  scaffolds `--kind archivexl --kind tweakxl`.

## 0.6.1 - 2026-11-25

- `cpforge.cmd` (run from the source folder) now returns the forge's exit code.
  With a `.venv` present it always returned 0, because `%ERRORLEVEL%` inside a
  parenthesised block is read before python runs. Findings (1), named failures
  (2) and bugs (3) now reach the shell and CI scripts again.
- `cpforge plan` sends garment words (jacket, coat, shirt, shoes, hat, glasses,
  hoodie and similar) to the new-asset route. "add a new jacket to a vendor"
  used to suggest TweakXL alone; it now scaffolds `--kind tweakxl --kind
  archivexl`.
- README rewritten: cover image, terminal screenshots taken from real runs,
  every command and claim checked against the code. New `docs/icon.svg` mark.

## 0.6.0 - 2026-11-15

Audit release: safety and correctness fixes, no new commands.

- `deploy` no longer writes through hard links. Vortex deploys by hard link, so
  `deploy --force` over a Vortex-managed file used to change the copy in the
  mod manager's staging folder too, and `undeploy` did not repair it. Files are
  now replaced by rename.
- `deploy` refuses to overwrite a file it deployed earlier that was edited in
  the game folder since (`--force` saves the edited copy first). A deploy that
  stops halfway (a locked file, a file where a folder must go) now writes a
  receipt for what it wrote, so `undeploy` can take it back out.
- `undeploy` keeps the receipt when the game folder is not reachable (it used
  to delete it and remove nothing), and names the backup of any file it left in
  place because it changed after deploy.
- `compile` and `check --compile` compile all of `game/r6/scripts`: loose
  `.reds` files were skipped, and two files with the same name in different
  folders overwrote each other in the scratch copy. Compiler errors point at the
  exact project file.
- A compile timeout stops only its own compiler; it used to end every
  `scc.exe` on the machine, including the game's own startup compile.
  `compile --keep` no longer clears a `scripts` folder the forge did not create.
- Ordinary bad input is now a finding or a named failure instead of an internal
  error (exit 3): malformed `info.json`, `.archive.xl` or Audioware manifest, a
  damaged archive next to an `.archive.xl`, a damaged index, a truncated
  `tweakdb.bin` or `.str`, `res check` with no game found, `new` with `:` or
  `?` in the name, and tools that cannot be started or do not finish.
- `cpforge game`/`doctor` counted loose files as redscript mods, and with `[`
  in the game path counted nothing; `logs` found no logs in such a folder.
- Templates escape quotes and backslashes in the mod name, description and
  author, so `info.json`, Lua and redscript stay valid.
- `new --force` into an existing project names the new files after the
  project's id, not the name given on the command line, and does not repeat
  version mirrors.
- A version mirror whose file is gone or whose pattern no longer matches is
  reported by `check` (`VERSION-FILE-MISSING`, `VERSION-PATTERN`) and listed
  under `skipped` by `bump`, instead of being passed over silently.
- The `source/` secret scan no longer skips everything when the project lives
  under a folder named `build`; an Anthropic key is reported once, not twice.
- A tool variable (`CPFORGE_LUA`, `WOLVENKIT_CLI`) pointing at a missing file no
  longer hides the same tool on PATH. `conflicts` without an index still
  reports archive and tweak conflicts.
- `validate` reads only text members for the secret scan, instead of inflating
  every `.archive` into memory (a 300 MB archive used 600 MB).
- Packaging: SPDX license expression in `pyproject.toml` (the table form stops
  working in setuptools in 2027). CI also runs Python 3.14.

## 0.5.1 - 2026-11-15

- `knowledge vehicles`: doors are confirmed animating in game on a car's own
  animset copy, and the wheel fix is confirmed by the in-game slot probe
  (wheel slots match the rig). Hood, trunk and window animation on an own
  animset is marked not verified.

## 0.5.0 - 2026-11-15

- `cpforge res check` on an `.ent` checks the animset/rig pairing: every
  animset the entity plays must embed the rig of its `deformation_rig`
  component (the project's own `.anims` is read through WolvenKit), and must be
  listed in `resolvedDependencies`. A car that keeps the base car's `.anims`
  with its own deformation rig gets `RES-ENT-ANIMSET-RIG`: in game that draws
  the wheels at 2 x the car's suspension position minus the base car's.
  Calibrated on a real car: its current entity passes, the same entity pointed
  back at the base car's animset is flagged, and the vanilla entity passes.
- `knowledge vehicles`: the animset/rig pairing and `animations.hash`, an
  in-game slot probe for CET (out-parameters come back as return values), the
  fuel-port component to drop, results from in-game tests, and new pitfall rows.

## 0.4.0 - 2026-11-15

- `cpforge res check | inspect | roundtrip <files>` for game resources (CR2W or
  WolvenKit JSON):
  - check: repeated or dangling handle ids, repeated compiledData BufferIds,
    numeric empty ResourcePaths, CruidDict vs chunk ids, `components` vs chunks,
    mesh submesh count vs each appearance's chunkMaterials, material entries vs
    instances, lights without type or zone, proxy without proxy component, and
    every referenced resource looked up in the project's `source/archive` and the
    game's archives (bare hashes are named from the project tree).
  - inspect adds components, meshes, lights (type, zone, binding), slots and
    proxy per appearance; roundtrip proves CR2W -> JSON -> CR2W gives the same
    bytes.
  - Calibrated on a real car build and the vanilla Archer Hella: 79 files clean,
    0 unresolved references; a copied appearance with repeated handles is
    flagged with the same cause WolvenKit fails on.
- `check` warns about resource paths in tweaks that exist in neither the project
  nor any game archive (`TWEAK-RESOURCE`), and about a car based on a
  `_player` record that is not appended to `Vehicle.vehicle_list`
  (`VEHICLE-NOT-LISTED`).
- Fixed: YAML flats and references on records that live only in the vanilla
  `.tweak` sources (e.g. `Vehicle.vehicle_list`) were reported as missing;
  `cpforge tweak exists` now finds them too and says where.
- Fixed: a corrupt CR2W (WolvenKit leaves an empty .json) and a binary `.json`
  game resource are reported per file instead of stopping the command.
- `knowledge vehicles` covers the whole car build: extraction, frame and mesh
  conventions, rigs and steering, glb import rules, materials, lights, `.app`/
  `.ent` compiledData, `.phys`, TweakXL/dealer/localization/inkatlas, and a
  pitfall table, from a complete car project.

## 0.3.0 - 2026-11-14

- Vehicles: `cpforge plan` routes car, bike and vehicle requests to a new
  `vehicle` route, and `cpforge knowledge vehicles` documents the conventions
  read from vanilla 2.5 cars and WolvenKit 9.1 round trips in a real vehicle
  project: reference rigs and additive door/hood/trunk clips, base rigs by
  wheelbase and track, the model frame, bone-local unskinned part meshes,
  submesh naming, light zones in vertex colour and the `lightType` bits, mesh
  import onto vanilla templates, the WolvenKit tangent sign, and the material
  JSON layout.
- WolvenKit CLI is found without `WOLVENKIT_CLI` when it sits in the dotnet
  tools folder or the Reverse THIS! kit folder; `cpforge doctor` shows the path.
- Release notes say how to rebuild the source zip byte for byte (`TZ=UTC git
  archive`; zip timestamps are local time).

## 0.2.0 - 2026-11-14

- `.tweak` files (RED TweakDB syntax) are checked: records, attributes, typed
  fields, inline records with a base, top-level flats, and the line of the
  first missing `;` or `,`, unclosed string or bracket. Bases and record
  references are checked against TweakDB, the vanilla sources and installed
  tweaks. The parser reads every vanilla `.tweak` file of a 2.5 install and 71
  installed mod files without a finding.
- Calls to engine natives that vanilla never declares (the `LogChannel` trap)
  are flagged before compiling: `RS-NATIVE-ONLY` when nothing declares the
  function, `RS-NATIVE-VIA-MOD` when it compiles only because another installed
  mod declares it. Mods listed in `script_dependencies` or `requires` count.
- `cpforge api versions` lists stored indexes; `cpforge api diff <old> <new>`
  reports removed and added classes, methods, fields, globals, enum values and
  TweakDB records and changed signatures between two game patches, and with
  `--project` the project's hooks that point at removed API.
- The index now includes base-less `.tweak` records (`baseState { }`) and
  dotted record names; on 2.5 that is 76.3k records instead of 75.3k. Index
  schema 3: run `cpforge index` once.
- CI runs the installer twice, then the uninstaller, on Windows. A tag `vX.Y.Z`
  publishes the release from a commit with a green CI run: the tag must match
  the version and the CHANGELOG, the source zip is built twice and compared,
  and its SHA-256 is attached.

## 0.1.0 - 2026-11-14

First release.

- `cpforge` CLI with JSON output and stable exit codes: doctor, capabilities,
  plan, knowledge, facts, game, index, api, tweak, hash, archive, conflicts,
  logs, explain, templates, new, check, compile, build, package, validate,
  deploy, undeploy, bump, nexus.
- Local index of the installed game: vanilla script source and native RTTI
  from the REDmod DLC, installed mods' `.reds`, vanilla TweakDB source.
- Readers for `.archive` (RDAR index, FNV-1a 64 path hashes), `tweakdb.bin`
  (record IDs and type keys) and REDmod `tweakdb*.str` name tables, each
  checked against a 2.5 install.
- Project checks: hook targets, record types and references, ArchiveXL paths
  inside the built archive, CET events, Input Loader XML, REDmod and Audioware
  manifests, version mirrors, leaked API keys; optional redscript compile with
  the game's `scc.exe` on a scratch copy.
- Nine templates: redscript, modsettings, cet, tweakxl, archivexl, input,
  red4ext, audioware, redmod.
- Deterministic packaging with receipts, zip validation, deploy/undeploy with
  backups, version bump with last-known-good copy, Nexus page kit.
- Agent skill, installer and uninstaller.
