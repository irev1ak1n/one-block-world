package dev.oneblock.core.items;

import dev.oneblock.core.config.OneBlockConfig;

import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import java.util.random.RandomGenerator;

/** The items that can be handed out, built from every registered item and the configuration. */
public final class ItemPool {
    private final List<String> ids;
    private final List<String> unmatched;

    private ItemPool(List<String> ids, List<String> unmatched) {
        this.ids = ids;
        this.unmatched = unmatched;
    }

    /**
     * Pool = registered items, minus the fixed exclusions, restricted to the whitelist when one is set,
     * minus the blacklist.
     */
    public static ItemPool build(Iterable<String> registeredIds, OneBlockConfig config) {
        TreeSet<String> all = new TreeSet<>();
        for (String id : registeredIds) {
            all.add(id);
        }

        List<String> pool = new ArrayList<>();
        for (String id : all) {
            if (ItemExclusions.isExcluded(id)) {
                continue;
            }
            if (!config.whitelist().isEmpty() && !matchesAny(config.whitelist(), id)) {
                continue;
            }
            if (matchesAny(config.blacklist(), id)) {
                continue;
            }
            pool.add(id);
        }

        List<String> unmatched = new ArrayList<>();
        for (String entry : config.whitelist()) {
            if (all.stream().noneMatch(id -> ItemIds.matches(entry, id))) {
                unmatched.add("whitelist entry '" + entry + "' matches no item");
            }
        }
        for (String entry : config.blacklist()) {
            if (all.stream().noneMatch(id -> ItemIds.matches(entry, id))) {
                unmatched.add("blacklist entry '" + entry + "' matches no item");
            }
        }
        return new ItemPool(List.copyOf(pool), List.copyOf(unmatched));
    }

    private static boolean matchesAny(List<String> patterns, String id) {
        for (String pattern : patterns) {
            if (ItemIds.matches(pattern, id)) {
                return true;
            }
        }
        return false;
    }

    public int size() {
        return ids.size();
    }

    public boolean isEmpty() {
        return ids.isEmpty();
    }

    public boolean contains(String id) {
        return ids.contains(id);
    }

    public List<String> ids() {
        return ids;
    }

    /** Warnings about list entries that match nothing. */
    public List<String> unmatched() {
        return unmatched;
    }

    /** Uniformly random item. The pool must not be empty. */
    public String pick(RandomGenerator random) {
        return ids.get(random.nextInt(ids.size()));
    }
}
