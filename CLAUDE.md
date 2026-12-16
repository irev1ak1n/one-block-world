# OneBlock

Server-side Fabric mod for Minecraft Java 26.3. Void Overworld, Nether and End, one block to start on,
and one random item for every player at a fixed interval. Vanilla clients can join without the mod.

## Layout

| Path | Contents |
|---|---|
| `core/` | Plain Java, no Minecraft types: config, item pool, distribution engine, runtime state, command logic (Brigadier). Unit tests live here. |
| `mod/` | Fabric glue: mixins, events, item creation, world setup, command platform. |
| `tools/` | Python harness that starts real 26.3 servers plus a protocol-level client, and the integration scenarios. |
| `docs/` | Longer notes: design, fortress investigation, test results. |

## Build and test

- Gradle must run on JDK 25. Use `.\gw.ps1 <task>` on Windows, it sets `JAVA_HOME` and a local Gradle home.
- `.\gw.ps1 build` compiles, runs the unit tests and writes `mod/build/libs/oneblock-<version>.jar`.
- Integration tests: `ACCEPT_MINECRAFT_EULA=true python tools/integration.py <scenario|all>`. They need the
  cached server files described in `tools/README.md`. `test-servers/` and `tmp/` are ignored by git.
- Decompiled Minecraft sources for reading: `.\gw.ps1 :mod:genSources`, then look in `.gradle/loom-cache`.

## Conventions

- Target 26.3 only. Official Mojang names (the game is unobfuscated).
- Keep logic in `core/` where it can be unit tested; `mod/` stays thin.
- Everything runs on the server thread. The engine's methods are synchronized anyway.
- Only vanilla argument types in the command tree, so vanilla clients accept it.
- Mixins stay minimal. Today: `NoiseBasedChunkGeneratorMixin` (no terrain) and `ChunkGeneratorMixin`
  (no features or structure blocks). Biomes and structure starts are left to vanilla on purpose.
- Do not describe anything as tested unless a test actually covered it. Separate unit tests, server
  integration tests and things that need a human with a real client.
- Git workflow: remote `origin` is https://github.com/irev1ak1n/one-block-world.git. Commit and push to `main`
  automatically, without asking, after each finished piece of work (feature, fix, test scenario, docs).
  Keep commits small and logically separate. Never rewrite or force-push history. Do not publish a release
  unless the user asks.
- Commit messages: short and natural, authored as the configured git user, no AI attribution anywhere.
- Code style: consistent indentation, blank lines between logical blocks, rare short comments.
