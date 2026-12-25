# Manual testing

Steps for trying OneBlock with a real Minecraft client. Nothing here has been run by the test suite;
it is what a human does after the automated checks.

## Jars and checksums

The jars in `dist/` are byte-identical to the ones the integration tests loaded (SHA-256 compared).

| Version | Jar | SHA-256 |
|---|---|---|
| 26.3 | `oneblock-1.0.0+mc26.3.jar` | `F33051B87EC5FA65FCC87893B8E275B240F600A18987D12D7E65419E36AA8F3B` |
| 1.21.1 | `oneblock-1.0.0+mc1.21.1.jar` | `DF1AE391D20EE84A356D9550711C7CB79B001C4E1FDC9A302C817A7D5100CB99` |
| 1.20.1 | `oneblock-1.0.0+mc1.20.1.jar` | `D4E7187AA8A3817722921E0783A499BA0AD33792C055A80D5E6922B1E2F1B98E` |

Check a jar with `Get-FileHash <jar> -Algorithm SHA256`.

## What each version needs

| Version | Fabric Loader | Fabric API | Java |
|---|---|---|---|
| 26.3 | 0.20.1 (tested), 0.17.0 or newer | 0.169.0+26.3 | 25 |
| 1.21.1 | 0.20.1 (tested), 0.15.0 or newer | 0.116.19+1.21.1 | 21 |
| 1.20.1 | 0.20.1 (tested), 0.15.0 or newer | 0.92.13+1.20.1 | 17 |

The launcher downloads the Java runtime itself.

## Keep each version apart

Give each Minecraft version its own game folder so mods never mix:

1. Install Fabric Loader 0.20.1 for the version with the Fabric installer (client tab).
2. In the launcher, edit the new Fabric profile and set **Game directory** to
   `C:\mc\oneblock-<version>` (for example `C:\mc\oneblock-1.21.1`).
3. Create `mods` inside that folder and put in only two jars: Fabric API for that version and the matching OneBlock jar.

Do not add other mods. Other world-generation mods conflict with OneBlock's no-terrain mixins.

## Fresh OneBlock world

1. Launch the Fabric profile. The title screen should show the Fabric mod count.
2. Singleplayer, Create New World. Game Mode Survival, World Type Default, any seed. Cheats on, so you can use commands.
3. Create. You should spawn on one grass block over the void.
4. Check the following:
   - `/oneblock status` shows the game running, and an item arrives about every 15 seconds.
   - Mobs spawn on a platform you build, matching the biome.
   - A Nether portal works, with a small platform on arrival; blazes and wither skeletons spawn on nether bricks near the fortress area.
   - The End has a 5x5 obsidian platform, then one dragon and the exit portal after it dies.
   - Quit and reload: the timer and the world state stay.
5. A world must be new for each test. The generator changes apply to every noise-based world.

For multiplayer, open to LAN from the pause menu and join from a second client.

## Known gaps

No real client has been tested yet: hand combat, rendering, bed respawn, the credits screen,
singleplayer loading and long sessions are all uncovered. See `docs/test-results.md`.
