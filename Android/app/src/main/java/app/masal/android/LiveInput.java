package app.masal.android;

import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.media.audiofx.AcousticEchoCanceler;
import android.os.SystemClock;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.BooleanSupplier;

/** Owns the microphone, continuously passing 16 kHz input through the turn gate. */
final class LiveInput implements Runnable {
    interface Events extends DuplexGate.Listener {
        void ready(boolean aecActive);
        void failed();
    }

    private static final int RATE = 16_000, CHUNK = 320;
    private final AtomicBoolean keep = new AtomicBoolean(true);
    private final Events events;
    private final BooleanSupplier avatarPlaying;

    LiveInput(Events events, BooleanSupplier avatarPlaying) {
        this.events = events;
        this.avatarPlaying = avatarPlaying;
    }

    void stop() { keep.set(false); }

    @Override public void run() {
        AudioRecord recorder = null;
        AcousticEchoCanceler aec = null;
        try {
            if (!keep.get()) return;
            int min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            if (min < 1) throw new IllegalStateException();
            recorder = new AudioRecord(MediaRecorder.AudioSource.VOICE_COMMUNICATION, RATE,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(min, 4 * CHUNK));
            if (recorder.getState() != AudioRecord.STATE_INITIALIZED) throw new IllegalStateException();
            try {
                if (AcousticEchoCanceler.isAvailable()) {
                    aec = AcousticEchoCanceler.create(recorder.getAudioSessionId());
                    if (aec != null && aec.hasControl()) aec.setEnabled(true);
                }
            } catch (RuntimeException ignored) {
                if (aec != null) { aec.release(); aec = null; }
            }
            boolean hardwareAec = aec != null && aec.getEnabled();
            recorder.startRecording();
            if (recorder.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING) throw new IllegalStateException();
            events.ready(hardwareAec);
            DuplexGate gate = new DuplexGate(events, hardwareAec);
            short[] samples = new short[CHUNK];
            long began = SystemClock.elapsedRealtime();
            while (keep.get()) {
                int n = recorder.read(samples, 0, samples.length, AudioRecord.READ_NON_BLOCKING);
                if (n < 0) throw new IllegalStateException();
                if (n > 0 && SystemClock.elapsedRealtime() - began > 70) {
                    gate.accept(samples, n, avatarPlaying.getAsBoolean());
                } else if (n == 0) SystemClock.sleep(8);
            }
        } catch (RuntimeException e) {
            if (keep.get()) events.failed();
        } finally {
            if (recorder != null) {
                try {
                    if (recorder.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) recorder.stop();
                } catch (RuntimeException ignored) {}
                if (aec != null) aec.release();
                recorder.release();
            }
        }
    }
}
