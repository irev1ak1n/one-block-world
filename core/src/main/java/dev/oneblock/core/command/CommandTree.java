package dev.oneblock.core.command;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.builder.RequiredArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.suggestion.SuggestionProvider;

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

    private final Platform<S> platform;
    private final Controller controller;
    private final Host host;

    public CommandTree(Platform<S> platform, Controller controller, Host host) {
        this.platform = platform;
        this.controller = controller;
        this.host = host;
    }

    public LiteralArgumentBuilder<S> build() {
        LiteralArgumentBuilder<S> root = literal("oneblock");
        root.then(run("start", controller::start));
        root.then(run("stop", controller::stop));
        root.then(run("status", controller::status));
        root.then(run("reload", controller::reload));

        SuggestionProvider<S> itemSuggestions = (context, builder) -> {
            String typed = builder.getRemainingLowerCase();
            for (String id : host.poolSuggestions()) {
                if (id.startsWith(typed) || id.substring(id.indexOf(':') + 1).startsWith(typed)) {
                    builder.suggest(id);
                }
            }
            return builder.buildFuture();
        };
        RequiredArgumentBuilder<S, ?> item = RequiredArgumentBuilder.<S, Object>argument("item", cast(platform.itemArgumentType()))
                .suggests(itemSuggestions)
                .executes(context -> reply(context.getSource(),
                        controller.overwrite(platform.readItem(context, "item"), null)))
                .then(RequiredArgumentBuilder.<S, Object>argument("player", cast(platform.playerArgumentType()))
                        .executes(context -> reply(context.getSource(), controller.overwrite(
                                platform.readItem(context, "item"), platform.readPlayer(context, "player")))));
        root.then(literal("overwrite").requires(platform::isOperator).then(item));

        root.then(literal("portalboost").requires(platform::isOperator)
                .executes(context -> reply(context.getSource(), controller.portalBoost(null)))
                .then(RequiredArgumentBuilder.<S, Integer>argument("cycles",
                                IntegerArgumentType.integer(1, dev.oneblock.core.config.OneBlockConfig.MAX_PORTAL_BOOST_CYCLES))
                        .executes(context -> reply(context.getSource(),
                                controller.portalBoost(IntegerArgumentType.getInteger(context, "cycles"))))));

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

    private LiteralArgumentBuilder<S> run(String name, java.util.function.Supplier<Result> action) {
        return literal(name).requires(platform::isOperator)
                .executes(context -> reply(context.getSource(), action.get()));
    }

    private int reply(S source, Result result) {
        platform.reply(source, result);
        return result.success() ? 1 : 0;
    }
}
