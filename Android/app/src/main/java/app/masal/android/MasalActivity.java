package app.masal.android;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.content.res.AssetFileDescriptor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaPlayer;
import android.media.MediaRecorder;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import java.io.InputStream;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MasalActivity extends Activity {
    private enum Phase { IDLE, LISTENING, SPEAKING }
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Bitmap[] frames = new Bitmap[90];
    private volatile int take;
    private Phase phase = Phase.IDLE;
    private MediaPlayer player;
    private Face face;
    private boolean resumed;
    private boolean assetsReady;
    private final long clockStart = SystemClock.elapsedRealtime();

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        face = new Face();
        setContentView(face);
        worker.submit(() -> {
            boolean complete = true;
            for (int i = 0; i < frames.length; i++) {
                try (InputStream in = getAssets().open(String.format(Locale.US, "Reply/%03d.jpg", i))) {
                    frames[i] = BitmapFactory.decodeStream(in);
                    complete &= frames[i] != null;
                } catch (Exception e) {
                    Log.e("Masal", "Cannot load frame " + i, e);
                    complete = false;
                }
            }
            final boolean ready = complete;
            runOnUiThread(() -> { assetsReady = ready; face.invalidate(); });
        });
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) controller.hide(WindowInsets.Type.systemBars());
        } else {
            getWindow().getDecorView().setSystemUiVisibility(5894);
        }
        face.invalidate();
    }

    @Override protected void onPause() { resumed = false; reset(); super.onPause(); }
    @Override protected void onDestroy() { worker.shutdownNow(); super.onDestroy(); }

    private void tap() {
        if (!resumed || !assetsReady) return;
        if (phase == Phase.LISTENING) { play(); return; }
        if (phase == Phase.SPEAKING) { reset(); return; }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 9);
            return;
        }
        listen();
    }

    @Override public void onRequestPermissionsResult(int requestCode, String[] p, int[] result) {
        super.onRequestPermissionsResult(requestCode, p, result);
        if (requestCode == 9 && result.length > 0 && result[0] == PackageManager.PERMISSION_GRANTED) {
            face.post(() -> { if (resumed && phase == Phase.IDLE) listen(); });
        }
    }

    private void listen() {
        final int token = ++take;
        phase = Phase.LISTENING;
        face.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
        face.invalidate();
        worker.submit(() -> {
            AudioRecord recorder = null;
            boolean reply = false;
            try {
                int rate = 16000;
                int min = AudioRecord.getMinBufferSize(rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
                if (min < 1) throw new IllegalStateException("No supported input");
                recorder = new AudioRecord(MediaRecorder.AudioSource.MIC, rate, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, Math.max(min, 4096));
                if (token != take || Thread.currentThread().isInterrupted()) return;
                recorder.startRecording();
                short[] b = new short[1024];
                long start = SystemClock.elapsedRealtime();
                long onset = -1, last = -1;
                while (token == take && !Thread.currentThread().isInterrupted()) {
                    int count = recorder.read(b, 0, b.length);
                    if (count < 0) throw new IllegalStateException("Input interrupted");
                    long t = SystemClock.elapsedRealtime() - start;
                    if (count > 0 && t > 280) {
                        double power = 0;
                        for (int i = 0; i < count; i++) power += (double)b[i] * b[i];
                        double rms = Math.sqrt(power/count)/32768.;
                        if (rms > .0112) {
                            if (onset < 0) onset = t;
                            if (last >= 0 || t - onset >= 150) last = t;
                        } else onset = -1;
                    }
                    if (last >= 0 && t - last >= 850) { reply = true; break; }
                    if (t >= 9000) { reply = last >= 0; break; }
                }
            } catch (Exception e) {
                Log.w("Masal", "Microphone unavailable", e);
            } finally {
                if (recorder != null) {
                    if (recorder.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) recorder.stop();
                    recorder.release();
                }
            }
            final boolean heard = reply;
            runOnUiThread(() -> {
                if (token != take || !resumed || phase != Phase.LISTENING) return;
                if (heard) play(); else reset();
            });
        });
    }

    private void play() {
        final int token = ++take;
        phase = Phase.SPEAKING;
        face.invalidate();
        // Wait behind the microphone task so input is closed before playback.
        worker.submit(() -> runOnUiThread(() -> { if (resumed && token == take) startPlayer(); }));
    }

    private void startPlayer() {
        try (AssetFileDescriptor fd = getAssets().openFd("reply.wav")) {
            MediaPlayer p = new MediaPlayer();
            player = p;
            p.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build());
            p.setDataSource(fd.getFileDescriptor(), fd.getStartOffset(), fd.getLength());
            p.setOnPreparedListener(current -> { if (player == current && resumed) current.start(); });
            p.setOnCompletionListener(current -> { if (player == current) reset(); });
            p.setOnErrorListener((current, what, extra) -> { if (player == current) reset(); return true; });
            p.prepareAsync();
        } catch (Exception e) {
            Log.e("Masal", "Reply playback failed", e);
            reset();
        }
    }

    private void reset() {
        ++take;
        phase = Phase.IDLE;
        if (player != null) { player.release(); player = null; }
        if (face != null) face.invalidate();
    }

    private final class Face extends View {
        private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
        private final RectF dest = new RectF();
        Face() {
            super(MasalActivity.this);
            setContentDescription("Masal. Konuşmak için dokun.");
            setOnClickListener(v -> tap());
        }
        @Override protected void onDraw(Canvas c) {
            super.onDraw(c);
            c.drawColor(0xff000000);
            int i = 0;
            if (phase == Phase.SPEAKING && player != null) {
                try { if (player.isPlaying()) i = Math.min(89, player.getCurrentPosition()*30/1000); }
                catch (IllegalStateException ignored) {}
            } else if (phase != Phase.SPEAKING) {
                int t = (int)((SystemClock.elapsedRealtime()-clockStart)%4200);
                if (t >= 2000 && t < 2400) i = 72+(t-2000)*30/1000;
            }
            Bitmap b = assetsReady ? frames[i] : null;
            if (b != null) {
                float side = Math.min(getWidth(), getHeight())*(phase == Phase.LISTENING ? 1.035f : 1f);
                float x = (getWidth()-side)/2, y = (getHeight()-side)/2;
                dest.set(x,y,x+side,y+side);
                c.drawBitmap(b,null,dest,paint);
            }
            if (resumed && assetsReady) postInvalidateDelayed(1000/30);
        }
    }
}
