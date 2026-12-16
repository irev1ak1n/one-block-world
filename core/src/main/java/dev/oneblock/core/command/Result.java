package dev.oneblock.core.command;

import java.util.List;

/** Text for the operator and whether the action worked. */
public record Result(boolean success, List<String> lines) {
    public static Result ok(String... lines) {
        return new Result(true, List.of(lines));
    }

    public static Result ok(List<String> lines) {
        return new Result(true, List.copyOf(lines));
    }

    public static Result fail(String line) {
        return new Result(false, List.of(line));
    }
}
