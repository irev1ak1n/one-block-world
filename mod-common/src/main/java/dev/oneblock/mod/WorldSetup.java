package dev.oneblock.mod;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.Vec3;

/** The few things OneBlock builds in the world itself: the starting block and the End's exit portal fountain. */
final class WorldSetup {
    /** Where vanilla's End main island surface is, so the fountain sits at its usual height. */
    static final BlockPos END_FOUNTAIN = new BlockPos(0, 64, 0);

    private WorldSetup() {
    }

    /** Places the starting block under the world spawn, once per world. */
    static void placeStartBlock(Runtime runtime) {
        if (runtime.state.startBlockPlaced && runtime.state.startPos != null) {
            return;
        }
        ServerLevel overworld = runtime.server.overworld();
        BlockPos spawn = Compat.spawnPos(overworld);
        int y = spawn.getY() - 1;
        if (y < Compat.minY(overworld) + 1 || y > Compat.maxY(overworld) - 3) {
            y = 63;
        }
        BlockPos pos = new BlockPos(spawn.getX(), y, spawn.getZ());

        overworld.setBlockAndUpdate(pos, startingBlock(runtime).defaultBlockState());
        runtime.state.startPos = new int[]{pos.getX(), pos.getY(), pos.getZ()};
        runtime.state.startBlockPlaced = true;
        runtime.engine.markDirty();
        Runtime.LOG.info("Placed the starting block {} at {}", runtime.configStore.current().startingBlock(), pos.toShortString());
    }

    private static Block startingBlock(Runtime runtime) {
        Block block = Compat.findBlock(runtime.configStore.current().startingBlock()).orElse(Blocks.AIR);
        if (block == Blocks.AIR) {
            Runtime.LOG.warn("startingBlock '{}' is not a block; using minecraft:grass_block",
                    runtime.configStore.current().startingBlock());
            return Blocks.GRASS_BLOCK;
        }
        return block;
    }

    /** Teleports the player onto the starting block, whatever dimension they are in. */
    static void teleportToStart(Runtime runtime, ServerPlayer player) {
        ServerLevel overworld = runtime.server.overworld();
        int[] start = runtime.state.startPos;
        BlockPos pos = start != null ? new BlockPos(start[0], start[1], start[2]) : Compat.spawnPos(overworld).below();
        Compat.teleport(player, overworld, pos.getX() + 0.5, pos.getY() + 1.0, pos.getZ() + 0.5);
        player.setDeltaMovement(Vec3.ZERO);
        player.fallDistance = 0;
    }

    /** First time a player joins this world: survival mode, on the starting block. */
    static void onJoin(Runtime runtime, ServerPlayer player) {
        if (runtime.state.knownPlayers.add(player.getStringUUID())) {
            runtime.engine.markDirty();
            player.setGameMode(GameType.SURVIVAL);
            teleportToStart(runtime, player);
        }
    }

    /** Puts the inactive exit portal fountain into the End before the dragon fight first looks for it. */
    static void tickEnd(Runtime runtime) {
        if (runtime.state.endFountainPlaced) {
            return;
        }
        ServerLevel end = runtime.server.getLevel(Level.END);
        if (end == null || end.players().isEmpty()) {
            return;
        }
        Compat.placeEndFountain(end, END_FOUNTAIN);
        runtime.state.endFountainPlaced = true;
        runtime.engine.markDirty();
        Runtime.LOG.info("Placed the End exit portal fountain at {}", END_FOUNTAIN.toShortString());
    }
}
