package dev.oneblock.core.command;

import java.util.Collection;
import java.util.List;
import java.util.UUID;

/** What the admin commands need from the game. Implemented by the Fabric mod and by test doubles. */
public interface Host {
    record Player(UUID id, String name) {
    }

    Collection<Player> onlinePlayers();

    /** True for a registered, non-air item. The id is already normalized. */
    boolean isKnownItem(String id);

    /** Teleports every online player to the starting block; returns how many were moved. */
    int teleportAllToStart();

    /** Re-reads the config file and rebuilds the item pool. Returns messages for the operator. */
    ReloadResult reloadConfig();

    /** Saves the interval to the config file and applies it. {@code applied} is false when nothing changed. */
    ReloadResult setInterval(double seconds);

    List<String> poolSuggestions();

    record ReloadResult(boolean applied, List<String> messages) {
    }
}
