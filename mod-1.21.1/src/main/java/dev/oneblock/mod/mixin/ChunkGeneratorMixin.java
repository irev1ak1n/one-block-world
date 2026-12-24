package dev.oneblock.mod.mixin;

import net.minecraft.world.level.StructureManager;
import net.minecraft.world.level.WorldGenLevel;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.ChunkGenerator;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Skips feature and structure block placement. Structure starts and their bounding boxes are made in an
 * earlier step and are kept, so structure-dependent rules such as Nether fortress spawning still have
 * their data.
 */
@Mixin(ChunkGenerator.class)
public abstract class ChunkGeneratorMixin {
    @Inject(method = "applyBiomeDecoration", at = @At("HEAD"), cancellable = true)
    private void oneblock$placeNothing(WorldGenLevel level, ChunkAccess chunk, StructureManager structureManager,
                                       CallbackInfo ci) {
        ci.cancel();
    }
}
