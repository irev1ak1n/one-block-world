package dev.oneblock.core;

import dev.oneblock.core.config.OneBlockConfig;
import dev.oneblock.core.distribution.DistributionEngine;
import dev.oneblock.core.distribution.DistributionEngine.Delivery;
import dev.oneblock.core.distribution.DistributionEngine.Source;
import dev.oneblock.core.distribution.Handout;
import dev.oneblock.core.items.ItemPool;
import dev.oneblock.core.state.RuntimeState;
import dev.oneblock.core.state.StateStore;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class DistributionEngineTest {
    static final int INTERVAL = 300;
    static final UUID ALICE = new UUID(0, 1);
    static final UUID BOB = new UUID(0, 2);
    static final UUID CARL = new UUID(0, 3);

    static ItemPool pool() {
        return ItemPool.build(ItemPoolTest.REGISTRY, OneBlockConfig.defaults());
    }

    static DistributionEngine engine(RuntimeState state) {
        return new DistributionEngine(state, pool(), INTERVAL, new Random(1));
    }

    static List<Delivery> run(DistributionEngine engine, int ticks, List<UUID> online) {
        List<Delivery> all = new ArrayList<>();
        for (int i = 0; i < ticks; i++) {
            all.addAll(engine.tick(online));
        }
        return all;
    }

    @Test
    void doesNothingUntilStarted() {
        DistributionEngine engine = engine(new RuntimeState());
        assertTrue(run(engine, INTERVAL * 3, List.of(ALICE)).isEmpty());
    }

    @Test
    void deliversExactlyOncePerIntervalPerPlayer() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        assertTrue(run(engine, INTERVAL - 1, List.of(ALICE, BOB)).isEmpty(), "nothing before the interval has passed");
        assertEquals(2, engine.tick(List.of(ALICE, BOB)).size(), "both players on the interval tick");
        assertTrue(run(engine, INTERVAL - 1, List.of(ALICE, BOB)).isEmpty());
        assertEquals(2, engine.tick(List.of(ALICE, BOB)).size());
    }

    @Test
    void tenCyclesGiveTenItemsEach() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        List<Delivery> all = run(engine, INTERVAL * 10, List.of(ALICE, BOB, CARL));
        for (UUID player : List.of(ALICE, BOB, CARL)) {
            assertEquals(10, all.stream().filter(d -> d.player().equals(player)).count());
        }
    }

    @Test
    void playersGetIndependentItems() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        List<Delivery> all = run(engine, INTERVAL * 200, List.of(ALICE, BOB));
        List<String> alice = all.stream().filter(d -> d.player().equals(ALICE)).map(Delivery::item).toList();
        List<String> bob = all.stream().filter(d -> d.player().equals(BOB)).map(Delivery::item).toList();
        assertEquals(200, alice.size());
        assertNotEquals(alice, bob, "the two item sequences must differ");
        long same = 0;
        for (int i = 0; i < alice.size(); i++) {
            if (alice.get(i).equals(bob.get(i))) {
                same++;
            }
        }
        assertTrue(same < 60, "players should rarely get the same item in the same cycle, got " + same);
        assertTrue(all.stream().allMatch(d -> d.source() == Source.RANDOM));
    }

    @Test
    void intervalIsConfigurable() {
        DistributionEngine engine = new DistributionEngine(new RuntimeState(), pool(), 40, new Random(1));
        engine.start();
        assertEquals(1, run(engine, 40, List.of(ALICE)).size());
        assertEquals(3, run(engine, 120, List.of(ALICE)).size());
    }

    @Test
    void playersWhoJoinLaterTakePartInTheNextCycle() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        assertEquals(1, run(engine, INTERVAL, List.of(ALICE)).size());
        List<Delivery> second = run(engine, INTERVAL, List.of(ALICE, BOB));
        assertEquals(2, second.size());
        assertEquals(Set.of(ALICE, BOB), new HashSet<>(second.stream().map(Delivery::player).toList()));
    }

    @Test
    void missedCyclesAreNotMadeUpForOfflinePlayers() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        run(engine, INTERVAL * 5, List.of(ALICE));
        List<Delivery> after = run(engine, INTERVAL, List.of(ALICE, BOB));
        assertEquals(1, after.stream().filter(d -> d.player().equals(BOB)).count(), "one item, not six");
    }

    @Test
    void playersWhoLeaveStopReceiving() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        run(engine, INTERVAL, List.of(ALICE, BOB));
        List<Delivery> after = run(engine, INTERVAL, List.of(ALICE));
        assertEquals(1, after.size());
        assertEquals(ALICE, after.get(0).player());
    }

    @Test
    void cycleWithNobodyOnlineGivesNothingAndKeepsTheClock() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        assertTrue(run(engine, INTERVAL * 2, List.of()).isEmpty());
        assertEquals(1, run(engine, INTERVAL, List.of(ALICE)).size());
    }

    @Test
    void startTwiceDoesNotCreateASecondTimer() {
        DistributionEngine engine = engine(new RuntimeState());
        assertTrue(engine.start());
        run(engine, 100, List.of(ALICE));
        assertFalse(engine.start(), "second start is refused");
        assertEquals(INTERVAL - 100, engine.status().ticksRemaining(), "countdown was not reset");
        assertEquals(1, run(engine, INTERVAL, List.of(ALICE)).size(), "still one delivery per interval");
    }

    @Test
    void manyStartAndStopCallsKeepOneItemPerCycle() {
        DistributionEngine engine = engine(new RuntimeState());
        for (int i = 0; i < 20; i++) {
            engine.start();
            engine.start();
            engine.stop();
        }
        engine.start();
        assertEquals(5, run(engine, INTERVAL * 5, List.of(ALICE)).size());
    }

    @Test
    void stopPausesAndStartRestartsTheCountdown() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        run(engine, 100, List.of(ALICE));
        assertTrue(engine.stop());
        assertFalse(engine.stop());
        assertTrue(run(engine, INTERVAL * 3, List.of(ALICE)).isEmpty());
        engine.start();
        assertEquals(INTERVAL, engine.status().ticksRemaining());
        assertTrue(run(engine, INTERVAL - 1, List.of(ALICE)).isEmpty());
        assertEquals(1, engine.tick(List.of(ALICE)).size());
    }

    @Test
    void overrideReplacesOnlyTheTargetsNextItem() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.queueOverride(BOB, "minecraft:netherite_sword");
        List<Delivery> first = run(engine, INTERVAL, List.of(ALICE, BOB));
        Delivery bob = first.stream().filter(d -> d.player().equals(BOB)).findFirst().orElseThrow();
        Delivery alice = first.stream().filter(d -> d.player().equals(ALICE)).findFirst().orElseThrow();
        assertEquals("minecraft:netherite_sword", bob.item());
        assertEquals(Source.OVERRIDE, bob.source());
        assertEquals(Source.RANDOM, alice.source());

        List<Delivery> second = run(engine, INTERVAL, List.of(ALICE, BOB));
        assertTrue(second.stream().allMatch(d -> d.source() == Source.RANDOM), "an override is used once");
    }

    @Test
    void overridesQueueOnePerCycle() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.queueOverride(ALICE, "minecraft:diamond");
        engine.queueOverride(ALICE, "minecraft:stick");
        assertEquals("minecraft:diamond", run(engine, INTERVAL, List.of(ALICE)).get(0).item());
        assertEquals("minecraft:stick", run(engine, INTERVAL, List.of(ALICE)).get(0).item());
        assertEquals(Source.RANDOM, run(engine, INTERVAL, List.of(ALICE)).get(0).source());
    }

    @Test
    void overrideWaitsForAnOfflinePlayer() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.queueOverride(BOB, "minecraft:diamond");
        run(engine, INTERVAL * 2, List.of(ALICE));
        assertEquals(1, engine.status().pendingOverrides());
        List<Delivery> back = run(engine, INTERVAL, List.of(ALICE, BOB));
        assertEquals("minecraft:diamond",
                back.stream().filter(d -> d.player().equals(BOB)).findFirst().orElseThrow().item());
        assertEquals(0, engine.status().pendingOverrides());
    }

    @Test
    void portalBoostReplacesRandomItemsForTheRequestedCycles() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.setPortalBoost(3);
        for (int cycle = 0; cycle < 3; cycle++) {
            List<Delivery> boosted = run(engine, INTERVAL, List.of(ALICE, BOB));
            assertEquals(2, boosted.size());
            assertTrue(boosted.stream().allMatch(
                    d -> d.item().equals("minecraft:end_portal_frame") && d.source() == Source.PORTAL_BOOST));
        }
        assertEquals(0, engine.status().portalBoostRemaining());
        assertTrue(run(engine, INTERVAL, List.of(ALICE)).stream().allMatch(d -> d.source() == Source.RANDOM));
    }

    @Test
    void portalBoostIsNotUsedUpByEmptyCycles() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.setPortalBoost(2);
        run(engine, INTERVAL * 3, List.of());
        assertEquals(2, engine.status().portalBoostRemaining());
    }

    @Test
    void overrideBeatsPortalBoost() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.setPortalBoost(1);
        engine.queueOverride(ALICE, "minecraft:ender_eye");
        List<Delivery> cycle = run(engine, INTERVAL, List.of(ALICE, BOB));
        assertEquals("minecraft:ender_eye",
                cycle.stream().filter(d -> d.player().equals(ALICE)).findFirst().orElseThrow().item());
        assertEquals("minecraft:end_portal_frame",
                cycle.stream().filter(d -> d.player().equals(BOB)).findFirst().orElseThrow().item());
    }

    @Test
    void portalBoostIsNotUsedUpByACycleWhereEveryoneGotAnOverride() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.setPortalBoost(2);
        engine.queueOverride(ALICE, "minecraft:ender_eye");
        run(engine, INTERVAL, List.of(ALICE));
        assertEquals(2, engine.status().portalBoostRemaining());
    }

    @Test
    void emptyPoolDeliversNothingRandomButStillHonoursOverrides() {
        ItemPool empty = ItemPool.build(List.of(), OneBlockConfig.defaults());
        DistributionEngine engine = new DistributionEngine(new RuntimeState(), empty, INTERVAL, new Random(1));
        engine.start();
        assertTrue(run(engine, INTERVAL, List.of(ALICE)).isEmpty());
        engine.queueOverride(ALICE, "minecraft:stick");
        assertEquals(1, run(engine, INTERVAL, List.of(ALICE)).size());
    }

    @Test
    void reconfiguringShortensARunningCountdown() {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        engine.configure(pool(), 100);
        assertEquals(100, engine.status().ticksRemaining());
        engine.configure(pool(), 500);
        assertEquals(100, engine.status().ticksRemaining(), "a longer interval does not stretch the current wait");
    }

    @Test
    void stateSurvivesARestart(@TempDir Path dir) throws IOException {
        StateStore store = new StateStore(dir.resolve("state.json"));
        RuntimeState state = new RuntimeState();
        DistributionEngine engine = engine(state);
        engine.start();
        engine.queueOverride(ALICE, "minecraft:diamond");
        engine.setPortalBoost(4);
        run(engine, 120, List.of(ALICE));
        store.save(state);

        DistributionEngine restarted = engine(store.load());
        DistributionEngine.Status status = restarted.status();
        assertTrue(status.active());
        assertEquals(INTERVAL - 120, status.ticksRemaining());
        assertEquals(1, status.pendingOverrides());
        assertEquals(4, status.portalBoostRemaining());

        List<Delivery> next = run(restarted, INTERVAL - 120, List.of(ALICE));
        assertEquals(1, next.size());
        assertEquals("minecraft:diamond", next.get(0).item());
    }

    @Test
    void stoppedStateStaysStoppedAfterRestart(@TempDir Path dir) throws IOException {
        StateStore store = new StateStore(dir.resolve("state.json"));
        RuntimeState state = new RuntimeState();
        DistributionEngine engine = engine(state);
        engine.start();
        engine.stop();
        store.save(state);
        DistributionEngine restarted = engine(store.load());
        assertFalse(restarted.isActive());
        assertTrue(run(restarted, INTERVAL * 2, List.of(ALICE)).isEmpty());
    }

    @Test
    void restoredCountdownIsClampedToTheConfiguredInterval() {
        RuntimeState state = new RuntimeState();
        state.active = true;
        state.ticksRemaining = 10_000;
        assertEquals(INTERVAL, engine(state).status().ticksRemaining());
        RuntimeState zero = new RuntimeState();
        zero.active = true;
        assertEquals(INTERVAL, engine(zero).status().ticksRemaining());
    }

    @Test
    void dirtyFlagReportsChangesOnce() {
        DistributionEngine engine = engine(new RuntimeState());
        assertFalse(engine.consumeDirty());
        engine.start();
        assertTrue(engine.consumeDirty());
        assertFalse(engine.consumeDirty());
        run(engine, 5, List.of(ALICE));
        assertFalse(engine.consumeDirty(), "ordinary ticks do not need a save");
        run(engine, INTERVAL, List.of(ALICE));
        assertTrue(engine.consumeDirty());
    }

    @Test
    void concurrentCommandsAndTicksDoNotLoseOverrides() throws Exception {
        DistributionEngine engine = engine(new RuntimeState());
        engine.start();
        int threads = 4;
        int each = 250;
        CountDownLatch go = new CountDownLatch(1);
        AtomicInteger delivered = new AtomicInteger();
        List<Thread> workers = new ArrayList<>();
        for (int t = 0; t < threads; t++) {
            Thread worker = new Thread(() -> {
                try {
                    go.await();
                } catch (InterruptedException e) {
                    return;
                }
                for (int i = 0; i < each; i++) {
                    engine.queueOverride(ALICE, "minecraft:stick");
                }
            });
            workers.add(worker);
            worker.start();
        }
        Thread ticker = new Thread(() -> {
            try {
                go.await();
            } catch (InterruptedException e) {
                return;
            }
            for (int i = 0; i < INTERVAL * 400; i++) {
                for (Delivery d : engine.tick(List.of(ALICE))) {
                    if (d.source() == Source.OVERRIDE) {
                        delivered.incrementAndGet();
                    }
                }
            }
        });
        ticker.start();
        go.countDown();
        for (Thread worker : workers) {
            worker.join();
        }
        ticker.join();
        assertEquals(threads * each, delivered.get() + engine.status().pendingOverrides());
    }

    @Test
    void fullInventoryDropsTheItemInsteadOfLosingIt() {
        List<String> dropped = new ArrayList<>();
        Handout.Recipient<String> full = new Handout.Recipient<>() {
            public boolean tryInsert(String item) {
                return false;
            }

            public void dropAtFeet(String item) {
                dropped.add(item);
            }
        };
        assertEquals(Handout.Outcome.DROPPED, Handout.give(full, "minecraft:diamond"));
        assertEquals(List.of("minecraft:diamond"), dropped);

        List<String> inserted = new ArrayList<>();
        Handout.Recipient<String> roomy = new Handout.Recipient<>() {
            public boolean tryInsert(String item) {
                return inserted.add(item);
            }

            public void dropAtFeet(String item) {
                fail("must not drop when there is room");
            }
        };
        assertEquals(Handout.Outcome.INSERTED, Handout.give(roomy, "minecraft:stick"));
        assertEquals(List.of("minecraft:stick"), inserted);
    }
}
