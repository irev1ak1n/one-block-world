package dev.oneblock.core;

import dev.oneblock.core.config.ConfigParser;
import dev.oneblock.core.config.OneBlockConfig;
import dev.oneblock.core.items.ItemExclusions;
import dev.oneblock.core.items.ItemIds;
import dev.oneblock.core.items.ItemPool;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.*;

class ItemPoolTest {
    static final List<String> REGISTRY = List.of(
            "minecraft:air", "minecraft:stone", "minecraft:diamond", "minecraft:stick", "minecraft:bedrock",
            "minecraft:barrier", "minecraft:command_block", "minecraft:chain_command_block",
            "minecraft:repeating_command_block", "minecraft:command_block_minecart", "minecraft:structure_block",
            "minecraft:structure_void", "minecraft:jigsaw", "minecraft:light", "minecraft:debug_stick",
            "minecraft:knowledge_book", "minecraft:end_portal_frame", "minecraft:ender_eye",
            "minecraft:cow_spawn_egg", "minecraft:pig_spawn_egg", "minecraft:netherite_sword",
            "minecraft:blaze_rod");

    static OneBlockConfig config(String json) {
        return ConfigParser.parse(json).config();
    }

    @Test
    void administrativeItemsAreExcluded() {
        ItemPool pool = ItemPool.build(REGISTRY, OneBlockConfig.defaults());
        for (String id : List.of("minecraft:air", "minecraft:bedrock", "minecraft:barrier", "minecraft:command_block",
                "minecraft:chain_command_block", "minecraft:repeating_command_block",
                "minecraft:command_block_minecart", "minecraft:structure_block", "minecraft:structure_void",
                "minecraft:jigsaw", "minecraft:light", "minecraft:debug_stick", "minecraft:knowledge_book")) {
            assertFalse(pool.contains(id), id);
            assertTrue(ItemExclusions.isExcluded(id), id);
        }
    }

    @Test
    void portalFramesAndEyesAreIncluded() {
        ItemPool pool = ItemPool.build(REGISTRY, OneBlockConfig.defaults());
        assertTrue(pool.contains("minecraft:end_portal_frame"));
        assertTrue(pool.contains("minecraft:ender_eye"));
        assertTrue(pool.contains("minecraft:blaze_rod"));
        assertTrue(pool.contains("minecraft:cow_spawn_egg"));
        assertFalse(ItemExclusions.isExcluded("minecraft:end_portal_frame"));
    }

    @Test
    void poolSizeIsRegistryMinusExclusions() {
        ItemPool pool = ItemPool.build(REGISTRY, OneBlockConfig.defaults());
        long excluded = REGISTRY.stream().filter(ItemExclusions::isExcluded).count();
        assertEquals(REGISTRY.size() - excluded, pool.size());
    }

    @Test
    void duplicatesInTheRegistryCollapse() {
        List<String> doubled = new ArrayList<>(REGISTRY);
        doubled.addAll(REGISTRY);
        assertEquals(ItemPool.build(REGISTRY, OneBlockConfig.defaults()).size(),
                ItemPool.build(doubled, OneBlockConfig.defaults()).size());
    }

    @Test
    void blacklistRemovesExactAndWildcardEntries() {
        ItemPool pool = ItemPool.build(REGISTRY, config("{\"blacklist\": [\"diamond\", \"*_spawn_egg\"]}"));
        assertFalse(pool.contains("minecraft:diamond"));
        assertFalse(pool.contains("minecraft:cow_spawn_egg"));
        assertFalse(pool.contains("minecraft:pig_spawn_egg"));
        assertTrue(pool.contains("minecraft:stick"));
    }

    @Test
    void whitelistRestrictsThePool() {
        ItemPool pool = ItemPool.build(REGISTRY, config("{\"whitelist\": [\"stick\", \"minecraft:*_spawn_egg\"]}"));
        assertEquals(List.of("minecraft:cow_spawn_egg", "minecraft:pig_spawn_egg", "minecraft:stick"), pool.ids());
    }

    @Test
    void blacklistWinsOverWhitelist() {
        ItemPool pool = ItemPool.build(REGISTRY,
                config("{\"whitelist\": [\"stick\", \"diamond\"], \"blacklist\": [\"diamond\"]}"));
        assertEquals(List.of("minecraft:stick"), pool.ids());
    }

    @Test
    void whitelistCannotBringBackExcludedItems() {
        ItemPool pool = ItemPool.build(REGISTRY, config("{\"whitelist\": [\"command_block\", \"bedrock\", \"stick\"]}"));
        assertEquals(List.of("minecraft:stick"), pool.ids());
    }

    @Test
    void entriesThatMatchNothingAreReported() {
        ItemPool pool = ItemPool.build(REGISTRY,
                config("{\"blacklist\": [\"minecraft:nothing\"], \"whitelist\": [\"stick\", \"minecraft:fake*\"]}"));
        assertEquals(2, pool.unmatched().size());
    }

    @Test
    void emptyWhitelistMeansNoRestriction() {
        assertEquals(ItemPool.build(REGISTRY, OneBlockConfig.defaults()).size(),
                ItemPool.build(REGISTRY, config("{\"whitelist\": []}")).size());
    }

    @Test
    void everythingBlacklistedGivesAnEmptyPool() {
        ItemPool pool = ItemPool.build(REGISTRY, config("{\"blacklist\": [\"minecraft:*\"]}"));
        assertTrue(pool.isEmpty());
        assertEquals(0, pool.size());
    }

    @Test
    void randomPickStaysInThePoolAndCoversIt() {
        ItemPool pool = ItemPool.build(REGISTRY, OneBlockConfig.defaults());
        Random random = new Random(42);
        Map<String, Integer> seen = new HashMap<>();
        for (int i = 0; i < 5000; i++) {
            String id = pool.pick(random);
            assertTrue(pool.contains(id));
            seen.merge(id, 1, Integer::sum);
        }
        assertEquals(pool.size(), seen.size(), "every item should come up");
        double expected = 5000.0 / pool.size();
        for (int count : seen.values()) {
            assertTrue(count > expected * 0.6 && count < expected * 1.4, "roughly uniform: " + count);
        }
    }

    @Test
    void pickIsDeterministicForASeed() {
        ItemPool pool = ItemPool.build(REGISTRY, OneBlockConfig.defaults());
        Random a = new Random(7);
        Random b = new Random(7);
        for (int i = 0; i < 100; i++) {
            assertEquals(pool.pick(a), pool.pick(b));
        }
    }

    @Test
    void idParsing() {
        assertEquals("minecraft:diamond", ItemIds.normalize(" Diamond ").orElseThrow());
        assertEquals("mod:thing", ItemIds.normalize("mod:thing").orElseThrow());
        assertTrue(ItemIds.normalize("").isEmpty());
        assertTrue(ItemIds.normalize("a b").isEmpty());
        assertTrue(ItemIds.normalize("*").isEmpty());
        assertTrue(ItemIds.normalizePattern("*_sword").isPresent());
        assertTrue(ItemIds.matches("minecraft:*_sword", "minecraft:iron_sword"));
        assertFalse(ItemIds.matches("minecraft:*_sword", "minecraft:iron_sword_x"));
        assertTrue(ItemIds.matches("minecraft:stick", "minecraft:stick"));
    }
}
