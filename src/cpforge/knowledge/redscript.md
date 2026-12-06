# redscript

Script mods in `r6/scripts/<Mod>/*.reds`, compiled by redscript every time the
game starts. Log: `r6/logs/redscript_rCURRENT.log`.

## Loop

1. Find the real target: `cpforge api class PlayerPuppet --filter Attached`,
   `cpforge api search OnAction --kind func`. The index comes from your own
   install (vanilla source in `tools/redmod/scripts`, natives from
   `tools/redmod/metadata.json`, plus installed mods), so it matches your patch.
2. Write the hook. `cpforge check` confirms the class and method exist (and
   suggests close names when they do not).
3. `cpforge check --compile` runs the game's own compiler library
   (`engine/tools/scc_lib.dll`, redscript 0.5.28 or newer) on a scratch copy with
   your mod plus `script_dependencies` from `cpforge.json` and copies of the
   plugin-shipped `.reds`. No dialog opens, and the live `r6/cache`, `r6/logs`
   and plugin folders are never touched. When only other mods fail (common right
   after a redscript 1.0 upgrade: older Codeware, Torrent, ...), the result says
   your files were clean and names those mods in `blocking_mods`.

## Optional patches (`@if(ModuleExists(...))`)

Code under `@if(ModuleExists("OtherMod.API"))` compiles only when that module
exists, so a compile with `script_dependencies` alone never compiles the guarded
code against the optional mod: errors hiding inside the guard pass unseen.
Compile twice: once as declared, and once with the optional mod's scripts added.

```
cpforge compile --deps <OptionalFolder>,<script_dependencies...>
```

`--deps` replaces the manifest set, so list the full set; `<OptionalFolder>` is
the folder under the game's `r6/scripts`. `cpforge compile` stages the plugin
`.reds` and the game cache in its scratch for you; driving `scc.exe` by hand
needs `../cache/final.redscripts` next to the scripts folder and the RED4ext
plugin script folders on its compile paths.

Guard on the optional mod's public API module, looked up in its installed files
(the `module X.API` declarations), not on its internal modules: everything
outside the API is unresolved from your file. `cpforge check` names guards the
compile did not cover as a gap (`redscript compile against optional modules`)
instead of letting the compile look complete.

## Hooks

| Annotation | Use | Conflict risk |
|---|---|---|
| `@wrapMethod(Class)` | run code around the original; call `wrappedMethod(...)` | low: wraps stack |
| `@replaceMethod(Class)` | replace the body | high: only one replacement survives |
| `@addMethod(Class)` / `@addField(Class)` | add members | duplicate adds fail to compile |
| `@replaceGlobal()` | replace a global function | high |

Vanilla `event` functions are `cb func ... -> Bool` in redscript, e.g.
`protected cb func OnGameAttached() -> Bool`.

## Things that bite

- `continue` needs redscript 1.0+; 0.5.x reports `UNRESOLVED_REF`.
- Field defaults must be simple literals; a negative float default failed with
  `INVALID_CONSTANT`. Set the value in `OnAttach` instead.
- Natives listed in `metadata.json` are not callable until declared. `LogChannel`
  is native-only in vanilla (`UNRESOLVED_FN`); `FTLog` compiles; Codeware adds `ModLog`.
  `cpforge check` flags such calls before compiling: `RS-NATIVE-ONLY` (nothing
  declares it) or `RS-NATIVE-VIA-MOD` (only an installed mod declares it, so it
  compiles for you and fails for players without that mod).
- The standalone compiler can overflow its stack on huge array literals, very
  long `+` string chains, or a whole 300-mod load order. Split literals (one
  `StrSplit` over a delimited string) and compile with only your dependencies.
- `module A.B` (no semicolon) namespaces a file. A ScriptableSystem in a module
  is registered under the qualified name; keep systems you look up by name
  outside modules or use the full name.
- A `ScriptableService` is created at boot, before Mod Settings loads saved
  values; settings belong on a `ScriptableSystem`.
- Persisted fields (`persistent let`) only store simple types reliably; strings
  were stored as `Int32` char-code arrays in a shipped mod to survive saves.

## Libraries worth knowing

Codeware (callbacks, `DynamicEntitySystem`, UI, reflection), Mod Settings,
RedData (JSON), RedHttpClient (HTTP), RedFileSystem (files). Look up their API
the same way: they are in the index under `mod:<Name>`.
