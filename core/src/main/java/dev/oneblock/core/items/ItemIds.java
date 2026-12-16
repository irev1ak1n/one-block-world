package dev.oneblock.core.items;

import java.util.Locale;
import java.util.Optional;
import java.util.regex.Pattern;

/** Parsing of item ids and id patterns (a pattern may contain {@code *}). */
public final class ItemIds {
    private static final Pattern ID = Pattern.compile("[a-z0-9_.-]+:[a-z0-9_./-]+");
    private static final Pattern GLOB = Pattern.compile("[a-z0-9_.-]+:[a-z0-9_./*-]+");

    private ItemIds() {
    }

    /** Lower-cases, adds the {@code minecraft:} namespace when missing and checks the syntax. */
    public static Optional<String> normalize(String raw) {
        return normalize(raw, ID);
    }

    public static Optional<String> normalizePattern(String raw) {
        return normalize(raw, GLOB);
    }

    public static boolean isPattern(String id) {
        return id.indexOf('*') >= 0;
    }

    private static Optional<String> normalize(String raw, Pattern syntax) {
        if (raw == null) {
            return Optional.empty();
        }
        String id = raw.trim().toLowerCase(Locale.ROOT);
        if (id.isEmpty()) {
            return Optional.empty();
        }
        if (id.indexOf(':') < 0) {
            id = "minecraft:" + id;
        }
        return syntax.matcher(id).matches() ? Optional.of(id) : Optional.empty();
    }

    public static boolean matches(String pattern, String id) {
        if (!isPattern(pattern)) {
            return pattern.equals(id);
        }
        StringBuilder regex = new StringBuilder();
        for (String part : pattern.split("\\*", -1)) {
            if (regex.length() > 0) {
                regex.append(".*");
            }
            regex.append(Pattern.quote(part));
        }
        return id.matches(regex.toString());
    }
}
