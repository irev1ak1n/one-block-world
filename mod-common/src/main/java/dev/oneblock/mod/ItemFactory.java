package dev.oneblock.mod;

import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.util.RandomSource;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/** Turns an item id into one stack, with random enchantments or potion effects where that makes sense. */
final class ItemFactory {
    /** Chance that an enchantable tool, weapon or armor piece arrives enchanted. */
    private static final float ENCHANT_CHANCE = 0.25F;

    private ItemFactory() {
    }

    static Optional<Item> find(String id) {
        return Compat.findItem(id).filter(item -> item != Items.AIR);
    }

    /** Every registered item except air, as normalized ids. */
    static List<String> registeredIds() {
        List<String> ids = new ArrayList<>();
        for (Item item : BuiltInRegistries.ITEM) {
            if (item != Items.AIR) {
                ids.add(BuiltInRegistries.ITEM.getKey(item).toString());
            }
        }
        return ids;
    }

    static ItemStack create(String id, RandomSource random, RegistryAccess access) {
        Item item = find(id).orElse(Items.AIR);
        ItemStack stack = new ItemStack(item);
        if (stack.isEmpty()) {
            return stack;
        }

        if (item == Items.ENCHANTED_BOOK) {
            return Compat.enchant(random, new ItemStack(Items.BOOK), 20 + random.nextInt(11), access);
        }
        if (item == Items.POTION || item == Items.SPLASH_POTION || item == Items.LINGERING_POTION
                || item == Items.TIPPED_ARROW) {
            Compat.randomPotion(stack, random);
            return stack;
        }
        if (stack.isEnchantable() && random.nextFloat() < ENCHANT_CHANCE) {
            return Compat.enchant(random, stack, 5 + random.nextInt(26), access);
        }
        return stack;
    }
}
