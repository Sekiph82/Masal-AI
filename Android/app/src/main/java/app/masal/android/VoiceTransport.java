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
import java.util.UUID;
import javax.net.ssl.HttpsURLConnection;

/** Private MASAL server protocol. Call off the UI thread; no credentials in source. */
final class VoiceTransport {
    static final class Reply {
        final String text;
        final String expression;
        final byte[] audio;
        final JSONArray visemes;
        final JSONObject action;
        Reply(JSONObject data) {
            text = data.optString("text", "");
            expression = data.optString("expression", "neutral");
            audio = data.isNull("audio_wav") ? null : Base64.decode(data.optString("audio_wav"), Base64.NO_WRAP);
            visemes = data.optJSONArray("visemes");
            action = data.optJSONObject("action");
        }
    }
    private final URI server;
    private final String token;
    private final String sessionId = UUID.randomUUID().toString();
    VoiceTransport(URI server, String token) {
        if (!"https".equals(server.getScheme()) || server.getHost() == null
            || server.getUserInfo() != null || server.getFragment() != null
            || server.getQuery() != null || token.length() < 32) throw new IllegalArgumentException();
        this.server = server;
        this.token = token;
    }
    Reply opening() throws Exception { return post("opening", new JSONObject()); }
    Reply turn(byte[] pcmWav) throws Exception {
        if (pcmWav.length <= 44 || pcmWav.length > 640100) throw new IllegalArgumentException();
        return post("turn", new JSONObject().put("session", sessionId)
            .put("audio_wav", Base64.encodeToString(pcmWav, Base64.NO_WRAP)));
    }
    private Reply post(String path, JSONObject body) throws Exception {
        HttpsURLConnection c = (HttpsURLConnection) server.resolve("/v1/" + path).toURL().openConnection();
        try {
            c.setConnectTimeout(10000);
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
                return new Reply(new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8)));
            }
        } finally { c.disconnect(); }
    }
}
