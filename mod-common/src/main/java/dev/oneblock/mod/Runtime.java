package dev.oneblock.mod;

import dev.oneblock.core.command.Controller;
import dev.oneblock.core.config.ConfigStore;
import dev.oneblock.core.config.OneBlockConfig;
import dev.oneblock.core.distribution.DistributionEngine;
import dev.oneblock.core.distribution.Handout;
import dev.oneblock.core.items.ItemPool;
import dev.oneblock.core.state.RuntimeState;
import dev.oneblock.core.state.StateStore;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.storage.LevelResource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/** Everything OneBlock keeps for one running server. All methods run on the server thread. */
final class Runtime {
    static final Logger LOG = LoggerFactory.getLogger("OneBlock");

    /** Test aid, off by default: -Doneblock.drawLog=true logs every handout and the item pool. */
    static final boolean DRAW_LOG = Boolean.getBoolean("oneblock.drawLog");

    final MinecraftServer server;
    final ConfigStore configStore;
    final StateStore stateStore;
    final RuntimeState state;
    final DistributionEngine engine;
    final Controller controller;
    final GameHost host;
    private ItemPool pool;

    Runtime(MinecraftServer server) {
        this.server = server;
        this.configStore = new ConfigStore(FabricLoader.getInstance().getConfigDir().resolve("oneblock.json"));
        ConfigStore.Outcome loaded = configStore.load();
        loaded.messages().forEach(message -> LOG.warn("config: {}", message));

        this.stateStore = new StateStore(server.getWorldPath(LevelResource.ROOT).resolve("oneblock").resolve("state.json"));
        this.state = stateStore.load();
        this.pool = buildPool(configStore.current());
        this.engine = new DistributionEngine(state, pool, configStore.current().intervalTicks(),
                ThreadLocalRandom.current());
        this.host = new GameHost(this);
        this.controller = new Controller(engine, host, configStore::current, ThreadLocalRandom.current());
    }

    private static ItemPool buildPool(OneBlockConfig config) {
        List<String> registered = ItemFactory.registeredIds();
        ItemPool built = ItemPool.build(registered, config);
        built.unmatched().forEach(message -> LOG.warn("config: {}", message));
        if (DRAW_LOG) {
            LOG.info("pool {} {} {}", built.size(), registered.size(), String.join(",", built.ids()));
            LOG.info("registered {}", String.join(",", registered));
        }
        if (built.isEmpty()) {
            LOG.warn("The item pool is empty, so no random items will be given out. Check the whitelist and blacklist.");
        }
        return built;
    }

    /** Re-reads the config and applies it. Existing worlds are not touched. */
    List<String> reload(boolean[] applied) {
        ConfigStore.Outcome outcome = configStore.reload();
        List<String> messages = new ArrayList<>(outcome.messages());
        applied[0] = outcome.applied();
        if (outcome.applied()) {
            pool = buildPool(configStore.current());
            engine.configure(pool, configStore.current().intervalTicks());
            messages.addAll(pool.unmatched());
            messages.add("The item pool now has " + pool.size() + " items.");
            saveIfDirty();
        }
        return messages;
    }

    /** Saves the interval to the config file, then reloads so the engine picks it up. */
    List<String> setInterval(double seconds, boolean[] applied) {
        String error = configStore.writeInterval(seconds);
        if (error != null) {
            applied[0] = false;
            return new ArrayList<>(List.of(error));
        }
        return reload(applied);
    }

    ItemPool pool() {
        return pool;
    }

    void onStarted() {
        if (configStore.current().autoStart() && !engine.isActive()) {
            engine.start();
            LOG.info("Item distribution started automatically (autoStart).");
        }
        WorldSetup.placeStartBlock(this);
        saveIfDirty();
    }

    void tick() {
        List<UUID> online = new ArrayList<>();
        for (ServerPlayer player : server.getPlayerList().getPlayers()) {
            if (player.isAlive()) {
                online.add(player.getUUID());
            }
        }

        for (DistributionEngine.Delivery delivery : engine.tick(online)) {
            ServerPlayer player = server.getPlayerList().getPlayer(delivery.player());
            if (player != null) {
                Handout.Outcome outcome = give(player, delivery.item());
                if (DRAW_LOG) {
                    LOG.info("draw {} {} {} {} {} {}", System.currentTimeMillis(), server.getTickCount(),
                            Compat.playerName(player), delivery.item(), delivery.source(), outcome);
                }
            }
        }

        WorldSetup.tickEnd(this);
        saveIfDirty();
    }

    private Handout.Outcome give(ServerPlayer player, String id) {
        ItemStack stack = ItemFactory.create(id, player.getRandom(), server.registryAccess());
        if (stack.isEmpty()) {
            LOG.warn("Could not create item {}", id);
            return Handout.Outcome.FAILED;
        }
        Handout.Outcome outcome = Handout.give(new Handout.Recipient<ItemStack>() {
            @Override
            public boolean tryInsert(ItemStack item) {
                return player.getInventory().add(item);
            }

            @Override
            public void dropAtFeet(ItemStack item) {
                if (item.isEmpty()) {
                    return;
                }
                ServerLevel level = Compat.level(player);
                ItemEntity entity = new ItemEntity(level, player.getX(), player.getY() + 0.1, player.getZ(), item);
                entity.setDeltaMovement(0, 0.1, 0);
                level.addFreshEntity(entity);
            }
        }, stack);
        Compat.level(player).playSound(null, player.getX(), player.getY(), player.getZ(), SoundEvents.ITEM_PICKUP,
                SoundSource.PLAYERS, 0.3F, 1.0F);
        return outcome;
    }

    void saveIfDirty() {
        if (engine.consumeDirty()) {
            save();
        }
    }

    void save() {
        try {
            stateStore.save(state);
        } catch (IOException e) {
            LOG.error("Could not save {}: {}", stateStore.file(), e.toString());
        }
    }
}
