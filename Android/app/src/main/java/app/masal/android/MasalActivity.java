package app.masal.android;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.media.MediaDataSource;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.ContactsContract;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.text.InputType;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.view.WindowInsets;
import android.view.inputmethod.EditorInfo;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;

import org.json.JSONObject;
import java.time.ZoneId;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.net.ssl.HttpsURLConnection;

public final class MasalActivity extends Activity {
    private static final int ASK_MIC = 9, PICK_CONTACT = 10, ASK_CALENDAR = 11;
    private static final String CALENDAR_ENABLED = "calendar_enabled";
    private final ExecutorService microphone = Executors.newSingleThreadExecutor();
    private final ExecutorService api = Executors.newFixedThreadPool(2);
    private final ExecutorService cancels = Executors.newSingleThreadExecutor();
    private final ExecutorService faces = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ReplyGeneration turns = new ReplyGeneration();
    private final AudioAttributes voiceAttributes = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build();
    private FaceDisplay face;
    private PrivateSetup setup;
    private PrivateSetup.Settings settings;
    private VoiceTransport transport;
    private VoiceTransport.Call request;
    private Future<?> requestJob;
    private LiveInput listening;
    private long captureSerial;
    private long currentTurn;
    private AudioManager audio;
    private AudioFocusRequest focus;
    private int oldMode = AudioManager.MODE_NORMAL;
    private boolean modeChanged, speakerSelected, focusHeld;
    private volatile MediaPlayer output;
    // Read by the mic worker; application state otherwise lives on the main thread.
    private volatile boolean speaking;
    private boolean resumed, prompted, didWarnSetup, manualMute, opened;
    private AlertDialog settingsDialog;
    private SharedPreferences features;
    private TextToSpeech tts;
    private boolean ttsReady;
    private String localUtterance;
    private int pendingCalendar; // 0 none, 1 granted, 2 denied: handled after the permission dialog resumes us
    private EditText contactField;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        audio = (AudioManager) getSystemService(AUDIO_SERVICE);
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
            .setAudioAttributes(voiceAttributes)
            .setOnAudioFocusChangeListener(this::onFocusChange, ui)
            .build();
        setup = new PrivateSetup(this);
        features = getSharedPreferences("masal_features", MODE_PRIVATE);
        tts = new TextToSpeech(this, status -> {
            if (status != TextToSpeech.SUCCESS || tts == null) return;
            int lang = tts.setLanguage(new Locale("tr", "TR"));
            ttsReady = lang != TextToSpeech.LANG_MISSING_DATA && lang != TextToSpeech.LANG_NOT_SUPPORTED;
            tts.setAudioAttributes(voiceAttributes);
            tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                @Override public void onStart(String id) {}
                @Override public void onDone(String id) { ui.post(() -> localSpeechEnded(id)); }
                @Override public void onError(String id) { ui.post(() -> localSpeechEnded(id)); }
            });
        });
        try { settings = setup.load(); } catch (Exception ignored) { settings = null; }
        face = new FaceDisplay(this);
        setContentView(face);
        face.setOnLongClickListener(v -> { showSettings(false); return true; });
        face.setOnClickListener(v -> {
            if (settings == null) { showSettings(false); return; }
            if (!hasMic()) { askMic(); return; }
            manualMute = !manualMute;
            if (manualMute) {
                stopForeground();
                face.setContentDescription("Masal, mikrofon kapalı. Açmak için dokun.");
            }
            else startForeground();
        });
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        immersive();
        face.setActive(true);
        if (settings == null && !didWarnSetup) {
            didWarnSetup = true;
            showSettings(false);
        } else startForeground();
        if (pendingCalendar != 0) {
            boolean granted = pendingCalendar == 1;
            pendingCalendar = 0;
            ui.post(() -> {
                if (!resumed) return;
                long t = turns.next();
                if (granted) readCalendar(t); else speakLocal(CalendarDay.DENIED, t);
            });
        }
    }

    @Override protected void onPause() {
        resumed = false;
        stopForeground();
        face.setActive(false);
        super.onPause();
    }

    @Override protected void onDestroy() {
        stopForeground();
        microphone.shutdownNow();
        api.shutdownNow();
        faces.shutdownNow();
        cancels.shutdown();
        if (tts != null) { tts.shutdown(); tts = null; }
        ui.removeCallbacksAndMessages(null);
        face.release();
        super.onDestroy();
    }

    private void immersive() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                controller.hide(WindowInsets.Type.systemBars());
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    private boolean hasMic() {
        return checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
    }

    private void askMic() {
        prompted = true;
        requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, ASK_MIC);
    }

    @Override public void onRequestPermissionsResult(int code, String[] p, int[] result) {
        super.onRequestPermissionsResult(code, p, result);
        if (code == ASK_MIC && result.length > 0 && result[0] == PackageManager.PERMISSION_GRANTED) {
            ui.post(this::startForeground);
        } else if (code == ASK_MIC) {
            face.setContentDescription("Masal. Mikrofon izni yok. Yeniden denemek için dokun.");
        } else if (code == ASK_CALENDAR) {
            pendingCalendar = result.length > 0 && result[0] == PackageManager.PERMISSION_GRANTED ? 1 : 2;
        }
    }

    private void startForeground() {
        if (!resumed || settings == null || manualMute || settingsDialog != null || listening != null) return;
        if (!hasMic()) {
            if (!prompted) askMic();
            return;
        }
        try {
            transport = new VoiceTransport(settings);
            oldMode = audio.getMode();
            if (oldMode != AudioManager.MODE_IN_COMMUNICATION) {
                audio.setMode(AudioManager.MODE_IN_COMMUNICATION);
                modeChanged = audio.getMode() == AudioManager.MODE_IN_COMMUNICATION;
            }
            preferSpeaker();
        } catch (Exception e) {
            fail("Masal bağlantısı başlatılamadı.");
            return;
        }
        opened = false;
        final long capture = ++captureSerial;
        listening = new LiveInput(new LiveInput.Events() {
            @Override public void ready(boolean aecActive) {
                ui.post(() -> {
                    if (!takingInput(capture)) return;
                    // VOICE_COMMUNICATION may already have processing even when an explicit
                    // AcousticEchoCanceler effect isn't exposed. The gate is stricter then.
                    showListening();
                    if (!opened) {
                        opened = true;
                        fetch(null, turns.next());
                    }
                });
            }
            @Override public void began() {
                ui.post(() -> {
                    if (!takingInput(capture)) return;
                    // Invalidate reply and queued actions before stopping the current audio.
                    currentTurn = turns.next();
                    cancelRequest();
                    stopSound();
                    showListening();
                });
            }
            @Override public void discarded() {
                ui.post(() -> { if (takingInput(capture)) showListening(); });
            }
            @Override public void audioReady(byte[] wav) {
                ui.post(() -> {
                    if (takingInput(capture) && turns.owns(currentTurn)) {
                        fetch(wav, currentTurn);
                    }
                });
            }
            @Override public void failed() {
                ui.post(() -> {
                    if (!takingInput(capture)) return;
                    stopForeground();
                    manualMute = true;
                    fail("Mikrofon başlatılamadı. Yeniden denemek için dokun.");
                });
            }
        }, () -> speaking || face.audible());
        microphone.execute(listening);
    }

    private boolean takingInput(long capture) {
        return resumed && listening != null && captureSerial == capture && !manualMute;
    }

    private void fetch(byte[] wav, long ticket) {
        if (!resumed || transport == null || !turns.owns(ticket)) return;
        cancelRequest();
        VoiceTransport service = transport;
        request = new VoiceTransport.Call();
        VoiceTransport.Call q = request;
        face.showWaiting(wav == null);
        requestJob = api.submit(() -> {
            try {
                VoiceTransport.Reply reply = wav == null ? service.opening(q) : service.turn(q, wav, ticket);
                ui.post(() -> {
                    if (!resumed || !turns.owns(ticket) || request != q) return;
                    request = null;
                    requestJob = null;
                    if (reply.audio != null && reply.audio.length > 44) play(reply, ticket, wav == null);
                    else showListening(); // never issue a device action on a silent/error response
                });
            } catch (Exception ignored) {
                ui.post(() -> {
                    if (!resumed || !turns.owns(ticket) || request != q) return;
                    request = null;
                    requestJob = null;
                    showListening();
                    face.setContentDescription("Masal Windows sunucusuna ulaşamadı. Yeniden konuşabilirsin.");
                    face.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
                });
            }
        });
    }

    private void cancelRequest() {
        if (request != null) {
            HttpsURLConnection active = request.cancel();
            if (active != null && !cancels.isShutdown()) cancels.execute(active::disconnect);
            request = null;
        }
        if (requestJob != null) { requestJob.cancel(true); requestJob = null; }
    }

    private void play(VoiceTransport.Reply reply, long ticket, boolean greeting) {
        stopSound();
        if (audio.requestAudioFocus(focus) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) {
            fail("Yanıt için ses çıkışı açılamadı.");
            return;
        }
        focusHeld = true;
        try {
            MediaPlayer p = new MediaPlayer();
            output = p;
            p.setAudioAttributes(voiceAttributes);
            p.setDataSource(new BytesSource(reply.audio));
            p.setOnPreparedListener(current -> {
                if (!resumed || !turns.owns(ticket) || output != current) return;
                try {
                    face.startSpeech(current, reply);
                    speaking = true;
                    current.start();
                    if (reply.faceStream != null && transport != null) fetchFace(transport, reply.faceStream, current, ticket);
                } catch (RuntimeException e) {
                    stopSound();
                    fail("Yanıt oynatılamadı.");
                }
            });
            p.setOnCompletionListener(current -> {
                if (output != current || !turns.owns(ticket)) return;
                stopSound();
                if (isDial(reply.action) && resumed) {
                    dialPinned(ticket);
                } else if (isCalendar(reply.action) && resumed && !greeting) {
                    calendarToday(ticket);
                } else if (isGlucose(reply.action) && resumed && !greeting) {
                    speakLocal("Loop okuma yalnız iPhone ve Apple Watch'ta.", ticket); // MAS-020: Android out of scope
                } else {
                    String gesture = greeting ? "wink" : FaceDisplay.expressionClip(reply.expression);
                    if (gesture == null) showListening();
                    else face.showMotion(gesture, () -> {
                        if (resumed && turns.owns(ticket) && output == null) showListening();
                    });
                }
            });
            p.setOnErrorListener((current, what, extra) -> {
                if (output == current) {
                    stopSound();
                    fail("Yanıt oynatılamadı.");
                }
                return true;
            });
            p.prepareAsync();
        } catch (RuntimeException e) {
            stopSound();
            fail("Yanıt oynatılamadı.");
        }
    }

    /** Pulls DH_live frames while this reply plays; the face shows them on the audio clock. */
    private void fetchFace(VoiceTransport service, VoiceTransport.FaceStream stream, MediaPlayer player, long ticket) {
        VoiceTransport.Call call = new VoiceTransport.Call();
        faces.execute(() -> runFace(service, stream, player, ticket, call));
    }

    private void runFace(VoiceTransport service, VoiceTransport.FaceStream stream, MediaPlayer player,
                         long ticket, VoiceTransport.Call call) {
        int next = 0;
        int chunks = (stream.frames + 24) / 25;
        java.io.File file = new java.io.File(getCacheDir(), "face-chunk.mp4");
        while (output == player && turns.owns(ticket) && next < chunks) {
            try {
                VoiceTransport.FaceBatch batch = service.face(call, stream.id, next);
                for (byte[] chunk : batch.chunks) {
                    if (output != player) return;
                    List<android.graphics.Bitmap> frames = decodeChunk(chunk, file);
                    next++;
                    ui.post(() -> {
                        if (output != player || !face.addTalkingFrames(frames)) {
                            for (android.graphics.Bitmap b : frames) b.recycle();
                        }
                    });
                }
                if (batch.done && batch.chunks.isEmpty()) break;
                if (batch.chunks.isEmpty()) Thread.sleep(150);
            } catch (InterruptedException e) {
                return;
            } catch (Exception e) {
                android.util.Log.w("MasalFace", "face fetch failed: " + e);
                try { Thread.sleep(400); } catch (InterruptedException stop) { return; }
            }
        }
    }

    /** All frames of one one-second H.264 chunk, decoded in a single pass. */
    private static List<android.graphics.Bitmap> decodeChunk(byte[] chunk, java.io.File file) throws Exception {
        try (java.io.FileOutputStream out = new java.io.FileOutputStream(file)) { out.write(chunk); }
        android.media.MediaMetadataRetriever retriever = new android.media.MediaMetadataRetriever();
        try {
            retriever.setDataSource(file.getAbsolutePath());
            int count = Integer.parseInt(retriever.extractMetadata(
                    android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_FRAME_COUNT));
            if (android.os.Build.VERSION.SDK_INT >= 28) {
                android.media.MediaMetadataRetriever.BitmapParams params = new android.media.MediaMetadataRetriever.BitmapParams();
                params.setPreferredConfig(android.graphics.Bitmap.Config.RGB_565);
                return new java.util.ArrayList<>(retriever.getFramesAtIndex(0, count, params));
            }
            List<android.graphics.Bitmap> frames = new java.util.ArrayList<>();
            for (int i = 0; i < count; i++) {
                frames.add(retriever.getFrameAtTime(i * 40000L, android.media.MediaMetadataRetriever.OPTION_CLOSEST));
            }
            return frames;
        } finally {
            retriever.release();
        }
    }

    private void onFocusChange(int change) {
        if (change == AudioManager.AUDIOFOCUS_LOSS || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT
                || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK) {
            if (output != null) {
                turns.cancel(); // an interrupted spoken confirmation cannot lead to a call
                stopSound();
                showListening();
            }
        }
    }

    private void stopSound() {
        speaking = false;
        if (localUtterance != null && tts != null) { localUtterance = null; tts.stop(); }
        face.stopSpeech();
        if (output != null) {
            MediaPlayer p = output;
            output = null;
            p.release();
        }
        if (focusHeld) { focusHeld = false; audio.abandonAudioFocusRequest(focus); }
    }

    private void stopForeground() {
        turns.cancel();
        ++captureSerial;
        if (listening != null) { listening.stop(); listening = null; }
        cancelRequest();
        stopSound();
        transport = null;
        face.showMotion(null);
        if (speakerSelected && Build.VERSION.SDK_INT >= 31) {
            audio.clearCommunicationDevice();
            speakerSelected = false;
        }
        if (modeChanged) {
            if (audio.getMode() == AudioManager.MODE_IN_COMMUNICATION) audio.setMode(oldMode);
            modeChanged = false;
        }
        face.setContentDescription("Masal. Ayarlar için uzun bas.");
    }

    private void preferSpeaker() {
        if (Build.VERSION.SDK_INT < 31) return;
        try {
            AudioDeviceInfo current = audio.getCommunicationDevice();
            if (current != null && current.getType() != AudioDeviceInfo.TYPE_BUILTIN_EARPIECE) return;
            for (AudioDeviceInfo option : audio.getAvailableCommunicationDevices()) {
                int type = option.getType();
                // Never force speaker over a paired/wired audio route.
                if (type != AudioDeviceInfo.TYPE_BUILTIN_EARPIECE
                        && type != AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) return;
            }
            for (AudioDeviceInfo option : audio.getAvailableCommunicationDevices()) {
                if (option.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) {
                    speakerSelected = audio.setCommunicationDevice(option);
                    return;
                }
            }
        } catch (RuntimeException ignored) {}
    }

    private void showListening() {
        face.setContentDescription("Masal dinliyor. Ayarlar için uzun bas.");
        face.showMotion("listening");
    }

    private void fail(String message) {
        face.setContentDescription(message);
        face.showMotion(null);
        face.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
    }

    private static boolean isDial(JSONObject act) {
        return act != null && "dial_contact".equals(act.optString("type"))
                && "karıcım".equals(act.optString("alias"));
    }

    private static boolean isCalendar(JSONObject act) {
        return act != null && "local_calendar_today".equals(act.optString("type"));
    }

    private static boolean isGlucose(JSONObject act) {
        return act != null && "local_glucose_latest".equals(act.optString("type"));
    }

    private boolean calendarEnabled() {
        return features.getBoolean(CALENDAR_ENABLED, false);
    }

    /** Phone-only: today's titles and times are read here and spoken here; nothing is sent. */
    private void calendarToday(long ticket) {
        if (!resumed || !turns.owns(ticket)) return;
        if (!calendarEnabled()) { speakLocal(CalendarDay.DISABLED, ticket); return; }
        if (checkSelfPermission(Manifest.permission.READ_CALENDAR) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.READ_CALENDAR}, ASK_CALENDAR);
            return;
        }
        readCalendar(ticket);
    }

    private void readCalendar(long ticket) {
        api.submit(() -> {
            String text = CalendarReader.today(getContentResolver(), ZoneId.systemDefault());
            ui.post(() -> { if (resumed && turns.owns(ticket)) speakLocal(text, ticket); });
        });
    }

    private void speakLocal(String text, long ticket) {
        stopSound();
        face.setContentDescription(text);
        if (!ttsReady || tts == null) { fail(text); return; }
        String id = "local-" + ticket;
        localUtterance = id;
        speaking = true; // the microphone gate treats local speech like a server reply
        face.showMotion("listening");
        if (tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, id) != TextToSpeech.SUCCESS) localSpeechEnded(id);
    }

    private void localSpeechEnded(String id) {
        if (!id.equals(localUtterance)) return;
        localUtterance = null;
        speaking = false;
        if (resumed) showListening();
    }

    private void dialPinned(long ticket) {
        if (!resumed || !turns.owns(ticket) || settings == null) return;
        String number = settings.number; // the only number recognized by this action
        if (number.isEmpty()) {
            showSettings(true);
            return;
        }
        showListening();
        try {
            startActivity(new Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", number, null)));
        } catch (RuntimeException e) {
            fail("Telefonun arama ekranı açılamadı.");
        }
    }

    private void showSettings(boolean missingNumber) {
        if (settingsDialog != null) return;
        stopForeground();
        LinearLayout view = new LinearLayout(this);
        view.setOrientation(LinearLayout.VERTICAL);
        int pad = (int)(22 * getResources().getDisplayMetrics().density);
        view.setPadding(pad, pad / 2, pad, pad / 2);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(view);
        PrivateSetup.Settings now = settings;
        EditText server = field(view, "HTTPS sunucu adresi", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI,
                now == null ? "" : now.server.toString());
        EditText token = field(view, "Erişim anahtarı", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD,
                now == null ? "" : now.token);
        EditText pin = field(view, "Sertifika SHA-256 (gerekiyorsa)", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS,
                now == null ? "" : now.pin);
        EditText contact = field(view, "Karıcım telefon numarası", InputType.TYPE_CLASS_PHONE,
                now == null ? "" : now.number);
        contactField = contact;
        Button pick = new Button(this);
        pick.setText("Rehberden bir telefon seç");
        pick.setOnClickListener(v -> {
            try {
                startActivityForResult(new Intent(Intent.ACTION_PICK, ContactsContract.CommonDataKinds.Phone.CONTENT_URI), PICK_CONTACT);
            } catch (RuntimeException e) {
                contact.setError("Telefonu elle girebilirsin.");
            }
        });
        view.addView(pick);
        CheckBox calendar = new CheckBox(this);
        calendar.setText("Takvim okuma: yalnız bugünün başlık ve saatleri, bu telefonda okunur");
        calendar.setChecked(calendarEnabled());
        view.addView(calendar);
        AlertDialog dlg = new AlertDialog.Builder(this)
            .setTitle("MASAL özel bağlantı ayarları")
            .setMessage(missingNumber
                ? "Karıcım henüz eşleşmemiş. Kaydet, ardından arama komutunu yeniden söyle."
                : "Ayarlar yalnız bu telefonda saklanır. Ses, ön plandayken özel sunucuna gönderilir.")
            .setView(scroll)
            .setNegativeButton("İptal", null)
            .setPositiveButton("Kaydet", null).create();
        settingsDialog = dlg;
        dlg.setOnDismissListener(d -> {
            settingsDialog = null;
            contactField = null;
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
            immersive();
            if (resumed) startForeground();
        });
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        if (dlg.getWindow() != null) dlg.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        dlg.show();
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            try {
                PrivateSetup.Settings next = new PrivateSetup.Settings(server.getText().toString(),
                    token.getText().toString(), pin.getText().toString(), contact.getText().toString());
                setup.save(next);
                settings = next;
                features.edit().putBoolean(CALENDAR_ENABLED, calendar.isChecked()).apply();
                manualMute = false;
                dlg.dismiss();
            } catch (IllegalArgumentException e) { server.setError(e.getMessage()); }
            catch (Exception e) { server.setError("Ayarlar güvenli olarak kaydedilemedi."); }
        });
    }

    private EditText field(LinearLayout parent, String hint, int type, String text) {
        EditText field = new EditText((Context) this);
        field.setSingleLine(true);
        field.setInputType(type);
        field.setImeOptions(EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        field.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        field.setHint(hint);
        field.setText(text);
        parent.addView(field);
        return field;
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != PICK_CONTACT || resultCode != RESULT_OK || data == null || contactField == null) return;
        Uri chosen = data.getData();
        if (chosen == null || !"content".equals(chosen.getScheme())) return;
        try (Cursor cursor = getContentResolver().query(chosen,
                new String[]{ContactsContract.CommonDataKinds.Phone.NUMBER}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && !cursor.isNull(0)) {
                contactField.setText(cursor.getString(0)); // query only the returned number, not the complete address book
                return;
            }
        } catch (RuntimeException ignored) {}
        contactField.setError("Numara okunamadı; elle girebilirsin.");
    }

    private static final class BytesSource extends MediaDataSource {
        private final byte[] value;
        BytesSource(byte[] value) { this.value = value; }
        @Override public int readAt(long pos, byte[] dest, int offset, int size) {
            if (size == 0) return 0;
            if (pos < 0 || pos >= value.length) return -1;
            int n = Math.min(size, value.length - (int)pos);
            System.arraycopy(value, (int)pos, dest, offset, n);
            return n;
        }
        @Override public long getSize() { return value.length; }
        @Override public void close() {}
    }
}
