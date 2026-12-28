# Manual testing

Steps for trying OneBlock with a real Minecraft client. Nothing here has been run by the test suite;
it is what a human does after the automated checks.

## Jars and checksums

The jars in `dist/` are the ones the integration tests loaded; `docs/compatibility-matrix.md` lists the same checksums and
which versions were tested on which jar. These jars include the `/oneblock interval` command.

| Versions | Jar | SHA-256 |
|---|---|---|
| 1.20, 1.20.1, 1.20.2, 1.20.3, 1.20.4 | `oneblock-1.0.0+mc1.20-1.20.4.jar` | `5D3A05E2B46EC513DB53957D4A638CC60F8D063D14B04302B9FC3B9C0D41D503` |
| 1.20.5, 1.20.6 | `oneblock-1.0.0+mc1.20.5-1.20.6.jar` | `8C401E66AB34560F22D6B2B4FBB6069A4262C83383403F40C8FC08A8C8BAFF9C` |
| 1.21, 1.21.1 | `oneblock-1.0.0+mc1.21-1.21.1.jar` | `DE69C091A7D8FB7F05C0F217AF0DA03135488346A4CF03512B03640866EF39AD` |
| 1.21.11 | `oneblock-1.0.0+mc1.21.11.jar` | `E182E768BCF661757A9218108490C5211C59DEF1D9BB8694B6D889CA65A54A6E` |
| 1.21.2, 1.21.3, 1.21.4 | `oneblock-1.0.0+mc1.21.2-1.21.4.jar` | `7E01A73018C5B208054EC1365B2CE3306ECEAD506B9529EAEF98259A85B1969E` |
| 1.21.5, 1.21.6, 1.21.7, 1.21.8 | `oneblock-1.0.0+mc1.21.5-1.21.8.jar` | `348F2F7A7924C55977EEE0E349F12443A18AAE18574907B0C5F4D86DFDF0A5A4` |
| 1.21.9, 1.21.10 | `oneblock-1.0.0+mc1.21.9-1.21.10.jar` | `BDF1E2D0FAC67C9768627274D73447C4FFB1A52078A4C3D2AECA21BFF902A58C` |
| 26.3 | `oneblock-1.0.0+mc26.3.jar` | `855D4877A019BE3182D61234914F1EF39B773F6CF71BBC0CE3AC3CA09A947759` |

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
