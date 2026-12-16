package dev.oneblock.core.state;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/** Everything that must survive a restart. Fields are public for Gson. */
public final class RuntimeState {
    public int version = 1;

    /** Whether item distribution is running. */
    public boolean active;

    /** Ticks until the next distribution; only meaningful while active. */
    public int ticksRemaining;

    /** Upcoming cycles that hand out End portal frames. */
    public int portalBoostRemaining;

    public List<PendingOverride> overrides = new ArrayList<>();

    /** The starting block has been placed in this world. Never placed twice. */
    public boolean startBlockPlaced;

    /** Block position {x, y, z} of the starting block; null until it has been placed. */
    public int[] startPos;

    /** The End's exit portal fountain has been placed in this world. */
    public boolean endFountainPlaced;

    /** Players that have joined at least once with the mod. */
    public Set<String> knownPlayers = new LinkedHashSet<>();

    public static final class PendingOverride {
        public String player;
        public String item;

        public PendingOverride() {
        }

        public PendingOverride(String player, String item) {
            this.player = player;
            this.item = item;
        }
    }

    /** Repairs values read from a hand-edited or damaged file. */
    public void sanitize() {
        if (ticksRemaining < 0) {
            ticksRemaining = 0;
        }
        if (portalBoostRemaining < 0) {
            portalBoostRemaining = 0;
        }
        if (startPos != null && startPos.length != 3) {
            startPos = null;
        }
        if (overrides == null) {
            overrides = new ArrayList<>();
        }
        overrides.removeIf(o -> o == null || o.player == null || o.item == null);
        if (knownPlayers == null) {
            knownPlayers = new LinkedHashSet<>();
        }
        knownPlayers.removeIf(p -> p == null);
    }
}
