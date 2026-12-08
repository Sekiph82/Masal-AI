package app.masal.android;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Process 16 kHz PCM in ordered chunks after device echo cancellation.
 *  Always keep the leading consonant, including when Masal was speaking. */
final class DuplexGate {
    interface Listener {
        void began();
        void audioReady(byte[] wav);
        default void discarded() {}
    }
    private static final int RATE = 16000;
    private static final int RING = RATE / 4;
    private static final int ONSET = RATE * 140 / 1000;
    private static final int SILENCE = RATE * 680 / 1000;
    private static final int LIMIT = RATE * 19;
    private static final int MIN_TURN = RATE * 240 / 1000;
    private final byte[] preRoll = new byte[RING * 2];
    private final Listener listener;
    private final boolean echoCancellation;
    private final ByteArrayOutputStream take = new ByteArrayOutputStream();
    private int ringHead, ringCount, speechRun, silenceRun;
    private boolean active;
    DuplexGate(Listener listener, boolean echoCancellation) {
        this.listener = listener; this.echoCancellation = echoCancellation;
    }

    void accept(short[] samples, int count, boolean avatarPlaying) {
        if (count <= 0 || count > samples.length) return;
        long squared = 0;
        for (int i = 0; i < count; i++) squared += (long)samples[i] * samples[i];
        double rms = Math.sqrt((double)squared / count) / 32768.0;
        // Require a sustained, stronger signal during output, not a single click.
        boolean speech = rms >= (avatarPlaying ? (echoCancellation ? .020 : .048) : .012);
        if (!active) {
            for (int i = 0; i < count; i++) {
                int at = 2 * ringHead;
                preRoll[at] = (byte)samples[i];
                preRoll[at + 1] = (byte)(samples[i] >>> 8);
                ringHead = (ringHead + 1) % RING;
                ringCount = Math.min(RING, ringCount + 1);
            }
            speechRun = speech ? speechRun + count : 0;
            if (speechRun < ONSET) return;
            active = true;
            silenceRun = 0;
            int first = (ringHead - ringCount + RING) % RING;
            int consecutive = Math.min(ringCount, RING - first);
            take.write(preRoll, first * 2, consecutive * 2);
            take.write(preRoll, 0, (ringCount - consecutive) * 2);
            listener.began(); // The device should stop its current output now.
            return;
        }
        for (int i = 0; i < count; i++) {
            take.write(samples[i] & 255);
            take.write((samples[i] >>> 8) & 255);
        }
        silenceRun = speech ? 0 : silenceRun + count;
        if (silenceRun < SILENCE && take.size() / 2 < LIMIT) return;
        byte[] pcm = take.toByteArray();
        int trim = Math.max(0, silenceRun - RATE * 100 / 1000);
        int retained = Math.max(0, pcm.length - 2 * trim);
        reset();
        if (retained >= 2 * MIN_TURN) listener.audioReady(wav(pcm, retained));
        else listener.discarded();
    }

    void reset() {
        active = false;
        ringCount = 0;
        ringHead = 0;
        speechRun = 0;
        silenceRun = 0;
        take.reset();
    }

    private static byte[] wav(byte[] pcm, int length) {
        return ByteBuffer.allocate(44 + length).order(ByteOrder.LITTLE_ENDIAN)
            .putInt(0x46464952).putInt(36 + length).putInt(0x45564157)
            .putInt(0x20746D66).putInt(16).putShort((short)1).putShort((short)1)
            .putInt(RATE).putInt(RATE * 2).putShort((short)2).putShort((short)16)
            .putInt(0x61746164).putInt(length).put(pcm, 0, length).array();
    }
}
