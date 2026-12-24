# Test results

Minecraft 26.3, 1.21.1 and 1.20.1, each on Fabric Loader 0.20.1 and the Fabric API version listed in
[compatibility.md](compatibility.md). Three kinds of testing are kept apart here.

## 1. Unit tests (automated, `.\gw.ps1 build`)

78 tests in `core/`, 0 failures, 0 skipped: config parsing and fallback (13), item pool, exclusions, black/whitelist,
frames and eyes in the pool (14), state storage and damaged-file recovery (5), distribution engine (27: timing,
independent players, overrides, portal boost, start/stop, persistence, no duplicate timers, join/leave, empty pool),
command tree (19: argument validation, operator-only requirement, feedback texts). `core/` is shared, so these cover
all three versions. The mod modules have no unit tests; they are covered by the integration tests below.

## 2. Integration tests on real servers (automated, `OB_MC=<version> python tools/integration.py all`)

Real Fabric dedicated servers with the packaged release jar of each version, and a headless protocol client joining
like a vanilla client (a MCProtocolLib client for 26.3, a mineflayer client for 1.21.1 and 1.20.1).

| Version | Passed | Failed | Skipped |
|---|---|---|---|
| 26.3 | 126 | 0 | 0 |
| 1.21.1 | 126 | 0 | 0 |
| 1.20.1 | 126 | 0 | 0 |

The same seven scenarios and the same checks run on every version:

| Scenario | Checks | What it covers |
|---|---|---|
| `generation` | 16 | Overworld has exactly one grass block at the recorded start; Nether and End have no blocks before anyone arrives; biomes identical to an unmodded server (361 chunks per dimension, 586 for the Overworld on 1.20.1, 0 differences); structure starts and bounding boxes identical; clean log. |
| `overworld` | 12 | First join: survival, on the block. Reconnect: not moved. Death: respawn on the block. Natural hostile mobs spawn on a built platform. Removed start block stays removed after a restart. |
| `distribution` | 41 | All commands, valid and invalid arguments, non-operator denied from a real client, items on the interval, two players receiving independently, overwrite, portal boost, join/leave without catch-up, full inventory drops, items in the Nether, reload (valid, broken file, black/whitelist), restart persistence of running state, boost and overrides. |
| `nether` | 14 | Portal lit with flint and steel by the client, travel, arrival platform and portal, nothing else generated, return trip to the same portal, piglin barter, mob drops. |
| `fortress` | 9 | Blazes and wither skeletons spawn on nether bricks inside a fortress area and not outside it, no fortress blocks. See [fortress.md](fortress.md). |
| `nether_biomes` | 9 | Each of the five Nether biomes spawns only mobs from its vanilla list on a platform. |
| `end` | 25 | Frames and eyes from the distribution, portal built and filled by the client, travel, 5x5 obsidian platform, no island or towers or crystals, fountain, exactly one dragon, phases, damage, death with XP, exit portal, dragon egg, credits and return. |

Raw results: `test-results/integration-26.3.json`, `integration-1.21.1.json`, `integration-1.20.1.json`.

How the runs went:

- The scenarios did not all pass the first time on the new versions. Every failure was in the test code, not the mod:
  the piglin check read `equipment`, which only 26.x has (1.21.1 and 1.20.1 use `HandItems`); the structure check
  compared the height of a buried treasure, which vanilla changes when it places the piece (see
  [compatibility.md](compatibility.md)); and on 1.20.1 the dragon test had to follow the dying dragon because that
  version has no `tick freeze`. After each fix the affected scenario was run again and passed.
- A harness bug (a Java lookup that broke after the JDK list in `gradle.properties` grew) stopped the first 26.3
  regression run after `generation`. It was fixed and the other six scenarios were run again. So the 26.3 results come
  from two runs, and the 1.21.1 `nether` result from a re-run of that scenario.
- 1.20.1 has no `tick sprint`, so the scenarios that fast-forward the server run in real time there. The full 1.20.1 run took
  about 85 minutes against about 27 for 26.3 (other test runs were using the machine at the same time).
- One check is weaker than its name says: "the dragon dies" counts dragons with an entity selector, which did not match
  the dying dragon on 1.20.1 (and probably not on the other versions), so the XP check is what proves the death
  animation finished. "Natural hostile mobs spawn" and the fortress checks only show that spawning happens, not how often.

## 3. Not covered automatically (needs a human with a real client)

This applies to all three versions. No real Minecraft client has joined a 1.21.1 or 1.20.1 server in these tests.

- Real movement, flying and combat. The client is headless; players were moved with `/tp`, and damage and the dragon
  death were applied with commands (`/damage`, setting the health to 0). Dragon phases and an attack on the
  player were observed on the server, but fighting the dragon by hand was not tried.
- A personal respawn point (bed or `/spawnpoint`) was not tested.
- Rendering, sounds and the credits screen itself. The server sent the win-game packet and the client was
  returned to the Overworld.
- Piglin barter was tested with one piglin and one gold ingot; the exact bartered item varies.
- Strider, ghast and wither-skeleton-specific combat, and long play sessions. Performance with many players.
- Singleplayer (integrated server) loading was not tested.

## Manual gameplay checklist

1. Join a fresh world with a vanilla client: you stand on one grass block, in survival.
2. `/oneblock start`: an item arrives every interval; fill the inventory and check the drop.
3. Build a platform at night: hostile mobs spawn. Sleep in a bed: the respawn point works after dying.
4. Build a portal, go through, and check the arrival platform; come back; try piglin bartering.
5. `/locate structure minecraft:fortress`, build a nether-brick platform inside it, wait for blazes.
6. `/oneblock portalboost 12` and overwrite eyes, build the End portal, jump in.
7. Fight the dragon: it flies, perches and takes damage; kill it, collect XP and the egg, use the exit portal.
8. Restart the server mid-game: distribution state is kept and nothing is regenerated.
