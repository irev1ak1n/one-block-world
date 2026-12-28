package dev.oneblock.core.distribution;

/** Gives an item to a player, dropping it at their feet when the inventory has no room. */
public final class Handout {
    public enum Outcome { INSERTED, DROPPED, FAILED }

    public interface Recipient<I> {
        /** Tries to put the whole item into the inventory. */
        boolean tryInsert(I item);

        void dropAtFeet(I item);
    }

    private Handout() {
    }

    public static <I> Outcome give(Recipient<I> recipient, I item) {
        if (recipient.tryInsert(item)) {
            return Outcome.INSERTED;
        }
        recipient.dropAtFeet(item);
        return Outcome.DROPPED;
    }
}
