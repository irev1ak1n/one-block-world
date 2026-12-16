package dev.oneblock.core.items;

import java.util.Set;

/** Items that are never handed out: administrative, technical or unusable in survival. */
public final class ItemExclusions {
    private static final Set<String> IDS = Set.of(
            "minecraft:air",
            "minecraft:bedrock",
            "minecraft:barrier",
            "minecraft:light",
            "minecraft:command_block",
            "minecraft:chain_command_block",
            "minecraft:repeating_command_block",
            "minecraft:command_block_minecart",
            "minecraft:structure_block",
            "minecraft:structure_void",
            "minecraft:jigsaw",
            "minecraft:test_block",
            "minecraft:test_instance_block",
            "minecraft:debug_stick",
            "minecraft:knowledge_book",
            "minecraft:filled_map",
            "minecraft:written_book",
            "minecraft:reinforced_deepslate");

    private ItemExclusions() {
    }

    public static boolean isExcluded(String id) {
        return IDS.contains(id);
    }

    public static Set<String> all() {
        return IDS;
    }
}
