package dev.oneblock.core.config;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.oneblock.core.items.ItemIds;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

/**
 * Reads the configuration text. Comments ({@code //}, {@code #}, block comments) are allowed.
 * A bad value falls back to its default and adds a warning; text that is not JSON at all is a failure.
 */
public final class ConfigParser {
    private static final Set<String> KNOWN = Set.of("intervalSeconds", "startingBlock", "blacklist", "whitelist",
            "autoStart", "portalBoostCycles");

    private ConfigParser() {
    }

    /** {@code failure} is null when the text could be read; {@code config} is always usable. */
    public record Result(OneBlockConfig config, List<String> warnings, String failure) {
        public boolean ok() {
            return failure == null;
        }
    }

    public static Result parse(String text) {
        List<String> warnings = new ArrayList<>();
        JsonObject root;
        try {
            JsonElement element = JsonParser.parseString(text);
            if (element == null || !element.isJsonObject()) {
                return new Result(OneBlockConfig.defaults(), warnings, "the file must contain a JSON object");
            }
            root = element.getAsJsonObject();
        } catch (RuntimeException e) {
            return new Result(OneBlockConfig.defaults(), warnings, "not valid JSON: " + firstLine(e.getMessage()));
        }

        for (String key : root.keySet()) {
            if (!KNOWN.contains(key)) {
                warnings.add("unknown setting '" + key + "' ignored");
            }
        }

        OneBlockConfig defaults = OneBlockConfig.defaults();
        double interval = readInterval(root, warnings, defaults.intervalSeconds());
        String block = readBlock(root, warnings, defaults.startingBlock());
        List<String> blacklist = readPatterns(root, "blacklist", warnings);
        List<String> whitelist = readPatterns(root, "whitelist", warnings);
        boolean autoStart = readBoolean(root, "autoStart", warnings, defaults.autoStart());
        int boost = readBoost(root, warnings, defaults.portalBoostCycles());
        return new Result(new OneBlockConfig(interval, block, blacklist, whitelist, autoStart, boost), warnings, null);
    }

    private static double readInterval(JsonObject root, List<String> warnings, double fallback) {
        JsonElement value = root.get("intervalSeconds");
        if (value == null) {
            return fallback;
        }
        if (!isNumber(value)) {
            warnings.add("intervalSeconds must be a number; using " + fallback);
            return fallback;
        }
        double seconds = value.getAsDouble();
        if (Double.isNaN(seconds) || seconds < OneBlockConfig.MIN_INTERVAL_SECONDS
                || seconds > OneBlockConfig.MAX_INTERVAL_SECONDS) {
            warnings.add("intervalSeconds must be between " + OneBlockConfig.MIN_INTERVAL_SECONDS + " and "
                    + (long) OneBlockConfig.MAX_INTERVAL_SECONDS + "; using " + fallback);
            return fallback;
        }
        return seconds;
    }

    private static String readBlock(JsonObject root, List<String> warnings, String fallback) {
        JsonElement value = root.get("startingBlock");
        if (value == null) {
            return fallback;
        }
        Optional<String> id = isString(value) ? ItemIds.normalize(value.getAsString()) : Optional.empty();
        if (id.isEmpty()) {
            warnings.add("startingBlock must be a block id such as minecraft:grass_block; using " + fallback);
            return fallback;
        }
        return id.get();
    }

    private static List<String> readPatterns(JsonObject root, String key, List<String> warnings) {
        JsonElement value = root.get(key);
        if (value == null) {
            return List.of();
        }
        if (!value.isJsonArray()) {
            warnings.add(key + " must be a list of item ids; ignoring it");
            return List.of();
        }
        JsonArray array = value.getAsJsonArray();
        Set<String> result = new LinkedHashSet<>();
        for (JsonElement entry : array) {
            Optional<String> id = isString(entry) ? ItemIds.normalizePattern(entry.getAsString()) : Optional.empty();
            if (id.isEmpty()) {
                warnings.add(key + ": '" + entry + "' is not an item id and was ignored");
            } else {
                result.add(id.get());
            }
        }
        return List.copyOf(result);
    }

    private static boolean readBoolean(JsonObject root, String key, List<String> warnings, boolean fallback) {
        JsonElement value = root.get(key);
        if (value == null) {
            return fallback;
        }
        if (!value.isJsonPrimitive() || !value.getAsJsonPrimitive().isBoolean()) {
            warnings.add(key + " must be true or false; using " + fallback);
            return fallback;
        }
        return value.getAsBoolean();
    }

    private static int readBoost(JsonObject root, List<String> warnings, int fallback) {
        JsonElement value = root.get("portalBoostCycles");
        if (value == null) {
            return fallback;
        }
        if (!isNumber(value) || value.getAsDouble() != Math.rint(value.getAsDouble())) {
            warnings.add("portalBoostCycles must be a whole number; using " + fallback);
            return fallback;
        }
        double cycles = value.getAsDouble();
        if (cycles < 1 || cycles > OneBlockConfig.MAX_PORTAL_BOOST_CYCLES) {
            warnings.add("portalBoostCycles must be between 1 and " + OneBlockConfig.MAX_PORTAL_BOOST_CYCLES
                    + "; using " + fallback);
            return fallback;
        }
        return (int) cycles;
    }

    private static boolean isNumber(JsonElement element) {
        return element.isJsonPrimitive() && element.getAsJsonPrimitive().isNumber();
    }

    private static boolean isString(JsonElement element) {
        return element.isJsonPrimitive() && element.getAsJsonPrimitive().isString();
    }

    private static String firstLine(String message) {
        if (message == null) {
            return "unreadable";
        }
        int end = message.indexOf('\n');
        return end < 0 ? message : message.substring(0, end);
    }
}
