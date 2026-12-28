# Test tools

Python scripts that start real Minecraft Fabric servers (any version in `versions.json`) with the packaged mod and talk to
them with a protocol-level client. They are not part of the mod jar. `OB_MC` picks the version, default 26.3.

Running a server means you accept the [Minecraft EULA](https://aka.ms/MinecraftEULA):

```powershell
$env:ACCEPT_MINECRAFT_EULA = "true"
.\gw.ps1 build dist
python tools/integration.py generation
python tools/integration.py all

$env:OB_MC = "1.21.1"   # any version in versions.json
python tools/integration.py all

python tools/package.py                                  # merge identical per-version jars into dist/
python tools/matrix.py distribution                      # one scenario on every version, two servers at a time
python tools/matrix.py all --jobs 2 1.20.4 1.21.8 26.3   # some versions, every scenario
python tools/compat_matrix.py                            # docs/compatibility-matrix.md from the stored results
```

Scenarios: `generation`, `overworld`, `distribution`, `nether`, `fortress`, `nether_biomes`, `end`.
Results go to `test-results/integration-<version>.json`. Server folders are created in `test-servers/<name>-<version>`
(ignored by git) and each version uses its own port range, so versions can run side by side.
The scenarios load the jar that `dist/jars.json` names for the version (written by `tools/package.py`).

## What the scripts need

- Python 3.11+, Node.js 20+ (for the 1.21.1 and 1.20.1 client), and the Java the version needs: 25, 21 or 17 (found
  through `OB_JDK<n>`, `JAVA_HOME` or the paths in `gradle.properties`).
- `test-servers/cache/` with: `fabric-server-26.3-0.20.1.jar` (Fabric server launcher),
  `fabric-api-0.169.0+26.3.jar`, `runtime-26.3/` (the `.fabric`, `libraries` and `versions` folders of a
  server that was started once), `protocol-names-26.3.tsv` (packet name table) and `mcpl-classpath.txt`.
- For 1.21.1 and 1.20.1 the same folder holds `fabric-server-<version>-0.20.1.jar`, `fabric-api-<api version>.jar` and
  `runtime-<version>/`. Run `npm install` once in `tools/bot` for the client.
- `mcpl-classpath.txt` is the Java classpath of a MCProtocolLib build that supports 26.3. It is not in this
  repository. The protocol client `protocol-client/ObClient.java` is compiled with it on first use.

## Files

| File | Purpose |
|---|---|
| `harness.py` | Starts and stops servers, runs console commands, wraps the protocol client as `Bot`. |
| `protocol-client/ObClient.java` | Headless 26.3 client: joins, receives chunks and inventory, places blocks, uses items. |
| `bot/client.js` | The same client for 1.21.1 and 1.20.1 (mineflayer), speaking the same JSON lines. |
| `anvil.py` | Reads region files (blocks, biomes, structure starts) independently of the mod. |
| `integration.py` | The scenarios. |
| `smoke.py` | Quick sanity check of a server with the mod. |

## Limits

The client is headless. It does not simulate movement or combat, so players are placed with `/tp`, damage
and kills are applied with commands, and item use is limited to placing blocks and using items on blocks.
Things that need a real client are listed in [docs/test-results.md](../docs/test-results.md).
