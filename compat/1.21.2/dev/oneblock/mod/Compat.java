package dev.oneblock.mod;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.context.CommandContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.ResourceLocationArgument;
import net.minecraft.core.BlockPos;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.Relative;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.alchemy.Potion;
import net.minecraft.world.item.alchemy.Potions;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.levelgen.feature.EndPodiumFeature;
import net.minecraft.world.level.levelgen.feature.configurations.NoneFeatureConfiguration;
import net.minecraft.core.Holder;
import net.minecraft.core.component.DataComponents;
import net.minecraft.world.item.alchemy.PotionContents;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.Set;

/** Everything that differs between Minecraft versions, for 1.21.2 to 1.21.5. The shared classes only call this. */
final class Compat {
    private Compat() {
    }

    static boolean isOperator(CommandSourceStack source) {
        return source.hasPermission(2);
    }

    static ArgumentType<?> idArgument() {
        return ResourceLocationArgument.id();
    }

    static String readId(CommandContext<CommandSourceStack> context, String name) {
        return ResourceLocationArgument.getId(context, name).toString();
    }

    static String playerName(ServerPlayer player) {
        return player.getGameProfile().getName();
    }

    static ServerLevel level(ServerPlayer player) {
        return player.serverLevel();
    }

    static Optional<Item> findItem(String id) {
        ResourceLocation location = ResourceLocation.tryParse(id);
        return location == null ? Optional.empty() : BuiltInRegistries.ITEM.getOptional(location);
    }

    static Optional<Block> findBlock(String id) {
        ResourceLocation location = ResourceLocation.tryParse(id);
        return location == null ? Optional.empty() : BuiltInRegistries.BLOCK.getOptional(location);
    }

    static BlockPos spawnPos(ServerLevel level) {
        return level.getSharedSpawnPos();
    }

    static int minY(ServerLevel level) {
        return level.getMinY();
    }

    /** The highest block y, to match the newer versions. */
    static int maxY(ServerLevel level) {
        return level.getMaxY();
    }

    static void teleport(ServerPlayer player, ServerLevel level, double x, double y, double z) {
        player.teleportTo(level, x, y, z, Set.<Relative>of(), player.getYRot(), 0.0F, true);
    }

    /** Puts the inactive exit portal fountain into the End. */
    static void placeEndFountain(ServerLevel end, BlockPos pos) {
        new EndPodiumFeature(false).place(NoneFeatureConfiguration.NONE, end, end.getChunkSource().getGenerator(),
                RandomSource.create(), pos);
    }

    static ItemStack enchant(RandomSource random, ItemStack stack, int level, RegistryAccess access) {
        return EnchantmentHelper.enchantItem(random, stack, level, access, Optional.empty());
    }

    static void randomPotion(ItemStack stack, RandomSource random) {
        List<Holder.Reference<Potion>> potions = new ArrayList<>();
        BuiltInRegistries.POTION.listElements().forEach(holder -> {
            if (!holder.is(Potions.WATER) && !holder.is(Potions.MUNDANE) && !holder.is(Potions.THICK)
                    && !holder.is(Potions.AWKWARD)) {
                potions.add(holder);
            }
        });
        if (!potions.isEmpty()) {
            stack.set(DataComponents.POTION_CONTENTS, new PotionContents(potions.get(random.nextInt(potions.size()))));
        }
    }
}
