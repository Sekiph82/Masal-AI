package app.masal.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import org.json.JSONObject;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.Locale;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class PrivateSetup {
    private static final String KEY = "masal-private-device-v1";
    private final SharedPreferences prefs;
    private static final byte[] AAD = "app.masal.android.private-device-v1".getBytes(StandardCharsets.UTF_8);

    static final class Settings {
        final URI server;
        final String token, pin, number;
        Settings(String server, String token, String pin, String number) {
            URI endpoint = URI.create(server.trim());
            if (!"https".equals(endpoint.getScheme()) || endpoint.getHost() == null
                || endpoint.getUserInfo() != null || endpoint.getRawQuery() != null
                || endpoint.getRawFragment() != null || endpoint.getRawPath() != null
                    && !endpoint.getRawPath().isEmpty() && !"/".equals(endpoint.getRawPath())) {
                throw new IllegalArgumentException("Sunucu adresi https://bilgisayar:port biçiminde olmalı.");
            }
            if (!token.matches("[A-Za-z0-9!#$%&'*+.^_`|~=/:-]{32,512}")) {
                throw new IllegalArgumentException("Erişim anahtarı 32–512 karakter olmalı ve boşluk içermemeli.");
            }
            String fingerprint = pin.replace(":", "").replace(" ", "").toLowerCase(Locale.ROOT);
            if (!fingerprint.isEmpty() && !fingerprint.matches("[0-9a-f]{64}")) {
                throw new IllegalArgumentException("Sertifika parmak izi 64 onaltılık karakter olmalı.");
            }
            String original = number.trim();
            if (!original.isEmpty() && !original.matches("[+0-9() .\\-]{4,36}")) {
                throw new IllegalArgumentException("Karıcım için geçerli bir telefon numarası seç.");
            }
            String clean = original.replaceAll("[() .\\-]", "");
            if (!clean.isEmpty() && !clean.matches("\\+?[0-9]{5,18}")) {
                throw new IllegalArgumentException("Karıcım için geçerli bir telefon numarası seç.");
            }
            this.server = endpoint;
            this.token = token;
            this.pin = fingerprint;
            this.number = clean;
        }
    }

    PrivateSetup(Context context) {
        prefs = context.getSharedPreferences("private_setup", Context.MODE_PRIVATE);
    }

    Settings load() throws Exception {
        String value = prefs.getString("sealed", null);
        if (value == null) return null;
        byte[] combined = Base64.decode(value, Base64.NO_WRAP);
        if (combined.length < 13 + 16 || combined[0] != 1) throw new IllegalStateException();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(false), new GCMParameterSpec(128, combined, 1, 12));
        cipher.updateAAD(AAD);
        JSONObject js = new JSONObject(new String(cipher.doFinal(combined, 13, combined.length - 13),
                StandardCharsets.UTF_8));
        return new Settings(js.getString("server"), js.getString("token"),
                js.optString("pin"), js.optString("number"));
    }

    void save(Settings s) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key(true));
        cipher.updateAAD(AAD);
        JSONObject js = new JSONObject().put("server", s.server.toString()).put("token", s.token)
            .put("pin", s.pin).put("number", s.number);
        byte[] encrypted = cipher.doFinal(js.toString().getBytes(StandardCharsets.UTF_8));
        byte[] iv = cipher.getIV();
        if (iv.length != 12) throw new IllegalStateException();
        byte[] combined = new byte[1 + 12 + encrypted.length];
        combined[0] = 1;
        System.arraycopy(iv, 0, combined, 1, 12);
        System.arraycopy(encrypted, 0, combined, 13, encrypted.length);
        if (!prefs.edit().putString("sealed", Base64.encodeToString(combined, Base64.NO_WRAP)).commit()) {
            throw new IllegalStateException("Ayarlar kaydedilemedi.");
        }
    }

    private static SecretKey key(boolean create) throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(KEY)) return (SecretKey) store.getKey(KEY, null);
        if (!create) throw new IllegalStateException("Cihaz anahtarı bulunamadı.");
        KeyGenerator gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        gen.init(new KeyGenParameterSpec.Builder(KEY, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build());
        return gen.generateKey();
    }
}
