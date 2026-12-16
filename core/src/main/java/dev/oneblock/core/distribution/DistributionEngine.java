package dev.oneblock.core.distribution;

import dev.oneblock.core.items.ItemPool;
import dev.oneblock.core.state.RuntimeState;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Iterator;
import java.util.List;
import java.util.UUID;
import java.util.random.RandomGenerator;

/**
 * The distribution clock and the choice of items. It is driven by {@link #tick}, once per server tick,
 * so there is exactly one timer. It knows nothing about Minecraft; the caller turns each
 * {@link Delivery} into an item.
 */
public final class DistributionEngine {
    public static final String PORTAL_FRAME = "minecraft:end_portal_frame";

    public enum Source { RANDOM, OVERRIDE, PORTAL_BOOST }

    public record Delivery(UUID player, String item, Source source) {
    }

    public record Status(boolean active, int ticksRemaining, int intervalTicks, int poolSize, int pendingOverrides,
                         int portalBoostRemaining) {
    }

    private final RuntimeState state;
    private final RandomGenerator random;
    private ItemPool pool;
    private int intervalTicks;
    private boolean dirty;

    public DistributionEngine(RuntimeState state, ItemPool pool, int intervalTicks, RandomGenerator random) {
        this.state = state;
        this.pool = pool;
        this.intervalTicks = Math.max(1, intervalTicks);
        this.random = random;
        clampRemaining();
    }

    public synchronized boolean isActive() {
        return state.active;
    }

    /** Starts a fresh countdown. Returns false, changing nothing, when already running. */
    public synchronized boolean start() {
        if (state.active) {
            return false;
        }
        state.active = true;
        state.ticksRemaining = intervalTicks;
        dirty = true;
        return true;
    }

    /** Pauses distribution. Returns false when it was not running. */
    public synchronized boolean stop() {
        if (!state.active) {
            return false;
        }
        state.active = false;
        dirty = true;
        return true;
    }

    /** Applies a reloaded configuration without disturbing a running countdown more than needed. */
    public synchronized void configure(ItemPool newPool, int newIntervalTicks) {
        this.pool = newPool;
        this.intervalTicks = Math.max(1, newIntervalTicks);
        clampRemaining();
        dirty = true;
    }

    private void clampRemaining() {
        if (state.active) {
            if (state.ticksRemaining <= 0 || state.ticksRemaining > intervalTicks) {
                state.ticksRemaining = intervalTicks;
            }
        }
    }

    /**
     * Advances one tick. When a cycle is due, returns one delivery per online player, each chosen
     * independently: a pending override first, then a portal boost, otherwise a random item.
     * Players who are offline receive nothing and nothing is saved up for them.
     */
    public synchronized List<Delivery> tick(Collection<UUID> online) {
        if (!state.active) {
            return List.of();
        }
        if (--state.ticksRemaining > 0) {
            return List.of();
        }
        state.ticksRemaining = intervalTicks;
        dirty = true;
        return runCycle(online);
    }

    private List<Delivery> runCycle(Collection<UUID> online) {
        List<Delivery> deliveries = new ArrayList<>();
        for (UUID player : online) {
            Delivery delivery = choose(player);
            if (delivery != null) {
                deliveries.add(delivery);
            }
        }
        if (state.portalBoostRemaining > 0 && deliveries.stream().anyMatch(d -> d.source() == Source.PORTAL_BOOST)) {
            state.portalBoostRemaining--;
        }
        return deliveries;
    }

    private Delivery choose(UUID player) {
        String id = player.toString();
        Iterator<RuntimeState.PendingOverride> iterator = state.overrides.iterator();
        while (iterator.hasNext()) {
            RuntimeState.PendingOverride pending = iterator.next();
            if (pending.player.equals(id)) {
                iterator.remove();
                return new Delivery(player, pending.item, Source.OVERRIDE);
            }
        }
        if (state.portalBoostRemaining > 0) {
            return new Delivery(player, PORTAL_FRAME, Source.PORTAL_BOOST);
        }
        if (pool.isEmpty()) {
            return null;
        }
        return new Delivery(player, pool.pick(random), Source.RANDOM);
    }

    /** Replaces the player's next random item. Several overrides for one player are used one per cycle. */
    public synchronized void queueOverride(UUID player, String item) {
        state.overrides.add(new RuntimeState.PendingOverride(player.toString(), item));
        dirty = true;
    }

    /** Replaces the next {@code cycles} distributions with End portal frames. */
    public synchronized void setPortalBoost(int cycles) {
        state.portalBoostRemaining = Math.max(0, cycles);
        dirty = true;
    }

    public synchronized Status status() {
        return new Status(state.active, state.active ? state.ticksRemaining : 0, intervalTicks, pool.size(),
                state.overrides.size(), state.portalBoostRemaining);
    }

    /** True once after any change to persisted state; the caller then saves. */
    public synchronized boolean consumeDirty() {
        boolean was = dirty;
        dirty = false;
        return was;
    }

    public synchronized void markDirty() {
        dirty = true;
    }
}
