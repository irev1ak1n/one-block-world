# OneBlock

Minecraft, but you start on one block and receive random items every 15 seconds.

OneBlock is a server-side Fabric mod for Minecraft Java **26.3**. All three dimensions are void. You spawn on a single
grass block and every player gets one random item at a fixed interval. Vanilla clients can join without installing
anything.

## Gameplay

- **Overworld**: a void world with one grass block at the world spawn. Biomes are the vanilla ones, so platforms you
  build still get biome-correct mobs. Day and night, weather and respawning work as in vanilla.
- **Items**: every 15 seconds (configurable) each online player gets one independent random item from a pool of
  about 1,600 survival items. A full inventory drops the item at your feet. Nothing is saved up while you are offline.
- **Nether**: void, with the vanilla biomes. Build a portal as usual; the exit portal comes with a small obsidian
  platform. Natural spawning works on platforms you build, including blazes and wither skeletons on nether bricks
  inside a fortress area (the fortress itself is not generated, find it with `/locate structure minecraft:fortress`).
- **End**: collect 12 End portal frames and 12 Eyes of Ender from the item stream and build a portal anywhere. The End
  has a 5x5 obsidian arrival platform, the central exit portal fountain and one Ender Dragon. No island, towers or
  crystals. Killing the dragon activates the exit portal, drops XP and the dragon egg, and ends with the credits.

## Install

1. Install Java 25 and a Fabric server for Minecraft 26.3 (Fabric Loader 0.17 or newer).
2. Put the [Fabric API](https://modrinth.com/mod/fabric-api) and `oneblock-1.0.0.jar` in the server `mods/` folder.
3. Start the server with a **new world**. The generator changes apply to every noise-based dimension, so do not use
   the mod on a world you want to keep.

Players need no mod. The mod also loads in a singleplayer world.

## Commands

All commands need operator permission (level 2).

| Command | What it does |
|---|---|
| `/oneblock start` | Teleports all online players to the starting block and starts the item distribution. |
| `/oneblock stop` | Pauses the distribution. The world and players are untouched. |
| `/oneblock status` | Shows if it is running, the item pool size, the interval and the time to the next item. |
| `/oneblock overwrite <item> [player]` | The player's next item is this one instead of a random item. Random online player if omitted. |
| `/oneblock portalboost [cycles]` | The next cycles give End portal frames instead of random items (default from the config, 5). |
| `/oneblock reload` | Reloads the config file. A broken file keeps the current settings. |

## Configuration

`config/oneblock.json` is created on the first start and documented inside the file (`//` comments are allowed).

| Key | Default | Meaning |
|---|---|---|
| `intervalSeconds` | `15` | Seconds between items (0.5 to 86400). |
| `startingBlock` | `minecraft:grass_block` | The block you start on. Only placed once per world. |
| `blacklist` | `[]` | Items that never appear. Supports `*` patterns. |
| `whitelist` | `[]` | If not empty, only these items appear. |
| `autoStart` | `false` | Start the distribution when the server starts. |
| `portalBoostCycles` | `5` | Default for `/oneblock portalboost`. |

Invalid values fall back to their defaults with a warning in the log. Changing the config never resets a world.
Runtime state (running or not, pending overrides, portal boost) is saved in `<world>/oneblock/state.json`.

Technical items (command blocks, structure blocks, barriers, bedrock, jigsaws, light blocks and similar) are never
given out.

## Compatibility

- Minecraft Java 26.3, Fabric Loader 0.17+, Fabric API, Java 25.
- Server side only. Vanilla clients can join.
- Two small mixins: no terrain in noise-based chunk generators, and no features or structure blocks. Biomes and
  structure starts are left to vanilla.

## Building

```powershell
.\gw.ps1 build
```

The jar is written to `mod/build/libs/oneblock-1.0.0.jar`. Tests and the test harness are described in
[tools/README.md](tools/README.md); results are in [docs/test-results.md](docs/test-results.md).

## License

MIT
