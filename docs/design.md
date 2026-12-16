# Design

## Modules

- `core/` has no Minecraft types: config parsing, item pool, distribution engine, runtime state and the
  Brigadier command logic. It has the unit tests.
- `mod/` is the Fabric glue: two mixins, the server events, item creation, world setup and the command platform.
  `core` is bundled into the mod jar (jar-in-jar).

## Void worlds

Two mixins and nothing else:

- `NoiseBasedChunkGeneratorMixin` cancels `buildTerrain`, so no terrain is made in the Overworld, Nether or End.
- `ChunkGeneratorMixin` cancels `applyBiomeDecoration`, so no features and no structure blocks are placed.

Biome assignment and structure starts happen in earlier generation steps and stay vanilla. That keeps the
biome-based mob lists and structure bounding boxes intact (see [fortress.md](fortress.md)). The mixins apply to
every noise-based generator, so the mod must not be used on a world that should keep its terrain.

## Starting block

On the first server start the block is placed under the world spawn and its position is stored in
`state.json`. It is never placed again, so removing it is permanent. A new player is put into survival and
teleported onto it only on the very first join. Respawning is vanilla.

## Distribution engine

`DistributionEngine.tick` is called once per server tick, so there is one timer. A cycle gives each online
player one independent delivery: a pending override first, then a portal boost frame, otherwise a random item.
Offline players get nothing and nothing is saved up. The portal boost counter only drops when someone
actually received a boost frame. The state is saved when it changes (atomic write; a damaged file is moved
aside and defaults are used).

Items are created by `ItemFactory`: enchanted books get an enchantment, potion items a potion, and
enchantable gear is enchanted with a 25% chance. A full inventory drops the item at the player's feet.

## End

The End needs two small additions to vanilla behaviour, both done by placing vanilla things:

- The dragon fight looks for the exit portal by pattern. With no island, a missing portal would make it build
  one at the heightmap (near the void floor). So when the first player is in the End, the vanilla inactive
  podium feature is placed at (0, 64, 0) before the fight scans. The fight then finds it and works as usual.
- The vanilla 5x5 obsidian arrival platform is made by vanilla itself.

The dragon then flies without crystals, lands to perch and can be killed normally.

## Nether portals

Vanilla portal code already builds a small obsidian platform when no ground exists. In the void that is the
arrival platform, so nothing was added.
