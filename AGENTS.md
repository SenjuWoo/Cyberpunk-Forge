# AGENTS.md - Cyberpunk Forge runbook

## Sources of truth

- Version: `src/cpforge/__init__.py` (`__version__`). Mirrors checked by tests:
  `CHANGELOG.md` top entry, `STATE.md`, `skills/cyberpunk-forge/SKILL.md`,
  `pyproject.toml` (reads the attribute).
- Domain facts: `src/cpforge/knowledge/facts.json` (each with tier + source),
  `frameworks.json` (detection markers, repos, Nexus pages), `routes.json`
  (task routing), `errors.json` (log signatures). Change data, not prose.
- Installed game beats docs: anything the forge can read from the install
  (`cpforge api`, `cpforge tweak`, `cpforge archive`) wins over memory.

## Where the logic lives

| Module | Job |
|---|---|
| `cli.py` | argparse (one subcommand built per run), JSON output, `--pick`/`--compact`, exit codes, invocation log |
| `util.py` | forge home, hashes, `inside` (path confinement), `stat_files`, `pick`/`emit` |
| `verify.py` | `cpforge verify`: every project check, one `failures` list |
| `game.py` | game discovery (arg, env, Steam, GOG, Epic), versions, frameworks, inventory |
| `index.py` | API + TweakDB index from REDmod sources, metadata.json, installed .reds; stored in sections (`meta.json`, `api.json.gz`, `tweaks.json.gz`), loaded on demand |
| `archive.py`, `tweakdb.py` | binary readers (RDAR, tweakdb.bin, .str), TweakXL YAML (libyaml, per-file cache in the forge home) |
| `tweaksrc.py` | RED `.tweak` source parser (structure, records, strings) |
| `resource.py` | WolvenKit JSON: `res check`/`inspect`/`roundtrip`, animset/rig pairing |
| `redscript.py`, `scc_child.py` | scratch compile through scc_lib.dll (child process, no dialogs), diagnostics parser (0.5 and 1.0 logs), static hook checks |
| `appdata_guard.py` | MSIX AppData-redirect check (package API, path, write probe); run standalone by Install/Uninstall.ps1, reported by doctor |
| `check.py` | project validation, reports errors / warnings / gaps / checked |
| `project.py` | manifest, templates, bump, changelog parsing |
| `package.py` | deterministic zip, receipt, zip validation, secret scan |
| `deploy.py` | deploy/undeploy with receipt and backups; writes by rename (hard-link safe) |
| `build.py` | CMake (RED4ext) and WolvenKit CLI (archive) builds |
| `logs.py`, `conflicts.py`, `nexus.py`, `knowledge.py`, `doctor.py` | as named |
| `tools/PathTools.ps1`, `tools/release_manifest.py` | user PATH edits for the installers; release manifest |
| `tests/gate.py` | the gate: suite, command line, templates, cold start, source archive, real game |

## Loop

1. `python tests/gate.py --quick` while iterating; `python tests/gate.py`
   before a commit that ships. It ends in `failures`; done means that list is
   empty. With the game installed the full gate also runs doctor and a
   template compile. `python tests/run_tests.py` is the suite alone.
2. A bug fix starts with a failing test (`tests/test_cpforge.py`,
   `tests/test_hardening.py`, `tests/test_install_scripts.py`).
3. A speed change needs a before and after number in the commit or STATE.md.
4. Update `CHANGELOG.md`, `STATE.md`, `skills/cyberpunk-forge/SKILL.md` and
   bump `__version__` together. Release: push, wait for CI on that commit, tag
   `vX.Y.Z` (the Release workflow publishes zip, SHA-256 and manifest), then
   `Install.ps1` and `cpforge doctor`.
5. Ordinary bad input (malformed project file, damaged index or game file,
   missing game) is a finding (exit 1) or a named failure (exit 2), never
   exit 3. Exit 3 is reserved for forge bugs.

## Boundaries

- Game folder, mod-manager staging, saves and other tools are read-only
  inputs. Writes: the project, the forge home, and the game only via `deploy`.
- No downloads of mods or tools, no uploads, no game launch.
- Never commit game files or anything extracted from them (tests use synthetic
  fixtures).
- Paths with spaces, `!`, parentheses: pass argv lists, never shell strings.
- Batch/PowerShell files CRLF, everything else LF (`.gitattributes`).
- Evidence tiers stay separate: static, compile, package, load, gameplay.

## Agent contract (all forges)

- Every command accepts `--json` (JSON on stdout; errors are one JSON envelope on stdout, stderr stays empty, exit 2 = usage). `--version` exits 0.
- ``cpforge.cmd <cmd>`` — `capabilities` is brief by default (full dump behind its flag); `doctor` and `plan "<task>"` exist on every forge.
- MCP: opt-in MCP bridge `forge_mcp.py`: tools `plan` / `capabilities` / `doctor` / `run`, stdio, never auto-started.
- Conformance: this repo's `test_agent_contract.py` runs in its suite/CI.
