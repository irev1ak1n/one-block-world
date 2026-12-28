package dev.oneblock.core.config;

import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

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

    private static final Pattern INTERVAL_LINE = Pattern.compile("(?m)^((?:(?!//).)*?\"intervalSeconds\"\\s*:\\s*)[^,}\\s/]+");

    /**
     * Writes a new interval into the config file, keeping comments and every other setting.
     * Returns an error message, or null when the file was updated. Does not reload.
     */
    public String writeInterval(double seconds) {
        String number = new BigDecimal(seconds).setScale(3, RoundingMode.HALF_UP).stripTrailingZeros().toPlainString();
        try {
            String text = Files.exists(file) ? Files.readString(file, StandardCharsets.UTF_8) : DefaultConfig.TEXT;
            Matcher matcher = INTERVAL_LINE.matcher(text);
            String updated;
            if (matcher.find()) {
                updated = matcher.replaceFirst("$1" + number);
            } else {
                int brace = text.indexOf('{');
                if (brace < 0) {
                    return file.getFileName() + " has no JSON object to put the interval in";
                }
                updated = text.substring(0, brace + 1) + "\n  \"intervalSeconds\": " + number + ","
                        + text.substring(brace + 1);
            }
            Files.createDirectories(file.toAbsolutePath().getParent());
            Files.writeString(file, updated, StandardCharsets.UTF_8);
            return null;
        } catch (IOException e) {
            return "could not write " + file + ": " + e.getMessage();
        }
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
