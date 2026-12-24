package dev.oneblock.mod;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.context.CommandContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.IdentifierArgument;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.data.worldgen.features.EndFeatures;
import net.minecraft.resources.Identifier;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.permissions.Permissions;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.Relative;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.alchemy.Potion;
import net.minecraft.world.item.alchemy.PotionContents;
import net.minecraft.world.item.alchemy.Potions;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.levelgen.feature.Feature;

import java.util.List;
import java.util.Optional;
import java.util.Set;

/** Everything that differs between Minecraft versions, for 26.3. The shared classes only call this. */
final class Compat {
    private Compat() {
    }

    static boolean isOperator(CommandSourceStack source) {
        return source.permissions().hasPermission(Permissions.COMMANDS_GAMEMASTER);
    }

    static ArgumentType<?> idArgument() {
        return IdentifierArgument.id();
    }

    static String readId(CommandContext<CommandSourceStack> context, String name) {
        return IdentifierArgument.getId(context, name).toString();
    }

    static String playerName(ServerPlayer player) {
        return player.getGameProfile().name();
    }

    static ServerLevel level(ServerPlayer player) {
        return player.level();
    }

    static Optional<Item> findItem(String id) {
        Identifier identifier = Identifier.tryParse(id);
        return identifier == null ? Optional.empty() : BuiltInRegistries.ITEM.getOptional(identifier);
    }

    static Optional<Block> findBlock(String id) {
        Identifier identifier = Identifier.tryParse(id);
        return identifier == null ? Optional.empty() : BuiltInRegistries.BLOCK.getOptional(identifier);
    }

    static ItemStack enchant(RandomSource random, ItemStack stack, int level, RegistryAccess access) {
        return EnchantmentHelper.enchantItem(random, stack, level, access, Optional.empty());
    }

    static void randomPotion(ItemStack stack, RandomSource random) {
        List<Holder.Reference<Potion>> potions = BuiltInRegistries.POTION.listElements()
                .filter(holder -> !holder.is(Potions.WATER) && !holder.is(Potions.MUNDANE)
                        && !holder.is(Potions.THICK) && !holder.is(Potions.AWKWARD))
                .toList();
        if (!potions.isEmpty()) {
            stack.set(DataComponents.POTION_CONTENTS, new PotionContents(potions.get(random.nextInt(potions.size()))));
        }
    }

    static BlockPos spawnPos(ServerLevel level) {
        return level.getRespawnData().pos();
    }

    static int minY(ServerLevel level) {
        return level.getMinY();
    }

    static int maxY(ServerLevel level) {
        return level.getMaxY();
    }

    static void teleport(ServerPlayer player, ServerLevel level, double x, double y, double z) {
        player.teleportTo(level, x, y, z, Set.<Relative>of(), player.getYRot(), 0.0F, true);
    }

    /** Puts the inactive exit portal fountain into the End. */
    static void placeEndFountain(ServerLevel end, BlockPos pos) {
        Holder.Reference<Feature> feature = end.registryAccess().getOrThrow(EndFeatures.END_PODIUM_INACTIVE);
        feature.value().place(end, end.getChunkSource().getGenerator(), RandomSource.create(), pos);
    }
}
