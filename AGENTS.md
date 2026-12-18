# AGENTS.md - Cyberpunk Forge runbook

## Agent contract

- Entry: `cpforge <command>` once `Install.ps1` has run; from the checkout
  `cpforge.cmd <command>` (or `python -m cpforge` with `src` on `PYTHONPATH`).
- Output: one JSON document on stdout, indented at a terminal and compact when
  piped. `--json` is accepted on every command (output is always JSON);
  `--pick <path>` prints one part, `--compact` forces compact output.
- Exit codes: 0 ok, 1 findings, 2 named failure or usage error (read `fix`),
  3 forge bug. A usage error is one JSON envelope on stdout with `error`,
  `fix` and `next` (the command to run next), stderr empty, exit 2.
- `--help` and `--version` never start an action; no command prompts.
- Doctor / plan / verify: `cpforge doctor` (`problems` = forge broken, exit 1;
  `warnings` = what this PC lacks, each with its fix: no game, no index for
  this build, unknown patch, installed skill drift by content hash, a
  configured path that is gone), `cpforge plan "<task>"`, `cpforge verify`
  in a mod project (`--quick` skips the compile).
- Listings stay under 8 KB by default: `capabilities` lists commands and
  required arguments (`--full` adds every option), `doctor` (`--full` adds
  framework links, tool roles, every inventory row).
- MCP: opt-in stdio bridge `python forge_mcp.py` (tools `plan`,
  `capabilities`, `doctor`, `run`); never started or registered automatically.
- Conformance: `tests/test_agent_contract.py` runs in the suite, the gate and CI.

## Sources of truth

- Version: `src/cpforge/__init__.py` (`__version__`). Mirrors checked by tests:
  `CHANGELOG.md` top entry, `STATE.md`, `skills/cyberpunk-forge/SKILL.md`.
- Domain facts: `src/cpforge/knowledge/facts.json` (each with tier + source),
  `frameworks.json`, `routes.json`, `errors.json`. Change data, not prose.
- Installed game beats docs: what `cpforge api`, `tweak` and `archive` read
  from the install wins over memory.
- Records: `STATE.md` (current truth), `PLAN.md` (open rows only),
  `QUALITY.md` (scored evidence), `DECISIONS.md`, `CHANGELOG.md`.

## Where the logic lives

| Module | Job |
|---|---|
| `cli.py` | argparse (one subcommand built per run), JSON output, `--pick`/`--compact`, exit codes, invocation log |
| `util.py` | forge home, hashes, exe versions, `inside` (path confinement), `pick`/`emit` |
| `doctor.py`, `verify.py` | health report (problems vs warnings); every project check in one `failures` list |
| `game.py` | game discovery (arg, env, Steam, GOG, Epic), versions, frameworks, inventory |
| `index.py` | API + TweakDB index per exe build, stored in sections, loaded on demand |
| `archive.py`, `tweakdb.py`, `tweaksrc.py` | RDAR, tweakdb.bin, .str, TweakXL YAML, RED `.tweak` sources |
| `resource.py` | WolvenKit JSON: `res check`/`inspect`/`roundtrip` |
| `redscript.py`, `scc_child.py` | scratch compile through scc_lib.dll (child process, no dialogs) |
| `appdata_guard.py` | MSIX AppData-redirect check, run by Install/Uninstall.ps1 |
| `check.py`, `project.py`, `package.py`, `deploy.py`, `build.py` | project validation, manifest and templates, deterministic zip, receipts, CMake/WolvenKit builds |
| `logs.py`, `conflicts.py`, `nexus.py`, `knowledge.py` | as named |
| `forge_mcp.py` | opt-in MCP bridge over the CLI |
| `tools/PathTools.ps1`, `tools/release_manifest.py` | user PATH edits; release manifest |
| `tests/gate.py` | the gate: suite, command line, templates, cold start, source archive, installer dry run, real game |

## Loop

1. `python tests/gate.py --quick` while iterating; `python tests/gate.py`
   before a commit that ships. Done means its `failures` list is empty.
   `python tests/run_tests.py` is the suite alone.
2. A bug fix starts with a failing test (`tests/test_cpforge.py`,
   `tests/test_hardening.py`, `tests/test_install_scripts.py`; fleet rules:
   `tests/test_fleet.py`).
3. A speed change needs a before and after number in the commit or STATE.md.
4. Ordinary bad input (malformed project file, damaged index, missing game) is
   a finding (exit 1) or a named failure (exit 2), never exit 3.

## Release

1. Bump `__version__`; write the `## X.Y.Z - YYYY-MM-DD` CHANGELOG entry; update
   `STATE.md` and the SKILL.md version line. `python tests/gate.py`: `failures` [].
2. Push main; wait for CI and CodeQL green on that SHA; check open alerts.
3. Tag `vX.Y.Z` on that SHA and push the tag. The Release workflow re-runs the
   gate and publishes the source zip, `.sha256` and manifest. Never move a
   published tag; a mistake gets a new patch version.
4. Confirm the asset digest equals a local `TZ=UTC git archive` of the commit.
5. Install on this PC: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File
   Install.ps1` (what `START-HERE.bat` runs), then `cpforge doctor`: installed
   skill copies `ok`, launcher `ok`. Record the evidence in `STATE.md`.

## Boundaries

- Game folder, mod-manager staging, saves and other tools are read-only
  inputs. Writes: the project, the forge home, and the game only via `deploy`.
- No downloads of mods or tools, no uploads, no game launch.
- Never commit game files or anything extracted from them (tests use synthetic
  fixtures).
- Paths with spaces, `!`, parentheses: pass argv lists, never shell strings.
- Batch/PowerShell files CRLF, everything else LF (`.gitattributes`).
- Evidence tiers stay separate: static, compile, package, load, gameplay.

## Learning loop

- Before working, read `lesson-inbox/` and judge each lesson on its merits: reproduce a defect and fix it with a
  test, apply anything else that holds, then close it with `lesson.py done <file> --into "<file or commit>"`
  (or `--into "rejected: <reason>"`).
- What you learn about another owner's tool, forge or skill that the next agent should not have to rediscover
  goes to that owner with the bundle's `lesson.py drop <owner>`; a defect is only one case of that.
