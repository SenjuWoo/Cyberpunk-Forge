# WolvenKit

The resource editor for Cyberpunk 2077 (meshes, textures, entities,
appearances, archives). The forge does not replace it; it drives the CLI for
the repeatable parts and checks the results.

- GUI: create the project, edit resources, preview.
- CLI (`WolvenKit.CLI.exe`, tool name `cp77tools`): `pack <folder> -o <out>`
  builds an `.archive`; `unbundle`/`uncook` extract from game archives;
  `export`/`import` convert raw files; `hash` prints FNV-1a hashes.
- The forge finds it through `WOLVENKIT_CLI=<path to WolvenKit.CLI.exe>`, PATH,
  the dotnet tools folder, or the Reverse THIS! kit folder. `cpforge doctor`
  shows which path it uses.
- Vehicle work (mesh import onto vanilla templates, tangent sign, material
  JSON): see `cpforge knowledge vehicles`.
- `cpforge res check` on many files: pass a folder or a `.txt` list file (one
  path per line). A long path list hits the Windows command-line limit through
  the `.cmd` launcher (about 40 long paths), long before the per-file WolvenKit
  calls themselves are a problem.
- A vanilla file to copy from: `cpforge res extract <resource path> --out
  <folder> [--serialize]` finds the vanilla archive that holds it and runs
  `unbundle <archive> -o <folder> --hash <fnv1a64>` (about 15 s per call with
  WolvenKit CLI 9.1.1; `--serialize` adds the WolvenKit JSON).
- A `HandleRefId` of `-1` is WolvenKit's empty handle, not a dangling
  reference: vanilla rigs carry it (for example `woman_base.rig` in
  `ikSetups`), and `cpforge res check` ignores it.
- Releases: https://github.com/WolvenKit/WolvenKit/releases

Keep extracted game files out of public repositories; ship only your own
resources.
