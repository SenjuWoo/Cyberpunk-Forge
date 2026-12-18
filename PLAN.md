# Plan

Open rows only. Finished work leaves at release; `CHANGELOG.md` and Git are
the archive.

| ID | Task | Status | Depends on | Verify |
|---|---|---|---|---|
| N1 | Phantom Liberty / Dogtown helpers: district and fast-travel data read from the install | pending | - | cmd:python tests/run_tests.py |
| N2 | Vehicles: mark hood, trunk and window animation on an own animset once confirmed in game (doors are); then a `vehicle` template (base-car copy + record + listing) and the car project's generic tools as commands (glb reader/writer with the WolvenKit tangent sign, rig editor that keeps bone order, `.app` handle re-id and compiledData rebuild, `.phys` affine fit, light placement from vertex-colour zones) | blocked: user's in-game test | - | user's in-game test, then cmd:python tests/gate.py |
| N3 | `res check`: light zones per light submesh (needs the vertex colours from the mesh buffer, not in the JSON) | pending | - | cmd:python tests/run_tests.py |
| N4 | Field-type check for `.tweak` and YAML values against the record schema | pending | - | cmd:python tests/run_tests.py |
| N6 | Redscript version in `doctor` without a compile (the DLL has no version resource; the C API may expose one) | pending | - | cmd:cpforge doctor --pick game.frameworks |
| N7 | Low verifier notes: the no-libyaml tab fallback leaves a line with an apostrophe in an unquoted value unreadable; two first reads of a schema-3 index at the same moment can make one report "unreadable" once | pending | - | cmd:python tests/run_tests.py |
| N8 | Intermittent installer-test failure: during one `Install.ps1` run (2026-12-17, 0.9.1, other heavy jobs running on the PC) `test_redirect_fallback_creates_folder_then_rechecks` returned exit 4 "redirected" and stopped the install; it passed in the gate, in the next two installs and in four direct runs (pwsh with and without PSModulePath, hidden Windows PowerShell twice). Suspect: the 5 s deadline of the WMI mkdir in `New-ForgeHomeOutsidePackage` under load; confirm with a timing log before changing it | pending | - | cmd:python tests/run_tests.py under load, then Install.ps1 |

## Not planned

- Downloading mods, frameworks or game files.
- Uploading to Nexus (the forge writes the kit; publishing stays manual).
- Launching the game.
