# OneBlock

Server-side Fabric mod for Minecraft Java 1.20 to 1.21.11 and 26.3 (20 versions, 8 jars). Void Overworld, Nether and End, one block to start on,
and one random item for every player at a fixed interval. Vanilla clients can join without the mod.

## Layout

| Path | Contents |
|---|---|
| `core/` | Plain Java, no Minecraft types: config, item pool, distribution engine, runtime state, command logic (Brigadier). Unit tests live here. |
| `mod-common/` | Fabric glue shared by every version: events, runtime, item creation, world setup, command platform. It only touches version-specific APIs through `Compat`. |
| `compat/<name>/` | Source for the parts that differ between Minecraft versions: a `Compat` class and the mixins. `versions.json` says which `compat` directory, Java and Fabric API each version uses. |
| `versions.json`, `settings.gradle`, `minecraft.gradle` | One generated Gradle project per Minecraft version (`mc<version>`), all built from `mod-common/` plus its `compat/` directory. |
| `tools/` | Python harness that starts real 26.3, 1.21.1 and 1.20.1 servers plus protocol-level clients, and the integration scenarios. |
| `docs/` | Longer notes: design, fortress investigation, test results. |

## Build and test

- Gradle must run on JDK 25 and finds JDK 17 and 21 as toolchains (`gradle.properties`). Use `.\gw.ps1 <task>` on Windows, it sets `JAVA_HOME` and a local Gradle home.
- `.\gw.ps1 build dist` compiles all versions and runs the unit tests; `python tools/package.py` then merges the per-version jars whose compiled classes are identical into shared jars in `dist/` (`dist/jars.json` maps each version to its jar).
- Integration tests: `ACCEPT_MINECRAFT_EULA=true OB_MC=<26.3|1.21.1|1.20.1> python tools/integration.py <scenario|all>`
  (they load the jars from `dist/`). They need the cached server files described in `tools/README.md`. `test-servers/` and `tmp/` are ignored by git.
- Decompiled Minecraft sources for reading: `.\gw.ps1 :mod:genSources`, then look in `.gradle/loom-cache`.

## Conventions

- Supported: every version in `versions.json` (26.3 unobfuscated, the rest Mojang names remapped by Loom). Features must behave the same on all of them.
- Keep logic in `core/` where it can be unit tested; the mod modules stay thin. Put anything that differs between Minecraft
  versions in that version's `Compat` class, never as an `if` on the version in shared code.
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
