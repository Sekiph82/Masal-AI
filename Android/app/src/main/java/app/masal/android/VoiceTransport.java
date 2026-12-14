package app.masal.android;

import android.util.Base64;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.TimeZone;
import java.util.UUID;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

/** Private MASAL server protocol. Call off the UI thread; no credentials in source. */
final class VoiceTransport {
    static final class Reply {
        final String text, expression;
        final byte[] audio;
        final JSONArray visemes;
        final JSONObject action;
        /** DH_live talking face still rendering on the server, or null. */
        final FaceStream faceStream;
        Reply(JSONObject data) {
            text = data.optString("text", "");
            expression = data.optString("expression", "neutral");
            audio = data.isNull("audio_wav") ? null : Base64.decode(data.optString("audio_wav"), Base64.NO_WRAP);
            visemes = data.optJSONArray("visemes");
            action = data.optJSONObject("action");
            JSONObject face = data.optJSONObject("face_stream");
            faceStream = face == null ? null : FaceStream.from(face);
        }
    }
    static final class FaceStream {
        final String id;
        final double fps;
        final int frames;
        private FaceStream(String id, double fps, int frames) { this.id = id; this.fps = fps; this.frames = frames; }
        static FaceStream from(JSONObject o) {
            String id = o.optString("id");
            double fps = o.optDouble("fps", 25);
            int frames = o.optInt("frames", 0);
            if (!id.matches("[0-9a-f]{32}") || !(fps > 0 && fps <= 30) || frames <= 0 || frames > 1500) return null;
            return new FaceStream(id, fps, frames);
        }
    }
    /** Finished one-second H.264 chunks (25 frames each) and whether rendering is over. */
    static final class FaceBatch {
        final java.util.List<byte[]> chunks = new java.util.ArrayList<>();
        boolean done;
    }
    static final class Call {
        private volatile HttpsURLConnection connection;
        private volatile boolean stopped;
        synchronized boolean install(HttpsURLConnection c) {
            if (stopped) return false;
            connection = c;
            return true;
        }
        synchronized HttpsURLConnection cancel() {
            stopped = true;
            return connection; // disconnect on the IO cancellation executor, not on the UI thread
        }
    }
    private final URI server;
    private final String token;
    private final SSLSocketFactory pinnedFactory;
    private final String sessionId = UUID.randomUUID().toString();

    VoiceTransport(PrivateSetup.Settings settings) throws Exception {
        this.server = settings.server;
        this.token = settings.token;
        this.pinnedFactory = settings.pin.isEmpty() ? null : pinnedFactory(settings.pin);
    }
    Reply opening(Call c) throws Exception { return post(c, "opening", new JSONObject()); }
    Reply turn(Call c, byte[] pcmWav, long generation) throws Exception {
        if (pcmWav.length <= 44 || pcmWav.length > 640100) throw new IllegalArgumentException();
        return post(c, "turn", new JSONObject().put("session", sessionId).put("generation", generation)
            .put("audio_wav", Base64.encodeToString(pcmWav, Base64.NO_WRAP))
            .put("utc_offset_minutes", TimeZone.getDefault().getOffset(System.currentTimeMillis()) / 60000));
    }
    /** Talking-face chunks from chunk {@code start} on (at most 3). */
    FaceBatch face(Call call, String id, int start) throws Exception {
        JSONObject data = postJson(call, "face", new JSONObject().put("id", id).put("from", start));
        FaceBatch batch = new FaceBatch();
        JSONArray list = data.optJSONArray("chunks");
        if (list != null) for (int i = 0; i < Math.min(3, list.length()); i++) {
            batch.chunks.add(Base64.decode(list.getString(i), Base64.NO_WRAP));
        }
        batch.done = data.optBoolean("done", true);
        return batch;
    }
    private Reply post(Call call, String path, JSONObject body) throws Exception {
        return new Reply(postJson(call, path, body));
    }
    private JSONObject postJson(Call call, String path, JSONObject body) throws Exception {
        HttpsURLConnection c = (HttpsURLConnection) server.resolve("/v1/" + path).toURL().openConnection();
        if (!call.install(c)) throw new IOException("Cancelled");
        try {
            if (pinnedFactory != null) c.setSSLSocketFactory(pinnedFactory);
            c.setConnectTimeout(8000);
            c.setReadTimeout(65000);
            c.setInstanceFollowRedirects(false);
            c.setRequestMethod("POST");
            c.setRequestProperty("Authorization", "Bearer " + token);
            c.setRequestProperty("Content-Type", "application/json");
            c.setDoOutput(true);
            byte[] data = body.toString().getBytes(StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(data.length);
            try (OutputStream out = c.getOutputStream()) { out.write(data); }
            if (c.getResponseCode() != 200) throw new IOException("MASAL server: " + c.getResponseCode());
            try (InputStream in = c.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[8192];
                for (int n; (n = in.read(buffer)) != -1;) {
                    if (out.size() + n > 6500000) throw new IOException("Reply too long");
                    out.write(buffer, 0, n);
                }
                return new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
            }
        } finally { c.disconnect(); }
    }

    // Optional fingerprint is an out-of-band match to the exact leaf certificate.
    // Keep HTTPS's default hostname verification (the SAN must match the server URL).
    private static SSLSocketFactory pinnedFactory(String pin) throws Exception {
        byte[] fingerprint = new byte[32];
        for (int i = 0; i < fingerprint.length; i++) {
            fingerprint[i] = (byte) Integer.parseInt(pin.substring(i * 2, i * 2 + 2), 16);
        }
        X509TrustManager manager = new X509TrustManager() {
            @Override public void checkClientTrusted(X509Certificate[] cert, String type) throws CertificateException {
                throw new CertificateException("Client certificates not supported");
            }
            @Override public void checkServerTrusted(X509Certificate[] cert, String type) throws CertificateException {
                if (cert == null || cert.length == 0) throw new CertificateException("Missing server certificate");
                cert[0].checkValidity();
                try {
                    byte[] actual = MessageDigest.getInstance("SHA-256").digest(cert[0].getEncoded());
                    if (!MessageDigest.isEqual(fingerprint, actual)) throw new CertificateException("Pin mismatch");
                } catch (java.security.NoSuchAlgorithmException e) { throw new CertificateException(e); }
            }
            @Override public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
        };
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, new TrustManager[]{manager}, null);
        return context.getSocketFactory();
    }
}
