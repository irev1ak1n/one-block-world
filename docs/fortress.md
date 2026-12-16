# Nether fortresses without blocks

Goal: let players build a platform in a fortress area and still get blazes and wither skeletons, while no
fortress is generated.

## How vanilla decides

Natural spawning (`NaturalSpawner`) asks two things for a monster spawn position:

1. Is the position inside a fortress piece bounding box (`structureManager` structure-at lookup)? Then the
   structure spawn override (blaze, wither skeleton, zombified piglin, magma cube, skeleton) is used instead of
   the biome list.
2. For the fortress list reached through the nether-brick rule, the block under the position must be
   `nether_bricks`.

Both read **structure starts and their piece bounding boxes**, which are stored in the chunk data when the
structure start is made. They do not need the blocks.

## What the mod does

Nothing special. The mixins only cancel terrain and feature placement. Structure starts are made in the earlier
`structure_starts` step, so they are kept with their piece boxes. No spawn rule was changed.

## What was tested (real 26.3 server, `fortress` scenario)

- `/locate structure minecraft:fortress` finds a fortress in the void Nether.
- The saved chunks contain the fortress start with 95 piece boxes, and no fortress blocks exist.
- A nether-brick platform inside the largest piece spawned blazes, wither skeletons, zombified piglins, skeletons
  and magma cubes.
- A netherrack platform in the same piece spawned the same fortress mobs, so the piece box is what matters.
- A nether-brick platform in a Crimson forest outside every piece spawned only the biome's own mobs, no blazes
  and no wither skeletons.
- The `generation` scenario compares structure starts and boxes with an unmodded server: identical.

## Limitations

- You must find the fortress yourself (`/locate`), and platforms must be inside a piece box. Gaps between pieces
  do not count.
- Whether a piece box is big enough or at a useful height is up to the seed.
- Fortress loot chests and spawners that exist in real fortresses are not generated.
