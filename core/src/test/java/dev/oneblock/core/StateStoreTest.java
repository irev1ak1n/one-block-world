package dev.oneblock.core;

import dev.oneblock.core.state.RuntimeState;
import dev.oneblock.core.state.StateStore;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class StateStoreTest {
    @Test
    void missingFileGivesFreshState(@TempDir Path dir) {
        RuntimeState state = new StateStore(dir.resolve("state.json")).load();
        assertFalse(state.active);
        assertFalse(state.startBlockPlaced);
        assertTrue(state.overrides.isEmpty());
    }

    @Test
    void everythingRoundTrips(@TempDir Path dir) throws IOException {
        StateStore store = new StateStore(dir.resolve("sub/state.json"));
        RuntimeState state = new RuntimeState();
        state.active = true;
        state.ticksRemaining = 123;
        state.portalBoostRemaining = 4;
        state.startBlockPlaced = true;
        state.endFountainPlaced = true;
        state.knownPlayers.add("uuid-1");
        state.overrides.add(new RuntimeState.PendingOverride("uuid-1", "minecraft:diamond"));
        store.save(state);

        RuntimeState back = store.load();
        assertTrue(back.active);
        assertEquals(123, back.ticksRemaining);
        assertEquals(4, back.portalBoostRemaining);
        assertTrue(back.startBlockPlaced);
        assertTrue(back.endFountainPlaced);
        assertTrue(back.knownPlayers.contains("uuid-1"));
        assertEquals(1, back.overrides.size());
        assertEquals("minecraft:diamond", back.overrides.get(0).item);
        assertFalse(Files.exists(dir.resolve("sub/state.json.tmp")), "no temporary file is left");
    }

    @Test
    void damagedFileIsMovedAsideAndReplaced(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("state.json");
        Files.writeString(file, "{ not json");
        RuntimeState state = new StateStore(file).load();
        assertFalse(state.active);
        assertTrue(Files.exists(dir.resolve("state.json.damaged")));
        assertFalse(Files.exists(file));
    }

    @Test
    void emptyFileIsTreatedAsDamaged(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("state.json");
        Files.writeString(file, "");
        assertFalse(new StateStore(file).load().active);
    }

    @Test
    void badValuesAreRepaired(@TempDir Path dir) throws IOException {
        Path file = dir.resolve("state.json");
        Files.writeString(file, "{\"active\": true, \"ticksRemaining\": -5, \"portalBoostRemaining\": -1,"
                + " \"overrides\": [null, {\"player\": \"a\"}, {\"player\": \"b\", \"item\": \"minecraft:stick\"}]}");
        RuntimeState state = new StateStore(file).load();
        assertEquals(0, state.ticksRemaining);
        assertEquals(0, state.portalBoostRemaining);
        assertEquals(1, state.overrides.size());
    }
}
