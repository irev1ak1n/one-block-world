# Test tools

Python scripts that start real Minecraft 26.3 Fabric servers with the built mod and talk to them with a
protocol-level client. They are not part of the mod jar.

Running a server means you accept the [Minecraft EULA](https://aka.ms/MinecraftEULA):

```powershell
$env:ACCEPT_MINECRAFT_EULA = "true"
.\gw.ps1 build
python tools/integration.py generation
python tools/integration.py all
```

Scenarios: `generation`, `overworld`, `distribution`, `nether`, `fortress`, `nether_biomes`, `end`.
Results go to `test-results/integration-26.3.json`. Server folders are created in `test-servers/` (ignored by git).

## What the scripts need

- Python 3.11+, Java 25 (found through `OB_JDK25`, `JAVA_HOME` or `gradle.properties`).
- `test-servers/cache/` with: `fabric-server-26.3-0.20.1.jar` (Fabric server launcher),
  `fabric-api-0.169.0+26.3.jar`, `runtime-26.3/` (the `.fabric`, `libraries` and `versions` folders of a
  server that was started once), `protocol-names-26.3.tsv` (packet name table) and `mcpl-classpath.txt`.
- `mcpl-classpath.txt` is the Java classpath of a MCProtocolLib build that supports 26.3. It is not in this
  repository. The protocol client `protocol-client/ObClient.java` is compiled with it on first use.

## Files

| File | Purpose |
|---|---|
| `harness.py` | Starts and stops servers, runs console commands, wraps the protocol client as `Bot`. |
| `protocol-client/ObClient.java` | Headless client: joins, receives chunks and inventory, places blocks, uses items. |
| `anvil.py` | Reads region files (blocks, biomes, structure starts) independently of the mod. |
| `integration.py` | The scenarios. |
| `smoke.py` | Quick sanity check of a server with the mod. |

## Limits

The client is headless. It does not simulate movement or combat, so players are placed with `/tp`, damage
and kills are applied with commands, and item use is limited to placing blocks and using items on blocks.
Things that need a real client are listed in [docs/test-results.md](../docs/test-results.md).
