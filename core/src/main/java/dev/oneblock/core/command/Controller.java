package dev.oneblock.core.command;

import dev.oneblock.core.config.OneBlockConfig;
import dev.oneblock.core.distribution.DistributionEngine;
import dev.oneblock.core.items.ItemIds;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.function.Supplier;
import java.util.random.RandomGenerator;

/** The behaviour behind each /oneblock subcommand. */
public final class Controller {
    private final DistributionEngine engine;
    private final Host host;
    private final Supplier<OneBlockConfig> config;
    private final RandomGenerator random;

    public Controller(DistributionEngine engine, Host host, Supplier<OneBlockConfig> config, RandomGenerator random) {
        this.engine = engine;
        this.host = host;
        this.config = config;
        this.random = random;
    }

    public Result start() {
        if (engine.isActive()) {
            return Result.fail("Item distribution is already running.");
        }
        int moved = host.teleportAllToStart();
        engine.start();
        String moves = moved == 0 ? "No players were online to teleport." : "Teleported " + moved + " player(s) to the starting block.";
        return Result.ok(moves, "Item distribution started: one item per player every " + formatSeconds(engine.status().intervalTicks()) + ".");
    }

    public Result stop() {
        if (!engine.stop()) {
            return Result.fail("Item distribution is not running.");
        }
        return Result.ok("Item distribution paused. The world and player progress are untouched.");
    }

    public Result status() {
        DistributionEngine.Status s = engine.status();
        List<String> lines = new ArrayList<>();
        lines.add("Distribution: " + (s.active() ? "running" : "stopped"));
        lines.add("Item pool: " + s.poolSize() + " items");
        lines.add("Interval: " + formatSeconds(s.intervalTicks()));
        lines.add("Next distribution: " + (s.active() ? "in " + formatSeconds(s.ticksRemaining()) : "-"));
        if (s.pendingOverrides() > 0) {
            lines.add("Pending overrides: " + s.pendingOverrides());
        }
        if (s.portalBoostRemaining() > 0) {
            lines.add("Portal boost: " + s.portalBoostRemaining() + " more cycle(s)");
        }
        return Result.ok(lines);
    }

    /** {@code playerName} may be null for a random online player. */
    public Result overwrite(String rawItem, Host.Player target) {
        Optional<String> item = ItemIds.normalize(rawItem);
        if (item.isEmpty() || !host.isKnownItem(item.get())) {
            return Result.fail("Unknown item: " + rawItem);
        }
        Host.Player chosen = target;
        if (chosen == null) {
            Collection<Host.Player> online = host.onlinePlayers();
            if (online.isEmpty()) {
                return Result.fail("No players are online.");
            }
            chosen = List.copyOf(online).get(random.nextInt(online.size()));
        }
        engine.queueOverride(chosen.id(), item.get());
        return Result.ok(chosen.name() + " will receive " + item.get() + " instead of their next random item.");
    }

    public Result portalBoost(Integer cycles) {
        int count = cycles == null ? config.get().portalBoostCycles() : cycles;
        if (count < 1 || count > OneBlockConfig.MAX_PORTAL_BOOST_CYCLES) {
            return Result.fail("Cycles must be between 1 and " + OneBlockConfig.MAX_PORTAL_BOOST_CYCLES + ".");
        }
        engine.setPortalBoost(count);
        return Result.ok("The next " + count + " distribution(s) will give End portal frames instead of random items.");
    }

    public Result reload() {
        Host.ReloadResult result = host.reloadConfig();
        List<String> lines = new ArrayList<>(result.messages());
        lines.add(result.applied() ? "Configuration reloaded." : "Configuration not changed.");
        return new Result(result.applied(), lines);
    }

    public Result interval(double seconds) {
        if (Double.isNaN(seconds) || seconds < OneBlockConfig.MIN_INTERVAL_SECONDS
                || seconds > OneBlockConfig.MAX_INTERVAL_SECONDS) {
            return Result.fail("The interval must be between " + OneBlockConfig.MIN_INTERVAL_SECONDS + " and "
                    + (long) OneBlockConfig.MAX_INTERVAL_SECONDS + " seconds.");
        }
        Host.ReloadResult result = host.setInterval(seconds);
        List<String> lines = new ArrayList<>(result.messages());
        if (result.applied()) {
            lines.add("Interval set to " + formatSeconds((int) Math.round(seconds * 20)) + " and saved to the config.");
        } else {
            lines.add("Interval not changed.");
        }
        return new Result(result.applied(), lines);
    }

    public static String formatSeconds(int ticks) {
        double seconds = ticks / 20.0;
        return seconds == Math.floor(seconds) ? String.format(Locale.ROOT, "%d s", (long) seconds)
                : String.format(Locale.ROOT, "%.2f s", seconds);
    }
}
