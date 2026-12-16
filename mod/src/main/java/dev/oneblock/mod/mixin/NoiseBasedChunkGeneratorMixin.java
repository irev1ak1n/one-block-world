package dev.oneblock.mod.mixin;

import net.minecraft.core.Holder;
import net.minecraft.server.level.WorldGenRegion;
import net.minecraft.world.level.StructureManager;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.BiomeManager;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.levelgen.NoiseBasedChunkGenerator;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.blending.Blender;
import org.jspecify.annotations.Nullable;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

import java.util.Set;
import java.util.concurrent.CompletableFuture;

/**
 * Leaves every noise-generated chunk empty: no terrain, surface, bedrock, carvers or fluids.
 * Biomes are a separate step and stay exactly as in vanilla.
 */
@Mixin(NoiseBasedChunkGenerator.class)
public abstract class NoiseBasedChunkGeneratorMixin {
    @Inject(method = "buildTerrain", at = @At("HEAD"), cancellable = true)
    private void oneblock$leaveEmpty(ChunkAccess chunk, Blender blender, RandomState randomState,
                                     StructureManager structureManager, BiomeManager biomeManager,
                                     @Nullable WorldGenRegion carverBiomeRegion, Set<Holder<Biome>> possibleBiomes,
                                     CallbackInfoReturnable<CompletableFuture<ChunkAccess>> cir) {
        cir.setReturnValue(CompletableFuture.completedFuture(chunk));
    }
}
