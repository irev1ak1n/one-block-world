package dev.oneblock.core.config;

/** The documented file written on first start. */
public final class DefaultConfig {
    public static final String TEXT = """
            // OneBlock configuration. Comments starting with // are allowed.
            // Run /oneblock reload after editing. A bad value is replaced by its default
            // and reported in the log. Changing values never touches an existing world.
            {
              // Seconds between item distributions. Allowed: 0.5 to 86400. Default: 15.
              "intervalSeconds": 15,

              // Block placed once at the world spawn when a new world is first started.
              // Changing it later does not change a world that already has its starting block.
              "startingBlock": "minecraft:grass_block",

              // Items that are never given out. Entries may use * as a wildcard,
              // for example "minecraft:*_spawn_egg".
              "blacklist": [],

              // When this list is not empty, only these items can be given out.
              // Items that are always excluded (command blocks, bedrock, barriers and so on)
              // stay excluded. Wildcards work here too.
              "whitelist": [],

              // Start distributing items automatically when the server starts.
              // The running state is also restored after a restart, so this is only
              // needed for a fresh world or after /oneblock stop.
              "autoStart": false,

              // Cycles of End portal frames used by /oneblock portalboost without a number.
              // Allowed: 1 to 1000. Default: 5.
              "portalBoostCycles": 5
            }
            """;

    private DefaultConfig() {
    }
}
