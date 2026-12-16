package dev.oneblock.mod;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import dev.oneblock.core.command.CommandTree;
import dev.oneblock.core.command.Host;
import dev.oneblock.core.command.Result;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.commands.arguments.IdentifierArgument;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.permissions.Permissions;

/** Connects the command tree to vanilla command sources. Only vanilla argument types are used, so vanilla clients understand the tree. */
final class FabricPlatform implements CommandTree.Platform<CommandSourceStack> {
    @Override
    public boolean isOperator(CommandSourceStack source) {
        return source.permissions().hasPermission(Permissions.COMMANDS_GAMEMASTER);
    }

    @Override
    public void reply(CommandSourceStack source, Result result) {
        for (String line : result.lines()) {
            if (result.success()) {
                source.sendSuccess(() -> Component.literal(line), true);
            } else {
                source.sendFailure(Component.literal(line));
            }
        }
    }

    @Override
    public ArgumentType<?> itemArgumentType() {
        return IdentifierArgument.id();
    }

    @Override
    public String readItem(CommandContext<CommandSourceStack> context, String name) {
        return IdentifierArgument.getId(context, name).toString();
    }

    @Override
    public ArgumentType<?> playerArgumentType() {
        return EntityArgument.player();
    }

    @Override
    public Host.Player readPlayer(CommandContext<CommandSourceStack> context, String name) throws CommandSyntaxException {
        ServerPlayer player = EntityArgument.getPlayer(context, name);
        return new Host.Player(player.getUUID(), player.getGameProfile().name());
    }
}
