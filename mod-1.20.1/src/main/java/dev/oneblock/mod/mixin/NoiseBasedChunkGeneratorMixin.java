package dev.oneblock.mod.mixin;

import net.minecraft.server.level.WorldGenRegion;
import net.minecraft.world.level.StructureManager;
import net.minecraft.world.level.biome.BiomeManager;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.levelgen.GenerationStep;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.NoiseBasedChunkGenerator;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.blending.Blender;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

import java.util.EnumSet;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

/**
 * Leaves every noise-generated chunk empty: no terrain, fluids, surface, bedrock or carvers. These versions
 * split that work into three steps, so all three are skipped. Biomes are a separate step and stay as in vanilla.
 */
@Mixin(NoiseBasedChunkGenerator.class)
public abstract class NoiseBasedChunkGeneratorMixin {
    @Inject(method = "fillFromNoise", at = @At("HEAD"), cancellable = true)
    private void oneblock$leaveEmpty(Executor executor, Blender blender, RandomState randomState,
                                     StructureManager structureManager, ChunkAccess chunk,
                                     CallbackInfoReturnable<CompletableFuture<ChunkAccess>> cir) {
        // Vanilla primes these two heightmaps at the end of the step we skip.
        Heightmap.primeHeightmaps(chunk, EnumSet.of(Heightmap.Types.OCEAN_FLOOR_WG, Heightmap.Types.WORLD_SURFACE_WG));
        cir.setReturnValue(CompletableFuture.completedFuture(chunk));
    }

    @Inject(method = "buildSurface(Lnet/minecraft/server/level/WorldGenRegion;Lnet/minecraft/world/level/StructureManager;"
            + "Lnet/minecraft/world/level/levelgen/RandomState;Lnet/minecraft/world/level/chunk/ChunkAccess;)V",
            at = @At("HEAD"), cancellable = true)
    private void oneblock$noSurface(WorldGenRegion region, StructureManager structureManager, RandomState randomState,
                                    ChunkAccess chunk, CallbackInfo ci) {
        ci.cancel();
    }

    @Inject(method = "applyCarvers", at = @At("HEAD"), cancellable = true)
    private void oneblock$noCarvers(WorldGenRegion region, long seed, RandomState randomState, BiomeManager biomeManager,
                                    StructureManager structureManager, ChunkAccess chunk,
                                    GenerationStep.Carving carving, CallbackInfo ci) {
        ci.cancel();
    }
}
