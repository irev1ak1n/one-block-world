# Compatibility

OneBlock supports the 20 stable Minecraft versions from 1.20 to 1.21.11 and 26.3, with the same features, commands,
config and world rules. The exact jar for each version, its SHA-256 and which versions have been tested on a real
server are in [compatibility-matrix.md](compatibility-matrix.md), which is generated from the test results. Read
that file, not this one, to know what is verified.

## Jars

Versions whose compiled classes are identical share one jar. The shared jar lists every version it covers in its
`fabric.mod.json`, so Fabric Loader refuses to load it on any other version.

| Jar | Minecraft | Java |
|---|---|---|
| `oneblock-1.0.0+mc1.20-1.20.4.jar` | 1.20, 1.20.1, 1.20.2, 1.20.3, 1.20.4 | 17+ |
| `oneblock-1.0.0+mc1.20.5-1.20.6.jar` | 1.20.5, 1.20.6 | 21+ |
| `oneblock-1.0.0+mc1.21-1.21.1.jar` | 1.21, 1.21.1 | 21+ |
| `oneblock-1.0.0+mc1.21.2-1.21.4.jar` | 1.21.2, 1.21.3, 1.21.4 | 21+ |
| `oneblock-1.0.0+mc1.21.5-1.21.8.jar` | 1.21.5, 1.21.6, 1.21.7, 1.21.8 | 21+ |
| `oneblock-1.0.0+mc1.21.9-1.21.10.jar` | 1.21.9, 1.21.10 | 21+ |
| `oneblock-1.0.0+mc1.21.11.jar` | 1.21.11 | 21+ |
| `oneblock-1.0.0+mc26.3.jar` | 26.3 | 25+ |

Sharing does not rest on a guess. Every version is compiled on its own, against that version's own Minecraft, and
`tools/package.py` merges two versions only if the compiled classes are byte-identical after remapping to
intermediary names. If the code needed a member that exists on one version and not on the other, the classes would
differ and the versions would get separate jars.

## How the versions share code

- `core/` has no Minecraft types. It is compiled for Java 17 and bundled in every jar, so the config, item pool,
  distribution engine, state file and command logic are the same everywhere.
- `mod-common/` holds the Fabric glue: events, runtime, handing out items, the starting block, the End fountain and
  the command platform. It is compiled once per Minecraft version.
- `compat/<name>/` holds what differs between versions: a `Compat` class and the two mixins. `versions.json` picks
  the directory, Java and Fabric API for each version, and `settings.gradle` generates one Gradle project per row
  (`-Pmc=1.21.5` configures only that one). Shared code never checks the version.

## What differs between the versions

| Area | Where it changes |
|---|---|
| Terrain mixin | 1.20 to 1.21.11 cancel `fillFromNoise`, `buildSurface` and `applyCarvers`; 1.20 to 1.20.6 have an extra `Executor` argument on `fillFromNoise`; from 1.21.2 `applyCarvers` has no carving argument; 26.3 cancels `buildTerrain` (one step) |
| Operator check | permission level 2 up to 1.21.10, a permission set from 1.21.11 |
| Identifiers | `ResourceLocation` up to 1.21.10, `Identifier` from 1.21.11 |
| Player and level | `serverLevel()` up to 1.21.5, `level()` from 1.21.6; `getGameProfile().getName()` up to 1.21.8, `name()` from 1.21.9 |
| World spawn | `getSharedSpawnPos()` up to 1.21.8, `getRespawnData()` from 1.21.9 |
| Build height | `getMinBuildHeight()` up to 1.21.1, `getMinY()` from 1.21.2 |
| Enchanting | level based up to 1.20.4, feature-flag based on 1.20.5 and 1.20.6, registry based from 1.21 |
| Random potions | `Potion` NBT up to 1.20.4, the `POTION_CONTENTS` component from 1.20.5 |
| Teleport | `teleportTo(level, x, y, z, yaw, pitch)` up to 1.21.1, with relative flags from 1.21.2 |
| End fountain | `EndPodiumFeature(false)` up to 1.21.11, the `END_PODIUM_INACTIVE` feature on 26.3 |

The table summarises the `compat/` sources; those are the truth. The item pool is built from the item registry of
the running version, so each version has its own pool size. Config entries that name an item that does not exist in
that version (for example a 26.3 item on 1.20.1) are reported in the log like any other unmatched entry and then
ignored.

## Known differences in behaviour

- The mixins affect every noise-based dimension, so use a new world on every version.
- Vanilla moves a buried treasure down to the sea floor when it places it. Placing is skipped here, so on 1.20.x the
  stored bounding box of a buried treasure keeps its starting height. No gameplay effect is known.
- Older versions have their own mobs and items, so the item pool and the mobs that spawn follow that version's
  vanilla content. OneBlock does not add or remove any of them.

## What the tests cover

See [test-results.md](test-results.md) and the matrix. The automated scenarios are the same on every version. The
only changes in the test code are version switches for commands or data formats that do not exist on older versions
(`tick` before 1.20.3, item NBT before 1.20.5, hand items before 1.21.5), not different expectations. The headless
client for 1.20 to 1.21.11 is mineflayer, which lists only some of these versions; for the others the harness
connects as the nearest version with the same protocol number (for example 1.21.2 as 1.21.3).
