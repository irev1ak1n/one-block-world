# OneBlock compatibility expansion: the task

Support all 20 stable Minecraft versions from 1.20 through 1.21.11, including 26.3 (list and schedule in
`docs/coordination.md`), with the same features, commands, world rules, configuration and survival progression as
today.

- Reuse the compatibility architecture proven in `D:\random-block-world` (read it, do not modify that project).
  Reuse shared code wherever possible: today `core/` and `mod-common/` are shared and each version has a small
  `Compat` class and its mixins. Put anything version-specific in a `Compat` class, never as a version `if` in shared
  code.
- Consolidate versions whose APIs allow it into shared jars, so the release has fewer jars than versions. Every
  version a jar claims must be listed in that jar's `fabric.mod.json` range and verified.
- Use the right Java, Fabric Loader, Fabric API and mappings per version.
- Keep the three existing jars working (26.3, 1.21.1, 1.20.1) and their existing test results valid where the code
  they ran has not changed.
- Do not change distribution probabilities or gameplay mechanics. No unrelated features.
- Verification, cheapest first: compile, unit tests, one server start per jar per version it claims, then the
  targeted integration scenarios (distribution, overworld, nether, fortress, end) for one representative per shared
  jar and for any version whose code differs. Reuse earlier results where valid. Heavy tests take the shared lock
  and run one server at a time.
- A version is "verified" only if a test on that exact Minecraft version passed. Say "built but not verified" for the
  rest. Never mark a version ready on the strength of a neighbouring version.
- Phase 5 (last 30 minutes before 16:00): release jars in `dist/`, SHA-256 checksums, README and
  `docs/compatibility.md` updated with what is verified and what is not, `docs/test-results.md`, commits pushed, and
  a final report. Do not publish a release.
