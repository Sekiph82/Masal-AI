package app.masal.android;

import java.util.concurrent.atomic.AtomicLong;

/** Tickets tie replies, scheduled playback, and device actions to the current turn. */
final class ReplyGeneration {
    private final AtomicLong serial = new AtomicLong(0);
    long next() { return serial.incrementAndGet(); }
    void cancel() { serial.incrementAndGet(); }
    boolean owns(long ticket) { return serial.get() == ticket; }
}
