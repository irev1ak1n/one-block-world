package dev.oneblock.core.config;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/** Owns the config file and the currently active settings. A failed reload keeps the active settings. */
public final class ConfigStore {
    private final Path file;
    private volatile OneBlockConfig current = OneBlockConfig.defaults();

    public ConfigStore(Path file) {
        this.file = file;
    }

    public OneBlockConfig current() {
        return current;
    }

    /** Outcome of {@link #load()} or {@link #reload()}. {@code applied} tells whether the settings changed to the file's. */
    public record Outcome(boolean applied, List<String> messages) {
    }

    /** First load: writes the documented default file when there is none. */
    public Outcome load() {
        List<String> messages = new ArrayList<>();
        if (!Files.exists(file)) {
            try {
                Files.createDirectories(file.toAbsolutePath().getParent());
                Files.writeString(file, DefaultConfig.TEXT, StandardCharsets.UTF_8);
                messages.add("created " + file.getFileName() + " with the default settings");
            } catch (IOException e) {
                messages.add("could not write " + file + ": " + e.getMessage() + "; using defaults");
            }
            current = OneBlockConfig.defaults();
            return new Outcome(true, messages);
        }
        return read(messages);
    }

    public Outcome reload() {
        return read(new ArrayList<>());
    }

    private Outcome read(List<String> messages) {
        String text;
        try {
            text = Files.readString(file, StandardCharsets.UTF_8);
        } catch (IOException e) {
            messages.add("could not read " + file + ": " + e.getMessage() + "; keeping the current settings");
            return new Outcome(false, messages);
        }
        ConfigParser.Result result = ConfigParser.parse(text);
        if (!result.ok()) {
            messages.add(file.getFileName() + " is " + result.failure() + "; keeping the current settings");
            return new Outcome(false, messages);
        }
        result.warnings().forEach(messages::add);
        current = result.config();
        return new Outcome(true, messages);
    }
}
