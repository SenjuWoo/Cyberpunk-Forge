# Decisions

- **CLI first, JSON always.** Agents parse; people read the same JSON or the
  README. An MCP server may come later as an opt-in wrapper; nothing needs a
  running server.
- **Installed game over documentation.** The index is built from the user's
  own REDmod sources, `metadata.json` and installed `.reds`. File formats in
  `facts.json` were confirmed by running the readers against a 2.5 install
  (archive index sizes, 39/39 ArchiveXL factory hashes, TweakDB IDs and type
  keys).
- **No game data in the repository.** Tests build a fake game tree.
- **RED4ext.SDK pinned to a commit** (0f5eba4, moved to a34f0ad in 0.7.0 and to
  a8387fd, game 2.51, in 0.9.1; f9b8e14 in 0.9.2; each after a test build), not tag 1.0.0: the tag declares 2.31
  as the latest runtime and RED4ext refuses such a plugin on 2.5. Move the pin
  only after a CI build.
- **Fetched build dependencies live in the forge home** (short path): the SDK's
  generated headers exceed MAX_PATH under deep project folders and git skips
  them silently.
- **Compile with dependencies only.** The standalone `scc.exe` can overflow its
  stack on a full large load order; `script_dependencies` in `cpforge.json`
  lists the r6/scripts folders a mod needs. Plugin-shipped `.reds` are always
  copied into the scratch and passed as extra script paths.
- **Compile through `scc_lib.dll`, not `scc.exe`** (0.7.0). redscript 1.0's
  `scc.exe` resolves the game root from the `-compile` folder, ignores
  `-outputCacheFile` (1.0.6 takes its value as the cache file) and always opens a modal error box; the C API can turn the
  box off. The migration prompt of 1.0.0 to 1.0.5 cannot be turned off and rewrites files on
  OK, so sources are scratch copies and a hidden-desktop watcher answers Cancel.
- **Templates log with `FTLog`.** `LogChannel` is native-only in vanilla and
  fails to compile without a logging-headers mod.
- **Deploy is explicit and reversible.** Receipt with hashes, backups of
  anything overwritten, undeploy removes only files still matching their hash.
- **.tweak checks are structural, calibrated on the real corpus.** The parser
  must read every vanilla `.tweak` file without a finding before a rule ships;
  base and reference misses are warnings because resolution (package, `using`,
  record types) is inferred, not documented.
- **Native-only calls are judged by declaration origin.** A global is flagged
  only when metadata.json lists it and no vanilla script declares it; redscript
  intrinsics and mod-defined script functions are never flagged.
- **Resource rules are calibrated on vanilla files.** A `res check` rule ships
  only if every vanilla Archer Hella file passes it; missing `base\`/`ep1\`
  references are listed, not warned, because vanilla files reference a few
  resources that never shipped.
- **Releases come from tags on green commits.** The Release workflow checks the
  tag against `__version__` and CHANGELOG and requires a successful CI run on
  that SHA before it publishes.
- **Deterministic packages.** Sorted entries, fixed timestamps, forward
  slashes; the same input gives the same bytes.
- **One gate** (0.8.0). `tests/gate.py` is the definition of done for the
  forge, locally and in CI; `cpforge verify` is the same idea for a mod
  project. Both end in `failures` as `{check, file, cause}` and list what they
  skipped and why.
- **The checkout runs itself** (0.8.0). `cpforge.cmd` puts its own `src` first
  on `PYTHONPATH`, and the launcher on PATH only hands over to it. Nothing that
  runs the forge depends on an absolute path recorded at install time except
  that one launcher line, which doctor checks.
- **Derived data is cached, keyed by what it was derived from** (0.8.0).
  Installed TweakXL files are parsed once per (size, mtime) into
  `<home>/cache`; the index is split so a command loads only the section it
  reads. A cache is never the source of truth: deleting the forge home loses
  nothing but time.
- **libyaml when present, same documents either way** (0.8.0). The pure
  loader rejects tab indentation that libyaml and TweakXL accept, so it retries
  with tabs expanded.
- **Paths read from files are confined** (0.8.0). A receipt or manifest travels
  with a project folder; a path from one is never followed outside the game
  folder or the project (`util.inside`). The check is on the path as written:
  a link or junction inside the game folder is the user's own layout (mod
  managers build them), so a path through one is followed and the link itself
  is never removed.
- **Current plus one rollback** (0.8.0). Packages, known-good zips and skill
  backups keep the newest earlier copy and remove the rest, and say what they
  removed. Git and tags hold the history.
- **The command line is built per command** (0.8.0). Only the requested
  subcommand's arguments are created, and no help formatter unless help is
  printed; `capabilities`, help and an unknown command build everything.
