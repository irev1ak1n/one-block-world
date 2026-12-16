package dev.oneblock.mod;

import dev.oneblock.core.command.CommandTree;
import dev.oneblock.core.command.Controller;
import dev.oneblock.core.command.Host;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;

/** Server-side only: nothing here touches client classes, so vanilla clients can join. */
public final class OneBlock implements ModInitializer {
    private static volatile Runtime runtime;

    @Override
    public void onInitialize() {
        CommandRegistrationCallback.EVENT.register((dispatcher, buildContext, environment) ->
                dispatcher.register(new CommandTree<>(new FabricPlatform(), OneBlock::controller, OneBlock::host).build()));

        ServerLifecycleEvents.SERVER_STARTING.register(server -> runtime = new Runtime(server));
        ServerLifecycleEvents.SERVER_STARTED.register(server -> {
            if (runtime != null) {
                runtime.onStarted();
            }
        });
        ServerLifecycleEvents.SERVER_STOPPING.register(server -> {
            if (runtime != null) {
                runtime.save();
            }
        });
        ServerLifecycleEvents.SERVER_STOPPED.register(server -> runtime = null);

        ServerTickEvents.END_SERVER_TICK.register(server -> {
            if (runtime != null) {
                runtime.tick();
            }
        });
        ServerPlayConnectionEvents.JOIN.register((handler, sender, server) -> {
            if (runtime != null) {
                WorldSetup.onJoin(runtime, handler.getPlayer());
                runtime.saveIfDirty();
            }
        });
    }

    private static Controller controller() {
        Runtime current = runtime;
        return current == null ? null : current.controller;
    }

    private static Host host() {
        Runtime current = runtime;
        return current == null ? null : current.host;
    }
}
