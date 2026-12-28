package dev.oneblock.core;

import dev.oneblock.core.config.ConfigParser;
import dev.oneblock.core.config.ConfigStore;
import dev.oneblock.core.config.DefaultConfig;
import dev.oneblock.core.config.OneBlockConfig;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class ConfigTest {
    @Test
    void emptyObjectGivesDefaults() {
        ConfigParser.Result result = ConfigParser.parse("{}");
        assertTrue(result.ok());
        assertEquals(OneBlockConfig.defaults(), result.config());
        assertTrue(result.warnings().isEmpty());
    }

    @Test
    void defaultsMatchTheRequirements() {
        OneBlockConfig config = OneBlockConfig.defaults();
        assertEquals(15, config.intervalSeconds());
        assertEquals(300, config.intervalTicks());
        assertEquals("minecraft:grass_block", config.startingBlock());
        assertFalse(config.autoStart());
        assertEquals(5, config.portalBoostCycles());
        assertTrue(config.blacklist().isEmpty());
        assertTrue(config.whitelist().isEmpty());
    }

    @Test
    void shippedFileParsesToDefaultsWithoutWarnings() {
        ConfigParser.Result result = ConfigParser.parse(DefaultConfig.TEXT);
        assertTrue(result.ok(), String.valueOf(result.failure()));
        assertEquals(OneBlockConfig.defaults(), result.config());
        assertEquals(List.of(), result.warnings());
    }

    @Test
    void readsEverySetting() {
        ConfigParser.Result result = ConfigParser.parse("""
                {"intervalSeconds": 2.5, "startingBlock": "dirt", "blacklist": ["Diamond", "minecraft:*_egg"],
                 "whitelist": ["minecraft:stick"], "autoStart": true, "portalBoostCycles": 12}""");
        OneBlockConfig config = result.config();
        assertEquals(2.5, config.intervalSeconds());
        assertEquals(50, config.intervalTicks());
        assertEquals("minecraft:dirt", config.startingBlock());
        assertEquals(List.of("minecraft:diamond", "minecraft:*_egg"), config.blacklist());
        assertEquals(List.of("minecraft:stick"), config.whitelist());
        assertTrue(config.autoStart());
        assertEquals(12, config.portalBoostCycles());
        assertTrue(result.warnings().isEmpty());
    }

    @Test
    void invalidIntervalFallsBackWithWarning() {
        for (String bad : new String[]{"0", "-3", "0.1", "100000", "\"fast\"", "null", "true"}) {
            ConfigParser.Result result = ConfigParser.parse("{\"intervalSeconds\": " + bad + "}");
            assertTrue(result.ok());
            assertEquals(15, result.config().intervalSeconds(), bad);
            assertEquals(1, result.warnings().size(), bad);
        }
    }

    @Test
    void invalidBoostAndBooleanFallBack() {
        ConfigParser.Result result = ConfigParser.parse("{\"portalBoostCycles\": 0, \"autoStart\": \"yes\"}");
        assertEquals(5, result.config().portalBoostCycles());
        assertFalse(result.config().autoStart());
        assertEquals(2, result.warnings().size());
        assertEquals(5, ConfigParser.parse("{\"portalBoostCycles\": 2.5}").config().portalBoostCycles());
        assertEquals(5, ConfigParser.parse("{\"portalBoostCycles\": 1001}").config().portalBoostCycles());
        assertEquals(1000, ConfigParser.parse("{\"portalBoostCycles\": 1000}").config().portalBoostCycles());
    }

    @Test
    void invalidBlockAndListEntriesAreDropped() {
        ConfigParser.Result result = ConfigParser.parse(
                "{\"startingBlock\": \"Not A Block\", \"blacklist\": [\"minecraft:ok\", 5, \"bad id\"], \"whitelist\": \"stick\"}");
        assertEquals("minecraft:grass_block", result.config().startingBlock());
        assertEquals(List.of("minecraft:ok"), result.config().blacklist());
        assertTrue(result.config().whitelist().isEmpty());
        assertEquals(4, result.warnings().size());
    }

    @Test
    void unknownKeysWarn() {
        ConfigParser.Result result = ConfigParser.parse("{\"intervall\": 3}");
        assertEquals(1, result.warnings().size());
        assertEquals(15, result.config().intervalSeconds());
    }

    @Test
    void notJsonIsAFailureWithUsableDefaults() {
        for (String bad : new String[]{"", "{", "[1,2]", "hello", "{\"a\": }"}) {
            ConfigParser.Result result = ConfigParser.parse(bad);
            assertFalse(result.ok(), bad);
            assertEquals(OneBlockConfig.defaults(), result.config());
        }
    }

    @Test
    void commentsAreAllowed() {
        ConfigParser.Result result = ConfigParser.parse("// note\n{ /* x */ \"autoStart\": true # y\n}");
        assertTrue(result.ok(), String.valueOf(result.failure()));
        assertTrue(result.config().autoStart());
    }

    @Test
    void storeWritesDefaultFileOnce(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("config/oneblock.json");
        ConfigStore store = new ConfigStore(file);
        assertTrue(store.load().applied());
        assertTrue(Files.exists(file));
        assertEquals(DefaultConfig.TEXT, Files.readString(file));
        assertEquals(OneBlockConfig.defaults(), store.current());

        Files.writeString(file, "{\"intervalSeconds\": 4}");
        new ConfigStore(file).load();
        assertEquals("{\"intervalSeconds\": 4}", Files.readString(file), "an existing file is never overwritten");
    }

    @Test
    void failedReloadKeepsTheActiveSettings(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("oneblock.json");
        Files.writeString(file, "{\"intervalSeconds\": 4}");
        ConfigStore store = new ConfigStore(file);
        store.load();
        assertEquals(4, store.current().intervalSeconds());

        Files.writeString(file, "{ broken");
        ConfigStore.Outcome outcome = store.reload();
        assertFalse(outcome.applied());
        assertEquals(4, store.current().intervalSeconds());

        Files.writeString(file, "{\"intervalSeconds\": 9}");
        assertTrue(store.reload().applied());
        assertEquals(9, store.current().intervalSeconds());

        Files.delete(file);
        assertFalse(store.reload().applied());
        assertEquals(9, store.current().intervalSeconds());
    }

    @Test
    void writeIntervalKeepsCommentsAndOtherSettings(@TempDir Path dir) {
        Path file = dir.resolve("oneblock.json");
        ConfigStore store = new ConfigStore(file);
        store.load();

        assertNull(store.writeInterval(2.5));
        assertTrue(store.reload().applied());
        assertEquals(2.5, store.current().intervalSeconds());
        assertEquals(OneBlockConfig.defaults().portalBoostCycles(), store.current().portalBoostCycles());
        assertTrue(readFile(file).contains("// Seconds between item distributions"));

        assertNull(store.writeInterval(30));
        assertTrue(readFile(file).contains("\"intervalSeconds\": 30,"));
        store.reload();
        assertEquals(30, store.current().intervalSeconds());
    }

    @Test
    void writeIntervalAddsTheSettingWhenMissing(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("oneblock.json");
        Files.writeString(file, "{ \"autoStart\": true }");
        ConfigStore store = new ConfigStore(file);

        assertNull(store.writeInterval(12));
        store.reload();
        assertEquals(12, store.current().intervalSeconds());
        assertTrue(store.current().autoStart());
    }

    @Test
    void writeIntervalWorksOnAOneLineFile(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("oneblock.json");
        Files.writeString(file, "{\"intervalSeconds\": 2, \"autoStart\": false}");
        ConfigStore store = new ConfigStore(file);

        assertNull(store.writeInterval(1));
        assertEquals(1, readFile(file).split("intervalSeconds", -1).length - 1);
        assertTrue(store.reload().applied());
        assertEquals(1, store.current().intervalSeconds());
    }

    @Test
    void writeIntervalIgnoresCommentedLines(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("oneblock.json");
        Files.writeString(file, "{\n  // \"intervalSeconds\": 99\n  \"intervalSeconds\": 5\n}");
        ConfigStore store = new ConfigStore(file);

        assertNull(store.writeInterval(8));
        store.reload();
        assertEquals(8, store.current().intervalSeconds());
        assertTrue(readFile(file).contains("// \"intervalSeconds\": 99"));
    }

    private static String readFile(Path file) {
        try {
            return Files.readString(file);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    @Test
    void invalidFileOnFirstLoadStillGivesDefaults(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("oneblock.json");
        Files.writeString(file, "nope");
        ConfigStore store = new ConfigStore(file);
        assertFalse(store.load().applied());
        assertEquals(OneBlockConfig.defaults(), store.current());
    }
}
