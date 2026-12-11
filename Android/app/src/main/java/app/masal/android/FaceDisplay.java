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

/** Avatar only: silent V4 clips between replies and the approved neutral frame while speaking. */
final class FaceDisplay extends FrameLayout {
    private final TextureView motion;
    private final Portrait portrait;
    private Surface surface;
    private MediaPlayer animation;
    private String clip;
    private boolean enabled;
    private boolean idle;
    private boolean clipLoops;
    private final IdleGestures idleGestures = new IdleGestures();
    private final Runnable returnToListening = this::idleListening;
    private final Runnable playIdleGesture = () -> {
        if (idle && enabled) {
            setClip(idleGestures.next(), false);
            postDelayed(returnToListening, 3000);
        }
    };
    private long clipTicket;
    private List<Cue> cues = new ArrayList<>();
    private MediaPlayer speech;
    private String expression = "neutral";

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
                stopMotion();
                if (surface != null) { surface.release(); surface = null; }
                return true;
            }
            @Override public void onSurfaceTextureUpdated(SurfaceTexture t) {}
        });
        setContentDescription("Masal. Ayarlar için uzun bas.");
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        super.onSizeChanged(w, h, ow, oh);
        int side = Math.min(w, h);
        if (side > 0) motion.setLayoutParams(new LayoutParams(side, side, Gravity.CENTER));
    }

    void setActive(boolean value) {
        enabled = value;
        if (value) startMotion();
        else { cancelIdle(); stopMotion(); }
    }

    void showMotion(String id) {
        if ("listening".equals(id)) {
            if (!idle) { idle = true; idleListening(); }
            return;
        }
        cancelIdle();
        setClip(id, false);
    }

    void showWaiting(boolean greeting) {
        cancelIdle();
        setClip(greeting ? "speech_ready" : "thinking", true);
    }

    private void idleListening() {
        if (!idle || !enabled) return;
        setClip("listening", true);
        postDelayed(playIdleGesture, 12000);
    }

    private void cancelIdle() {
        idle = false;
        removeCallbacks(playIdleGesture);
        removeCallbacks(returnToListening);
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
    }

    void stopSpeech() {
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
        try (AssetFileDescriptor fd = getContext().getAssets().openFd("Expressions/V4/" + id + ".mp4")) {
            MediaPlayer p = new MediaPlayer();
            animation = p;
            p.setSurface(surface);
            p.setVolume(0f, 0f);
            p.setLooping(clipLoops);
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
            case "smile": return "soft_smile";
            case "joy": return "joy";
            case "surprise": return "surprise";
            case "serious": return "serious";
            case "concern": return "concern";
            case "sad": return "sad";
            default: return null;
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
        private static final int GRID = 36;
        private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);
        private final Paint cavityPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path cavity = new Path();
        private final RectF rect = new RectF();
        private final float[] nodes = new float[(GRID + 1) * (GRID + 1) * 2];
        private Bitmap base;
        Portrait(Context context) {
            super(context);
            try (InputStream in = getContext().getAssets().open("Reply/000.jpg")) {
                base = BitmapFactory.decodeStream(in);
            } catch (Exception ignored) {}
        }
        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            if (base == null || motion.getAlpha() > .95f) return;
            float side = Math.min(getWidth(), getHeight());
            float left = (getWidth() - side) * .5f, top = (getHeight() - side) * .5f;
            rect.set(left, top, left + side, top + side);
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
        private void drawSpeaking(Canvas canvas, float left, float top, float side,
                                  float q, float width, double t) {
            float cx = .534f, cy = .613f;
            float halfWidth = (.072f + .006f * expressionWidth()) * width;
            float open = q * .026f;
            float jaw = q * .031f;
            // Upper lip lifts too (about a third of the jaw drop), so speech is not lower-lip only.
            float upperLift = q * .011f;
            float brow = 0;
            switch (expression) {
                case "surprise": brow = -.008f; break;
                case "concern": brow = -.006f; break;
                case "sad": brow = -.004f; break;
                case "serious": brow = .004f; break;
                case "joy": case "smile": brow = -.003f; break;
                default: break;
            }
            float ease = Math.min(1, (float)t * 6f);
            float head = expression.equals("surprise") ? (float)Math.sin(Math.min(t, .55) * 5.7) * .005f : 0;
            int at = 0;
            for (int r = 0; r <= GRID; r++) {
                float y = (float) r / GRID;
                for (int col = 0; col <= GRID; col++) {
                    float x = (float) col / GRID;
                    float dx = (x - cx) / .091f, dy = (y - cy) / .073f;
                    float mask = (float) Math.exp(-(dx * dx + dy * dy) * 1.65);
                    float lower = 1f / (1f + (float) Math.exp(-(y - cy - .011f) * 175f));
                    // Tighter vertical falloff above the lip line keeps the nose and glasses still.
                    float uy = (y - cy) / .032f;
                    float upperMask = (float) Math.exp(-(dx * dx * 1.65 + uy * uy * 1.4));
                    float shiftY = jaw * mask * lower - upperLift * upperMask * (1 - lower);
                    float shiftX = (x - cx) * (width - 1) * .42f * mask * q;
                    // Expressive forehead motion deliberately cuts off above the glasses rim.
                    if (y < .363f && y > .265f) {
                        float by = (y - .319f) / .022f;
                        float bxL = (x - .41f) / .064f, bxR = (x - .638f) / .064f;
                        float lift = (float)(Math.exp(-bxL*bxL-by*by) + Math.exp(-bxR*bxR-by*by));
                        shiftY += brow * lift * ease;
                    }
                    // A small rigid recoil for surprise, with no diffusion of the glasses.
                    shiftY += head * Math.min(1f, Math.min(y, 1f-y) * 16f);
                    nodes[at++] = left + (x + shiftX) * side;
                    nodes[at++] = top + (y + shiftY) * side;
                }
            }
            canvas.drawBitmapMesh(base, GRID, GRID, nodes, 0, null, 0, paint);
            if (q < .02f) return;
            float x = left + cx * side, y = top + (cy + q * .002f) * side;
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
