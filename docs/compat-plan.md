# Compatibility expansion plan (notes for whoever runs phase 3)

Read first: `docs/coordination.md`, `docs/compat-expansion-task.md`.

## What Random Block World does (D:\random-block-world, read only)

- `versions.json` lists every Minecraft version with its Java level, tested Fabric API and a list of API "layers".
- `settings.gradle` generates one Gradle project per version (`mc<version>`, build file `minecraft.gradle`), and
  `-Pmc=1.20.1,26.4` configures only the versions asked for, which keeps builds fast.
- Version differences live in small source layers under `compat/<layer>/...` and per-version `Compat` classes.
- `tools/package.py` and `tools/compat_matrix.py` build jars and write the matrix. Versions whose compiled jar would be
  identical share one jar with a version range (for example 1.21.2 to 1.21.10 is one jar). A result only counts when
  recorded on the exact jar.
- Its 20 versions: 1.20, 1.20.1 to 1.20.6, 1.21 to 1.21.11, and 26.3. Tested Fabric API per version is in its
  `versions.json`; reuse those numbers.

## What OneBlock has now

`core/` (plain Java), `mod-common/` (shared glue against `Compat`), and three modules (`mod` 26.3, `mod-1.21.1`,
`mod-1.20.1`) each with a `Compat` class and mixins; `gradle/legacy-mod.gradle` is the shared build for the obfuscated
versions. Three jars today.

## Approach

1. Add a `versions.json` and generate one project per version like Random Block World, but keep OneBlock's
   `mod-common` as the shared source. Start from the nearest existing `Compat` and fix only what the compiler or the
   server reports.
2. Group: 1.20 to 1.20.4 (Java 17), 1.20.5 and 1.20.6 (Java 21, item components), 1.21 and 1.21.1, 1.21.2 to
   1.21.10 (check which APIs change), 1.21.11 (identifier rename), 26.3. Build each group's lowest and highest
   version first; if both compile to the same classes, ship one jar for the range and say so.
3. Verify per version with a real server: start, join, `/oneblock status`, a few handouts, the platform, nether
   portal, End platform and dragon. Run the full `integration.py all` only for one representative per jar and for
   versions whose code differs. Reuse the 126/126 results for 26.3, 1.21.1 and 1.20.1 if their code is unchanged;
   otherwise rerun.
4. Anything not verified on that exact version is "built, not verified".
