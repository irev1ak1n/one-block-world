package dev.oneblock.core.state;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonParseException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

/** Reads and writes {@link RuntimeState} as JSON. Writes go through a temporary file so a crash cannot truncate it. */
public final class StateStore {
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

    private final Path file;

    public StateStore(Path file) {
        this.file = file;
    }

    public Path file() {
        return file;
    }

    /** A damaged file is moved aside and a fresh state is returned. */
    public RuntimeState load() {
        if (!Files.exists(file)) {
            return new RuntimeState();
        }
        try {
            RuntimeState state = GSON.fromJson(Files.readString(file, StandardCharsets.UTF_8), RuntimeState.class);
            if (state == null) {
                throw new JsonParseException("empty file");
            }
            state.sanitize();
            return state;
        } catch (IOException | JsonParseException e) {
            moveAside();
            return new RuntimeState();
        }
    }

    private void moveAside() {
        try {
            Files.move(file, file.resolveSibling(file.getFileName() + ".damaged"), StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException ignored) {
            // The next save replaces the file anyway.
        }
    }

    public void save(RuntimeState state) throws IOException {
        Files.createDirectories(file.toAbsolutePath().getParent());
        Path temp = file.resolveSibling(file.getFileName() + ".tmp");
        Files.writeString(temp, GSON.toJson(state), StandardCharsets.UTF_8);
        try {
            Files.move(temp, file, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        } catch (IOException atomicNotSupported) {
            Files.move(temp, file, StandardCopyOption.REPLACE_EXISTING);
        }
    }
}
