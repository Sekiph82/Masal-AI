package app.masal.android;

import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.SurfaceTexture;
import android.media.MediaPlayer;
import android.view.Gravity;
import android.view.Surface;
import android.view.TextureView;
import android.view.View;
import android.widget.FrameLayout;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** Avatar: full-frame V6 clips with their own sound; the V6 neutral photo while speaking. */
final class FaceDisplay extends FrameLayout {
    private final TextureView motion;
    private final Portrait portrait;
    private Surface surface;
    private MediaPlayer animation;
    private String clip;
    private boolean enabled;
    private boolean idle;
    private boolean clipLoops;
    private Runnable afterClip;
    private volatile boolean audible;
    private final IdleGestures idleGestures = new IdleGestures();
    private long clipTicket;
    private static final String SET = "Expressions/V6/";
    private static final float ASPECT = 720f / 1280f;
    private List<Cue> cues = new ArrayList<>();
    private MediaPlayer speech;
    private String expression = "neutral";
    /** Server-rendered DH_live talking face (silent), kept in step with the reply audio. */
    private MediaPlayer talking;
    private boolean talkingStarted;
    private long talkingSeekAt;

    FaceDisplay(Context context) {
        super(context);
        setBackgroundColor(Color.BLACK);
        motion = new TextureView(context);
        portrait = new Portrait(context);
        addView(motion, new LayoutParams(1, 1, Gravity.CENTER));
        addView(portrait, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));
        motion.setAlpha(0f);
        motion.setSurfaceTextureListener(new TextureView.SurfaceTextureListener() {
            @Override public void onSurfaceTextureAvailable(SurfaceTexture t, int w, int h) {
                surface = new Surface(t); startMotion();
            }
            @Override public void onSurfaceTextureSizeChanged(SurfaceTexture t, int w, int h) {}
            @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture t) {
                stopTalking();
                stopMotion();
                if (surface != null) { surface.release(); surface = null; }
                return true;
            }
            @Override public void onSurfaceTextureUpdated(SurfaceTexture t) { syncTalking(); }
        });
        setContentDescription("Masal. Ayarlar için uzun bas.");
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        super.onSizeChanged(w, h, ow, oh);
        RectF f = fit(w, h);
        if (f.width() > 0) motion.setLayoutParams(new LayoutParams(Math.round(f.width()), Math.round(f.height()), Gravity.CENTER));
    }

    /** The whole 9:16 frame (face and T-shirt print) fitted inside the view. */
    private static RectF fit(float w, float h) {
        float fw = Math.min(w, h * ASPECT), fh = fw / ASPECT;
        return new RectF((w - fw) * .5f, (h - fh) * .5f, (w + fw) * .5f, (h + fh) * .5f);
    }

    /** True while a reply clip plays its own sound, so the microphone gate treats it like speech. */
    boolean audible() { return audible; }

    void setActive(boolean value) {
        enabled = value;
        if (value) startMotion();
        else { cancelIdle(); stopMotion(); }
    }

    /** "listening" starts the idle chain; null shows the neutral photo; any other id plays once. */
    void showMotion(String id) { showMotion(id, null); }

    void showMotion(String id, Runnable done) {
        if ("listening".equals(id)) {
            if (!idle) { idle = true; afterClip = null; setClip(idleGestures.next(), false); }
            return;
        }
        idle = false;
        afterClip = done;
        setClip(id, false);
    }

    void showWaiting(boolean greeting) {
        idle = false;
        afterClip = null;
        // The opening has no clip of its own: hold the neutral photo until the greeting plays.
        setClip(greeting ? null : "thinking", !greeting);
    }

    private void cancelIdle() {
        idle = false;
        afterClip = null;
    }

    /** Each clip plays to its natural end; idle picks the next one at random, with no timers. */
    private void clipEnded() {
        audible = false;
        if (idle && enabled) {
            clip = null;
            setClip(idleGestures.next(), false);
            return;
        }
        Runnable done = afterClip;
        afterClip = null;
        clip = null;
        stopMotion();
        portrait.invalidate();
        if (done != null) done.run();
    }

    private void setClip(String id, boolean loop) {
        if ((id == null ? clip != null : !id.equals(clip)) || clipLoops != loop) {
            clip = id;
            clipLoops = loop;
            startMotion();
        }
        portrait.invalidate();
    }

    void startSpeech(MediaPlayer player, VoiceTransport.Reply reply) {
        cancelIdle();
        stopMotion();
        this.speech = player;
        this.expression = reply.expression;
        ArrayList<Cue> parsed = new ArrayList<>();
        JSONArray src = reply.visemes;
        if (src != null) for (int i = 0; i < Math.min(src.length(), 1600); i++) {
            JSONObject item = src.optJSONObject(i);
            if (item == null) continue;
            double a = item.optDouble("start");
            double b = item.optDouble("end");
            if (Double.isFinite(a) && Double.isFinite(b) && a >= 0 && b > a && b < 100) {
                parsed.add(new Cue(a, b, item.optDouble("amount", 1), item.optString("shape")));
            }
        }
        parsed.sort(Comparator.comparingDouble(c -> c.start));
        cues = parsed;
        portrait.invalidate();
        if (reply.faceVideo != null) startTalking(reply.faceVideo);
    }

    /** Plays the talking-face MP4 over the photo; the photo's lip warp shows until its first frame. */
    private void startTalking(byte[] video) {
        stopTalking();
        if (surface == null) return;
        try {
            java.io.File file = new java.io.File(getContext().getCacheDir(), "speech-face.mp4");
            try (java.io.FileOutputStream out = new java.io.FileOutputStream(file)) { out.write(video); }
            MediaPlayer p = new MediaPlayer();
            talking = p;
            talkingStarted = false;
            p.setSurface(surface);
            p.setVolume(0f, 0f); // the reply audio is played by the voice player
            p.setDataSource(file.getAbsolutePath());
            p.setOnPreparedListener(current -> {
                if (talking != current || speech == null) return;
                current.seekTo(speech.getCurrentPosition(), MediaPlayer.SEEK_CLOSEST);
                current.start();
                talkingStarted = true;
                talkingSeekAt = android.os.SystemClock.uptimeMillis();
            });
            p.setOnInfoListener((current, what, extra) -> {
                if (what == MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START && talking == current) motion.setAlpha(1f);
                return false;
            });
            // The video ends with the audio; hold its last frame until the reply finishes.
            p.setOnErrorListener((current, what, extra) -> {
                if (talking == current) { stopTalking(); portrait.invalidate(); }
                return true;
            });
            p.prepareAsync();
        } catch (Exception e) {
            stopTalking();
        }
    }

    /** Runs on every new video frame: re-align the face to the voice if they drift apart. */
    private void syncTalking() {
        MediaPlayer p = talking, voice = speech;
        long now = android.os.SystemClock.uptimeMillis();
        if (p == null || voice == null || !talkingStarted || now - talkingSeekAt < 500) return;
        try {
            int drift = p.getCurrentPosition() - voice.getCurrentPosition();
            if (p.isPlaying() && Math.abs(drift) > 120) {
                talkingSeekAt = now;
                p.seekTo(voice.getCurrentPosition(), MediaPlayer.SEEK_CLOSEST);
            }
        } catch (IllegalStateException ignored) { }
    }

    private void stopTalking() {
        talkingStarted = false;
        if (talking != null) {
            MediaPlayer p = talking;
            talking = null;
            p.release();
            motion.setAlpha(0f);
        }
    }

    void stopSpeech() {
        stopTalking();
        speech = null;
        cues.clear();
        portrait.invalidate();
    }

    void release() {
        setActive(false);
        if (surface != null) { surface.release(); surface = null; }
    }

    private void stopMotion() {
        clipTicket++;
        audible = false;
        motion.setAlpha(0f);
        if (animation != null) {
            animation.release();
            animation = null;
        }
    }

    private void startMotion() {
        stopMotion();
        if (!enabled || clip == null || speech != null || surface == null) return;
        String id = clip;
        long ticket = clipTicket;
        try (AssetFileDescriptor fd = getContext().getAssets().openFd(SET + id + ".mp4")) {
            MediaPlayer p = new MediaPlayer();
            animation = p;
            p.setSurface(surface);
            p.setAudioAttributes(new android.media.AudioAttributes.Builder()
                    .setUsage(android.media.AudioAttributes.USAGE_VOICE_COMMUNICATION)
                    .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SPEECH).build());
            p.setLooping(clipLoops);
            // Idle clips are near-silent; reply clips (laugh, yawn...) raise the microphone gate.
            audible = !idle;
            p.setOnCompletionListener(current -> {
                if (ticket == clipTicket && animation == current) clipEnded();
            });
            p.setDataSource(fd.getFileDescriptor(), fd.getStartOffset(), fd.getLength());
            p.setOnPreparedListener(current -> {
                if (ticket != clipTicket || animation != current) return;
                current.start();
            });
            p.setOnInfoListener((current, what, extra) -> {
                if (what == MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START && ticket == clipTicket
                        && animation == current) {
                    motion.setAlpha(1f);
                    portrait.invalidate();
                }
                return false;
            });
            p.setOnErrorListener((current, what, extra) -> {
                if (animation == current) { stopMotion(); portrait.invalidate(); }
                return true;
            });
            p.prepareAsync();
        } catch (Exception e) {
            stopMotion();
        }
    }

    static String expressionClip(String e) {
        switch (e) {
            case "smile": return "smile";
            case "joy": return "joy";
            case "surprise": return "surprise";
            case "shy": return "shy";
            case "sleepy": return "sleepy";
            default: return null; // concern, sad, serious, neutral: the calm neutral photo
        }
    }

    private static final class Cue {
        final double start, end, amount;
        final String shape;
        Cue(double start, double end, double strength, String shape) {
            this.start = start;
            this.end = end;
            this.shape = shape;
            this.amount = Double.isFinite(strength) ? Math.max(0, Math.min(1, strength)) : 1;
        }
    }

    private float[] mouth(double t) {
        int n = cues.size(), lo = 0, hi = n;
        while (lo < hi) {
            int m = (lo + hi) >>> 1;
            if (cues.get(m).start <= t) lo = m + 1; else hi = m;
        }
        Cue c = lo > 0 ? cues.get(lo - 1) : null;
        if (c == null || t >= c.end || closed(c.shape)) {
            return new float[]{0, 1};
        }
        float openness;
        float width = 1;
        switch (c.shape.toUpperCase(java.util.Locale.ROOT)) {
            case "AA": case "AH": case "A": openness = .96f; break;
            case "OH": case "OW": case "O": case "OU": openness = .71f; width = .70f; break;
            case "U": case "UW": case "W": case "UU": case "UO": openness = .49f; width = .73f; break;
            case "EE": case "EH": case "E": openness = .64f; width = 1.10f; break;
            case "II": case "IY": case "I": case "IH": openness = .34f; width = 1.10f; break;
            case "FV": case "F": case "V": openness = .23f; width = 1.08f; break;
            case "SZ": case "S": case "Z": case "CH": case "SH": case "JH": openness = .35f; break;
            case "TD": openness = .31f; width = 1.10f; break;
            case "KG": openness = .45f; break;
            case "L": openness = .37f; break;
            case "H": openness = .54f; break;
            default: openness = .40f;
        }
        double ramp = Math.max(.009, Math.min(.032, (c.end - c.start) * .30));
        double attack = Math.min((t - c.start) / ramp, 1);
        double release = Math.min((c.end - t) / ramp, 1);
        // Bridge consecutive open shapes; keep explicit lip seals exactly closed.
        if (lo >= 2 && joins(cues.get(lo - 2), c)) attack = .58 + .42 * attack;
        if (lo < n && joins(c, cues.get(lo))) release = .58 + .42 * release;
        float q = (float) (openness * c.amount * Math.max(0, Math.min(attack, release)));
        return new float[]{q, width};
    }

    private static boolean joins(Cue a, Cue b) {
        return b.start - a.end < .019
            && !closed(a.shape) && !closed(b.shape);
    }

    private static boolean closed(String shape) {
        switch (shape.toUpperCase(java.util.Locale.ROOT)) {
            case "MBP": case "REST": case "SIL": case "SP": case "SILENCE": return true;
            default: return false;
        }
    }

    private final class Portrait extends View {
        private static final int GRID = 36, ROWS = 64;
        private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);
        private final Paint cavityPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path cavity = new Path();
        private final RectF rect = new RectF();
        private final float[] nodes = new float[(GRID + 1) * (ROWS + 1) * 2];
        private Bitmap base;
        Portrait(Context context) {
            super(context);
            try (InputStream in = getContext().getAssets().open(SET + "neutral.jpg")) {
                base = BitmapFactory.decodeStream(in);
            } catch (Exception ignored) {}
        }
        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            if (base == null || motion.getAlpha() > .95f) return;
            rect.set(fit(getWidth(), getHeight()));
            float side = rect.width(), left = rect.left, top = rect.top;
            float[] mouth = new float[]{0, 1};
            double t = 0;
            if (speech != null) {
                try { t = speech.getCurrentPosition() / 1000.0; mouth = mouth(t); }
                catch (IllegalStateException ignored) {}
            }
            float q = mouth[0], width = mouth[1];
            if (speech == null) {
                canvas.drawBitmap(base, null, rect, paint);
            } else {
                drawSpeaking(canvas, left, top, side, q, width, t);
            }
            if (speech != null && enabled) postInvalidateOnAnimation();
        }
        // Geometry of V6 neutral.jpg in fractions of the image width (see V6 manifest "mouth").
        private static final float CX = .533f, CY = .864f, HALF = .064f, BROW_Y = .608f, BROW_L = .422f, BROW_R = .639f;
        private static final float K = .9f; // V6 face scale relative to the V4 tuning

        /** side = drawn image width; y runs to side / ASPECT. Only the mouth area moves. */
        private void drawSpeaking(Canvas canvas, float left, float top, float side,
                                  float q, float width, double t) {
            float halfWidth = (HALF + .006f * K * expressionWidth()) * width;
            float open = q * .026f * K;
            float jaw = q * .031f * K;
            float upperLift = q * .011f * K;
            float brow = 0;
            switch (expression) {
                case "surprise": brow = -.008f; break;
                case "concern": brow = -.006f; break;
                case "sad": brow = -.004f; break;
                case "serious": brow = .004f; break;
                case "joy": case "smile": brow = -.003f; break;
                default: break;
            }
            brow *= K;
            float ease = Math.min(1, (float)t * 6f);
            float head = expression.equals("surprise") ? (float)Math.sin(Math.min(t, .55) * 5.7) * .005f * K : 0;
            float height = 1f / ASPECT;
            int at = 0;
            for (int r = 0; r <= ROWS; r++) {
                float y = height * r / ROWS;
                for (int col = 0; col <= GRID; col++) {
                    float x = (float) col / GRID;
                    float dx = (x - CX) / (.091f * K), dy = (y - CY) / (.073f * K);
                    float mask = (float) Math.exp(-(dx * dx + dy * dy) * 1.65);
                    float lower = 1f / (1f + (float) Math.exp(-(y - CY - .011f * K) * 175f / K));
                    float uy = (y - CY) / (.032f * K);
                    float upperMask = (float) Math.exp(-(dx * dx * 1.65 + uy * uy * 1.4));
                    float shiftY = jaw * mask * lower - upperLift * upperMask * (1 - lower);
                    float shiftX = (x - CX) * (width - 1) * .42f * mask * q;
                    float by = (y - BROW_Y) / (.022f * K);
                    if (Math.abs(by) < 2.2f) {
                        float bxL = (x - BROW_L) / (.064f * K), bxR = (x - BROW_R) / (.064f * K);
                        float lift = (float)(Math.exp(-bxL*bxL-by*by) + Math.exp(-bxR*bxR-by*by));
                        shiftY += brow * lift * ease;
                    }
                    shiftY += head * Math.min(1f, Math.min(y, height - y) * 16f);
                    nodes[at++] = left + (x + shiftX) * side;
                    nodes[at++] = top + (y + shiftY) * side;
                }
            }
            canvas.drawBitmapMesh(base, GRID, ROWS, nodes, 0, null, 0, paint);
            if (q < .02f) return;
            float x = left + CX * side, y = top + (CY + q * .002f * K) * side;
            float w = halfWidth * side;
            float h = open * side;
            cavity.reset();
            cavity.moveTo(x-w,y);
            cavity.quadTo(x, y-h*.85f, x+w,y);
            cavity.quadTo(x, y+h*1.55f, x-w,y);
            cavity.close();
            cavityPaint.setColor(Color.rgb(57,32,35));
            cavityPaint.setAlpha(Math.min(255, (int) (145 + q * 105)));
            canvas.drawPath(cavity, cavityPaint);
        }
        private int expressionWidth() {
            return "smile".equals(expression) || "joy".equals(expression) ? 1 : 0;
        }
    }
}
