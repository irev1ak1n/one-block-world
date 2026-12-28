package dev.oneblock.core.command;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.arguments.DoubleArgumentType;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import dev.oneblock.core.config.OneBlockConfig;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.builder.RequiredArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.suggestion.SuggestionProvider;

import java.util.List;
import java.util.function.Supplier;

/**
 * Builds the /oneblock command. The source type and the item and player argument types come from the
 * platform, so the same tree runs in the game (vanilla argument types only) and in tests.
 */
public final class CommandTree<S> {
    /** Platform specifics. */
    public interface Platform<S> {
        /** True when the source is an operator. */
        boolean isOperator(S source);

        void reply(S source, Result result);

        ArgumentType<?> itemArgumentType();

        String readItem(CommandContext<S> context, String name) throws CommandSyntaxException;

        ArgumentType<?> playerArgumentType();

        Host.Player readPlayer(CommandContext<S> context, String name) throws CommandSyntaxException;
    }

    /** An action that may fail while reading its arguments. */
    private interface Action<S> {
        Result run(Controller controller, CommandContext<S> context) throws CommandSyntaxException;
    }

    private final Platform<S> platform;
    private final Supplier<Controller> controller;
    private final Supplier<Host> host;

    /** The suppliers return null until the server has finished starting. */
    public CommandTree(Platform<S> platform, Supplier<Controller> controller, Supplier<Host> host) {
        this.platform = platform;
        this.controller = controller;
        this.host = host;
    }

    public LiteralArgumentBuilder<S> build() {
        LiteralArgumentBuilder<S> root = literal("oneblock");
        root.then(run("start", (c, x) -> c.start()));
        root.then(run("stop", (c, x) -> c.stop()));
        root.then(run("status", (c, x) -> c.status()));
        root.then(run("reload", (c, x) -> c.reload()));

        SuggestionProvider<S> itemSuggestions = (context, builder) -> {
            String typed = builder.getRemainingLowerCase();
            Host current = host.get();
            for (String id : current == null ? List.<String>of() : current.poolSuggestions()) {
                if (id.startsWith(typed) || id.substring(id.indexOf(':') + 1).startsWith(typed)) {
                    builder.suggest(id);
                }
            }
            return builder.buildFuture();
        };
        RequiredArgumentBuilder<S, ?> item = RequiredArgumentBuilder.<S, Object>argument("item", cast(platform.itemArgumentType()))
                .suggests(itemSuggestions)
                .executes(execute((c, x) -> c.overwrite(platform.readItem(x, "item"), null)))
                .then(RequiredArgumentBuilder.<S, Object>argument("player", cast(platform.playerArgumentType()))
                        .executes(execute((c, x) -> c.overwrite(platform.readItem(x, "item"),
                                platform.readPlayer(x, "player")))));
        root.then(literal("overwrite").requires(platform::isOperator).then(item));

        root.then(literal("portalboost").requires(platform::isOperator)
                .executes(execute((c, x) -> c.portalBoost(null)))
                .then(RequiredArgumentBuilder.<S, Integer>argument("cycles",
                                IntegerArgumentType.integer(1, dev.oneblock.core.config.OneBlockConfig.MAX_PORTAL_BOOST_CYCLES))
                        .executes(execute((c, x) -> c.portalBoost(IntegerArgumentType.getInteger(x, "cycles"))))));

        root.then(literal("interval").requires(platform::isOperator)
                .executes(execute((c, x) -> c.status()))
                .then(RequiredArgumentBuilder.<S, Double>argument("seconds",
                                DoubleArgumentType.doubleArg(OneBlockConfig.MIN_INTERVAL_SECONDS, OneBlockConfig.MAX_INTERVAL_SECONDS))
                        .executes(execute((c, x) -> c.interval(DoubleArgumentType.getDouble(x, "seconds"))))));

        // The root itself also requires operator rights, so nothing below it is reachable without them.
        return root.requires(platform::isOperator);
    }

    @SuppressWarnings("unchecked")
    private static ArgumentType<Object> cast(ArgumentType<?> type) {
        return (ArgumentType<Object>) type;
    }

    private LiteralArgumentBuilder<S> literal(String name) {
        return LiteralArgumentBuilder.literal(name);
    }

    private LiteralArgumentBuilder<S> run(String name, Action<S> action) {
        return literal(name).requires(platform::isOperator).executes(execute(action));
    }

    private Command<S> execute(Action<S> action) {
        return context -> {
            Controller current = controller.get();
            Result result = current == null ? Result.fail("OneBlock is still starting.") : action.run(current, context);
            platform.reply(context.getSource(), result);
            return result.success() ? 1 : 0;
        };
    }
}
