package dev.oneblock.core.config;

import java.util.List;

/** Validated settings. Instances are immutable. */
public record OneBlockConfig(
        double intervalSeconds,
        String startingBlock,
        List<String> blacklist,
        List<String> whitelist,
        boolean autoStart,
        int portalBoostCycles) {

    public static final double DEFAULT_INTERVAL_SECONDS = 15;
    public static final double MIN_INTERVAL_SECONDS = 0.5;
    public static final double MAX_INTERVAL_SECONDS = 86_400;
    public static final String DEFAULT_STARTING_BLOCK = "minecraft:grass_block";
    public static final int DEFAULT_PORTAL_BOOST_CYCLES = 5;
    public static final int MAX_PORTAL_BOOST_CYCLES = 1000;

    public OneBlockConfig {
        blacklist = List.copyOf(blacklist);
        whitelist = List.copyOf(whitelist);
    }

    public static OneBlockConfig defaults() {
        return new OneBlockConfig(DEFAULT_INTERVAL_SECONDS, DEFAULT_STARTING_BLOCK, List.of(), List.of(), false,
                DEFAULT_PORTAL_BOOST_CYCLES);
    }

    public int intervalTicks() {
        return Math.max(1, (int) Math.round(intervalSeconds * 20));
    }
}
