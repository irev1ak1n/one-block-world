# Compatibility

OneBlock supports three Minecraft versions with the same features, commands, config and world rules.

| Minecraft | Jar | Java | Fabric Loader | Fabric API tested with | Names |
|---|---|---|---|---|---|
| 26.3 | `oneblock-1.0.0+mc26.3.jar` | 25 | 0.17+ | 0.169.0+26.3 | unobfuscated |
| 1.21.1 | `oneblock-1.0.0+mc1.21.1.jar` | 21 | 0.15+ | 0.116.19+1.21.1 | Mojang names, remapped by Loom |
| 1.20.1 | `oneblock-1.0.0+mc1.20.1.jar` | 17 | 0.15+ | 0.92.13+1.20.1 | Mojang names, remapped by Loom |

Each jar only loads on its own Minecraft version (`fabric.mod.json` pins it). The loader versions in the table are
what the jars declare; the tests ran with Fabric Loader 0.20.1.

## How the versions share code

- `core/` has no Minecraft types. It is compiled for Java 17 and bundled in every jar, so the config, item pool,
  distribution engine, state file and command logic are the same everywhere.
- `mod-common/` holds the Fabric glue: events, runtime, handing out items, the starting block, the End fountain and
  the command platform. It is compiled once per version.
- Everything that differs between Minecraft versions sits in that version's `Compat` class
  (`mod/`, `mod-1.21.1/`, `mod-1.20.1/`), next to its mixins. Shared code never checks the version.

## What differs between the versions

| Area | 26.3 | 1.21.1 | 1.20.1 |
|---|---|---|---|
| Terrain mixin | cancels `buildTerrain` (terrain, surface and carvers are one step) | cancels `fillFromNoise`, `buildSurface` and `applyCarvers` | the same three, with the older `fillFromNoise` signature |
| Heightmaps | vanilla primes them after the cancelled step | the two `*_WG` heightmaps are primed by the mixin, as vanilla does at the end of `fillFromNoise` | the same |
| Feature mixin | cancels `applyBiomeDecoration` | the same | the same |
| Operator check | permission set `gamemaster` | permission level 2 | permission level 2 |
| Enchanting | registry-based `enchantItem` | the same | level based `enchantItem`, no treasure enchantments |
| Random potions | `POTION_CONTENTS` component | the same | `Potion` NBT |
| End fountain | `END_PODIUM_INACTIVE` feature | `EndPodiumFeature(false)` | the same |

The item pool is built from the item registry of the running version, so each version has its own pool size.
Config entries that name an item that does not exist in that version (for example a 26.3 item on 1.20.1) are reported
in the log like any other unmatched entry and then ignored.

## Known differences in behaviour

- The mixins affect every noise-based dimension, so use a new world on every version. This is the same on all three.
- Vanilla moves a buried treasure down to the sea floor when it places it. Placing is skipped here, so on 1.20.1 the
  stored bounding box of a buried treasure keeps its starting height. No gameplay effect is known.
- The older versions have their own mobs and items, so the item pool and the mobs that spawn follow that version's
  vanilla content. OneBlock does not add or remove any of them.

## What the tests cover on each version

See [test-results.md](test-results.md). The automated scenarios are the same on every version. The only changes in the
test code are workarounds for commands the old version does not have (`tick` and `execute if loaded` on 1.20.1) and
older NBT names, not different expectations.
