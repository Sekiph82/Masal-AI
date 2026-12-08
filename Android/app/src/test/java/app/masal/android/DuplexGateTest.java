package app.masal.android;

import org.junit.Test;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import static org.junit.Assert.*;

public final class DuplexGateTest {
    private static final int BLOCK = 320;
    private static final class Output implements DuplexGate.Listener {
        byte[] audio;
        int starts;
        @Override public void began() { starts++; }
        @Override public void audioReady(byte[] wav) { audio = wav; }
    }

    private void samples(DuplexGate gate, int frames, short level, boolean playback) {
        short[] b = new short[BLOCK];
        Arrays.fill(b, level);
        for (int i = 0; i < frames; i++) gate.accept(b, b.length, playback);
    }

    @Test public void sustainedSpeechInterruptsAndKeepsTheFirstConsonant() {
        Output out = new Output();
        DuplexGate gate = new DuplexGate(out, true);
        samples(gate, 4, (short)0, true);
        samples(gate, 6, (short)2200, true);
        assertEquals(0, out.starts);
        samples(gate, 1, (short)2200, true);
        assertEquals(1, out.starts);
        samples(gate, 7, (short)2200, false);
        samples(gate, 34, (short)0, false);
        assertNotNull(out.audio);
        ByteBuffer f = ByteBuffer.wrap(out.audio).order(ByteOrder.LITTLE_ENDIAN);
        assertEquals(0x46464952, f.getInt());
        assertEquals(out.audio.length - 8, f.getInt());
        assertEquals(0x45564157, f.getInt());
        assertEquals(1, f.getShort(22));
        assertEquals(16_000, f.getInt(24));
        assertEquals(16, f.getShort(34));
        assertEquals(out.audio.length - 44, f.getInt(40));
        assertEquals(0, f.getShort(44));
        assertEquals(2200, f.getShort(44 + 4 * BLOCK * 2));
        assertEquals(1, out.starts);
    }

    @Test public void unprocessedOutputUsesAHigherInterruptionThreshold() {
        Output unprocessed = new Output();
        samples(new DuplexGate(unprocessed, false), 15, (short)1000, true);
        assertEquals(0, unprocessed.starts);
        Output processed = new Output();
        samples(new DuplexGate(processed, true), 15, (short)1000, true);
        assertEquals(1, processed.starts);
    }

    @Test public void backgroundCancellationInvalidatesPreviouslyApprovedTickets() {
        ReplyGeneration tickets = new ReplyGeneration();
        long greeting = tickets.next();
        long speech = tickets.next();
        assertFalse(tickets.owns(greeting));
        assertTrue(tickets.owns(speech));
        tickets.cancel();
        assertFalse(tickets.owns(speech));
    }
}
