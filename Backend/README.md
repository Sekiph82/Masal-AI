# MASAL · arka uç

Windows’ta çalışan özel ağ servisi. iPhone, Android ve watchOS istemcileri aynı protokolü kullanır; cihazda uçtan uca doğrulama ayrıca yapılmalıdır.

1. Ayrı bir Python 3.11 ortamı oluşturup `pip install -r requirements.txt` çalıştırın.
2. Türkçe eSpeak NG’yi kurun ve gerekirse `MASAL_ESPEAK_EXE` yolunu ayarlayın. ChatGPT için Windows’ta Node.js 22.12+ ve Git ile `powershell -File .\ChatGPT\setup.ps1 -SignIn` çalıştırın. Açılan resmî tarayıcı sayfasında **MASAL AI** için ChatGPT plan kullanımına açıkça izin verin. Ayrı ücretli API anahtarı yoktur; uygun plan kotası geçerlidir. Kredi paylaşımı istemiyorsanız ChatGPT ayarlarında açmayın. Onay yoksa MASAL başka sağlayıcıya dönmez.
   - Sunucuyu açacağınız PowerShell oturumunda `$env:MASAL_SIWC_DEVKIT = "$env:LOCALAPPDATA\MasalAI\siwc-devkit"` ayarlayın (özel bir yol seçtiyseniz onu kullanın). Kayıtlar Windows kullanıcı hesabına bağlı şifreli depoda saklanır; parola, çerez veya erişim anahtarı paylaşılmaz.
   - OpenAI’ye yalnız konuşma metni ve sınırlı oturum bağlamı iletilir. Mevcut ChatGPT sohbetleri ve hafızası MASAL’a aktarılmaz. MASAL GitHub repo içeriğini okumaz.
3. [Vislign](https://github.com/OGskrrt/Vislign) modülünü Python yoluna ekleyin. Çalışan denemede CPU PyTorch 2.8.0, torchaudio 2.8.0 ve MMS forced-alignment modeli kullanıldı. Üretim ortamında sürümleri sabitleyin ve model indirmesini ilk konuşmadan önce tamamlayın.
4. Rastgele ve en az 32 karakterli `MASAL_DEVICE_TOKEN` belirleyin. Repo, IPA veya APK içine koymayın. Yalnız yerel deneme: `python masal_server.py`. Telefon veya saate erişim için cihazların güvendiği bir HTTPS sertifikasıyla `--bind 0.0.0.0 --cert ... --key ...` kullanın. Sunucuyu internete doğrudan açmayın.
5. Servis testleri: `python -m unittest discover -s tests -v`. Testler ChatGPT hesabına bağlanmaz ve telefon aramaz. Üretim sağlayıcılarının gerçek çalışması ayrıca doğrulanmalı.

## V1

Her istekte `Authorization: Bearer …` ve `Content-Type: application/json`.

- `POST /v1/opening`, gövde `{}`. Açılış metni, WAV, viseme zamanları, ifade.
- `POST /v1/turn`, gövde `{"session":"cihazın-ürettiği-en-az-16-karakter","audio_wav":"base64..."}`. Girdi 16 kHz mono PCM16 WAV (en fazla 20 saniye). Çıktı `text`, `expression`, `audio_wav`, `visemes`, `action`.
- İstemciler ayrıca `generation` alanında artan tur numarası yollayabilir. Düşük veya tekrar eden tur, geçmişe ve cihaz eylemlerine girmez. İsteğe bağlı `utc_offset_minutes` cihazın yerel saat farkını iletir. “Saat kaç?” gibi yerel saat komutları yapay zekâ kotası kullanmaz.
- `visemes` saniye cinsinden `start,end` ve `shape,amount` içerir. Sessizlikte veya `MBP` anında ağız kapanır.
- `action` ya boş ya da `{"type":"dial_contact","alias":"karıcım"}`. MASAL önce kimi arayacağını söyler ve “Evet ara” onayını bekler. Cihaz lakabı kendi güvenli ayarından çözer ve sadece sistem arama akışını açar; arka uç numara görmez.
- Ses diskte oturum kaydı olarak tutulmaz. Metin oturum başına son dört konuşma turu kadar bellekte durur, yarım saat sonra kullanımdan düşer. Yerel TTS WAV geçici klasörden silinir. API sonuçları önbelleğe alınmamalı (açılış derlemesi yalnız sunucu belleğinde).

## Claude Code görev teslimi

[GitHub Issue + Claude Channels kurulumu](ClaudeChannel/README.md). “Claude’u seç” → proje ve görev → sesli geri okuma → “başlat”. Onaydan sonra GitHub Issue açılır ve bağlantısı doğru Claude Code oturumuna gider. Görev hiçbir aşamada Claude web oturumuna taklit edilerek gönderilmez. İsteğe bağlı yerel taslak yolu yalnız `MASAL_CLAUDE_OUTBOX` elle ayarlanıp kanal bağlanmadığında kullanılır.
