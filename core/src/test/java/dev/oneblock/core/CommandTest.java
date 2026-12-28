package dev.oneblock.core;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.StringReader;
import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import dev.oneblock.core.command.CommandTree;
import dev.oneblock.core.command.Controller;
import dev.oneblock.core.command.Host;
import dev.oneblock.core.command.Result;
import dev.oneblock.core.config.OneBlockConfig;
import dev.oneblock.core.distribution.DistributionEngine;
import dev.oneblock.core.items.ItemPool;
import dev.oneblock.core.state.RuntimeState;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class CommandTest {
    static final class Source {
        final boolean operator;
        final List<String> output = new ArrayList<>();
        final List<Boolean> successes = new ArrayList<>();

        Source(boolean operator) {
            this.operator = operator;
        }
    }

    static final class FakeHost implements Host {
        final List<Player> online = new ArrayList<>();
        int teleports;
        int reloads;
        boolean reloadApplies = true;

        public List<Player> onlinePlayers() {
            return online;
        }

        public boolean isKnownItem(String id) {
            return ItemPoolTest.REGISTRY.contains(id) && !id.equals("minecraft:air");
        }

        public int teleportAllToStart() {
            teleports++;
            return online.size();
        }

        public ReloadResult reloadConfig() {
            reloads++;
            return new ReloadResult(reloadApplies, List.of("note"));
        }

        final List<Double> intervals = new ArrayList<>();

        public ReloadResult setInterval(double seconds) {
            intervals.add(seconds);
            return new ReloadResult(reloadApplies, List.of("note"));
        }

        public List<String> poolSuggestions() {
            return List.of("minecraft:diamond", "minecraft:stick");
        }
    }

    static final ArgumentType<String> ID_TYPE = new ArgumentType<>() {
        public String parse(StringReader reader) {
            int start = reader.getCursor();
            while (reader.canRead() && reader.peek() != ' ') {
                reader.skip();
            }
            return reader.getString().substring(start, reader.getCursor());
        }
    };

    CommandDispatcher<Source> dispatcher;
    FakeHost host;
    DistributionEngine engine;
    final Host.Player alice = new Host.Player(new UUID(0, 1), "Alice");
    final Host.Player bob = new Host.Player(new UUID(0, 2), "Bob");

    @BeforeEach
    void setUp() {
        host = new FakeHost();
        OneBlockConfig config = OneBlockConfig.defaults();
        engine = new DistributionEngine(new RuntimeState(), ItemPool.build(ItemPoolTest.REGISTRY, config), 300,
                new Random(3));
        Controller controller = new Controller(engine, host, () -> config, new Random(3));
        CommandTree.Platform<Source> platform = new CommandTree.Platform<>() {
            public boolean isOperator(Source source) {
                return source.operator;
            }

            public void reply(Source source, Result result) {
                source.output.addAll(result.lines());
                source.successes.add(result.success());
            }

            public ArgumentType<?> itemArgumentType() {
                return ID_TYPE;
            }

            public String readItem(CommandContext<Source> context, String name) {
                return context.getArgument(name, String.class);
            }

            public ArgumentType<?> playerArgumentType() {
                return StringArgumentType.word();
            }

            public Host.Player readPlayer(CommandContext<Source> context, String name) throws CommandSyntaxException {
                String wanted = context.getArgument(name, String.class);
                return host.online.stream().filter(p -> p.name().equalsIgnoreCase(wanted)).findFirst()
                        .orElseThrow(() -> new SimpleCommandExceptionType(
                                () -> "Player " + wanted + " is not online").create());
            }
        };
        dispatcher = new CommandDispatcher<>();
        dispatcher.register(new CommandTree<>(platform, () -> controller, () -> host).build());
        host.online.add(alice);
        host.online.add(bob);
    }

    Source op(String command) throws CommandSyntaxException {
        Source source = new Source(true);
        dispatcher.execute(command, source);
        return source;
    }

    @Test
    void nonOperatorsCannotUseAnySubcommand() {
        for (String command : List.of("oneblock start", "oneblock stop", "oneblock status", "oneblock reload",
                "oneblock overwrite diamond", "oneblock portalboost", "oneblock portalboost 3", "oneblock interval",
                "oneblock interval 5")) {
            Source nobody = new Source(false);
            assertThrows(CommandSyntaxException.class, () -> dispatcher.execute(command, nobody), command);
            assertTrue(nobody.output.isEmpty(), command);
        }
        assertEquals(0, host.teleports);
        assertEquals(0, host.reloads);
        assertFalse(engine.isActive());
        assertEquals(0, engine.status().pendingOverrides());
        assertFalse(dispatcher.getRoot().getChild("oneblock").canUse(new Source(false)));
        assertTrue(dispatcher.getRoot().getChild("oneblock").canUse(new Source(true)));
    }

    @Test
    void nonOperatorsGetNoSuggestions() throws Exception {
        var parse = dispatcher.parse("oneblock ", new Source(false));
        assertTrue(dispatcher.getCompletionSuggestions(parse).get().isEmpty());
        var opParse = dispatcher.parse("oneblock ", new Source(true));
        assertEquals(7, dispatcher.getCompletionSuggestions(opParse).get().getList().size());
    }

    @Test
    void intervalPassesTheValueToTheHost() throws Exception {
        Source out = op("oneblock interval 7.5");
        assertEquals(List.of(7.5), host.intervals);
        assertTrue(out.successes.get(0));
        assertTrue(out.output.stream().anyMatch(line -> line.contains("7.50 s")));
    }

    @Test
    void intervalOutsideTheAllowedRangeIsRejected() {
        for (String command : List.of("oneblock interval 0.1", "oneblock interval 0", "oneblock interval -3",
                "oneblock interval 90000", "oneblock interval abc")) {
            assertThrows(CommandSyntaxException.class, () -> op(command), command);
        }
        assertTrue(host.intervals.isEmpty());
    }

    @Test
    void intervalFailureIsReportedAsFailure() throws Exception {
        host.reloadApplies = false;
        Source out = op("oneblock interval 20");
        assertFalse(out.successes.get(0));
        assertTrue(out.output.stream().anyMatch(line -> line.contains("Interval not changed")));
    }

    @Test
    void intervalWithoutValueShowsTheCurrentOne() throws Exception {
        Source out = op("oneblock interval");
        assertTrue(out.output.stream().anyMatch(line -> line.startsWith("Interval: 15 s")));
        assertTrue(host.intervals.isEmpty());
    }

    @Test
    void startTeleportsAndStartsDistribution() throws Exception {
        Source out = op("oneblock start");
        assertTrue(engine.isActive());
        assertEquals(1, host.teleports);
        assertTrue(out.successes.get(0));
        assertTrue(out.output.get(0).contains("2 player"));
    }

    @Test
    void startWithNobodyOnlineStillStarts() throws Exception {
        host.online.clear();
        Source out = op("oneblock start");
        assertTrue(engine.isActive());
        assertTrue(out.output.get(0).contains("No players"));
    }

    @Test
    void startWhenRunningChangesNothing() throws Exception {
        op("oneblock start");
        engine.tick(List.of(alice.id()));
        int remaining = engine.status().ticksRemaining();
        Source out = op("oneblock start");
        assertFalse(out.successes.get(0));
        assertEquals(1, host.teleports, "no second teleport");
        assertEquals(remaining, engine.status().ticksRemaining());
    }

    @Test
    void stopPausesAndReportsWhenAlreadyStopped() throws Exception {
        op("oneblock start");
        assertTrue(op("oneblock stop").successes.get(0));
        assertFalse(engine.isActive());
        assertFalse(op("oneblock stop").successes.get(0));
    }

    @Test
    void statusShowsRunningStateItemPoolIntervalAndCountdown() throws Exception {
        String stopped = String.join("\n", op("oneblock status").output);
        assertTrue(stopped.contains("stopped"), stopped);
        assertTrue(stopped.contains("Item pool: " + engine.status().poolSize() + " items"), stopped);
        assertTrue(stopped.contains("Interval: 15 s"), stopped);

        op("oneblock start");
        for (int i = 0; i < 100; i++) {
            engine.tick(List.of());
        }
        String running = String.join("\n", op("oneblock status").output);
        assertTrue(running.contains("running"), running);
        assertTrue(running.contains("Next distribution: in 10 s"), running);
    }

    @Test
    void statusMentionsPendingOverridesAndBoost() throws Exception {
        op("oneblock overwrite diamond Alice");
        op("oneblock portalboost 2");
        String text = String.join("\n", op("oneblock status").output);
        assertTrue(text.contains("Pending overrides: 1"), text);
        assertTrue(text.contains("Portal boost: 2"), text);
    }

    @Test
    void overwriteQueuesForTheNamedPlayer() throws Exception {
        op("oneblock overwrite minecraft:diamond Bob");
        engine.start();
        List<DistributionEngine.Delivery> cycle = new ArrayList<>();
        for (int i = 0; i < 300; i++) {
            cycle.addAll(engine.tick(List.of(alice.id(), bob.id())));
        }
        assertEquals("minecraft:diamond",
                cycle.stream().filter(d -> d.player().equals(bob.id())).findFirst().orElseThrow().item());
        assertNotEquals(DistributionEngine.Source.OVERRIDE,
                cycle.stream().filter(d -> d.player().equals(alice.id())).findFirst().orElseThrow().source());
    }

    @Test
    void overwriteWithoutPlayerPicksAnOnlinePlayer() throws Exception {
        Source out = op("oneblock overwrite stick");
        assertTrue(out.successes.get(0));
        assertEquals(1, engine.status().pendingOverrides());
        assertTrue(out.output.get(0).startsWith("Alice") || out.output.get(0).startsWith("Bob"));
    }

    @Test
    void overwriteWithNobodyOnlineFails() throws Exception {
        host.online.clear();
        Source out = op("oneblock overwrite stick");
        assertFalse(out.successes.get(0));
        assertTrue(out.output.get(0).contains("No players"));
        assertEquals(0, engine.status().pendingOverrides());
    }

    @Test
    void overwriteRejectsUnknownItemsAndPlayers() throws Exception {
        Source unknown = op("oneblock overwrite minecraft:not_an_item");
        assertFalse(unknown.successes.get(0));
        assertTrue(unknown.output.get(0).contains("Unknown item"));
        assertFalse(op("oneblock overwrite air").successes.get(0));
        assertFalse(op("oneblock overwrite bad!id").successes.get(0));
        assertThrows(CommandSyntaxException.class, () -> op("oneblock overwrite stick Nobody"));
        assertThrows(CommandSyntaxException.class, () -> op("oneblock overwrite"));
        assertEquals(0, engine.status().pendingOverrides());
    }

    @Test
    void overwriteMayGiveItemsTheRandomPoolExcludes() throws Exception {
        assertTrue(op("oneblock overwrite command_block Alice").successes.get(0));
        assertEquals(1, engine.status().pendingOverrides());
    }

    @Test
    void portalBoostDefaultsToTheConfiguredCycles() throws Exception {
        assertTrue(op("oneblock portalboost").successes.get(0));
        assertEquals(5, engine.status().portalBoostRemaining());
    }

    @Test
    void portalBoostTakesACycleCount() throws Exception {
        op("oneblock portalboost 12");
        assertEquals(12, engine.status().portalBoostRemaining());
        op("oneblock portalboost 1000");
        assertEquals(1000, engine.status().portalBoostRemaining());
    }

    @Test
    void portalBoostValidatesTheCount() {
        for (String bad : List.of("0", "-1", "1001", "abc", "2.5")) {
            assertThrows(CommandSyntaxException.class, () -> op("oneblock portalboost " + bad), bad);
        }
        assertEquals(0, engine.status().portalBoostRemaining());
    }

    @Test
    void reloadReportsTheOutcome() throws Exception {
        Source ok = op("oneblock reload");
        assertEquals(1, host.reloads);
        assertTrue(ok.successes.get(0));
        assertEquals("note", ok.output.get(0));
        host.reloadApplies = false;
        assertFalse(op("oneblock reload").successes.get(0));
    }

    @Test
    void unknownSubcommandsAndExtraArgumentsAreRejected() {
        assertThrows(CommandSyntaxException.class, () -> op("oneblock"));
        assertThrows(CommandSyntaxException.class, () -> op("oneblock explode"));
        assertThrows(CommandSyntaxException.class, () -> op("oneblock start now"));
    }

    @Test
    void itemSuggestionsComeFromThePool() throws Exception {
        var parse = dispatcher.parse("oneblock overwrite dia", new Source(true));
        var suggestions = dispatcher.getCompletionSuggestions(parse).get().getList();
        assertEquals(1, suggestions.size());
        assertEquals("minecraft:diamond", suggestions.get(0).getText());
    }
}
