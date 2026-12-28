package dev.oneblock.mod;

import dev.oneblock.core.command.Host;
import net.minecraft.server.level.ServerPlayer;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

final class GameHost implements Host {
    private final Runtime runtime;
    private List<String> allItems;

    GameHost(Runtime runtime) {
        this.runtime = runtime;
    }

    @Override
    public Collection<Player> onlinePlayers() {
        List<Player> players = new ArrayList<>();
        for (ServerPlayer player : runtime.server.getPlayerList().getPlayers()) {
            players.add(new Player(player.getUUID(), Compat.playerName(player)));
        }
        return players;
    }

    @Override
    public boolean isKnownItem(String id) {
        return ItemFactory.find(id).isPresent();
    }

    @Override
    public int teleportAllToStart() {
        int moved = 0;
        for (ServerPlayer player : runtime.server.getPlayerList().getPlayers()) {
            if (player.isAlive()) {
                WorldSetup.teleportToStart(runtime, player);
                moved++;
            }
        }
        return moved;
    }

    @Override
    public ReloadResult reloadConfig() {
        boolean[] applied = new boolean[1];
        List<String> messages = runtime.reload(applied);
        return new ReloadResult(applied[0], messages);
    }

    @Override
    public ReloadResult setInterval(double seconds) {
        boolean[] applied = new boolean[1];
        List<String> messages = runtime.setInterval(seconds, applied);
        return new ReloadResult(applied[0], messages);
    }

    @Override
    public List<String> poolSuggestions() {
        if (allItems == null) {
            allItems = ItemFactory.registeredIds();
        }
        return allItems;
    }
}
