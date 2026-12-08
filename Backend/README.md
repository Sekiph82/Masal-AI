# MASAL · arka uç

Windows’ta çalışan özel ağ servisi. Uygulama henüz bu servise bağlı değildir; şu an uygun istemcilerle konuşma protokolü sınanabilir.

1. Ayrı bir Python 3.11 ortamı oluşturup `pip install -r requirements.txt` çalıştırın.
2. Türkçe eSpeak NG ve kendi Claude Code oturumunuzu hazırlayın; gerekirse `MASAL_ESPEAK_EXE` ve `MASAL_CLAUDE_EXE` için tam dosya yollarını ayarlayın. Claude’a yalnız konuşma metni ve kısa oturum bağlamı gönderilir. Claude bağlantısı ücret veya kullanım kotasından muaf olduğu anlamına gelmez. Arka uç API anahtarı değişkenlerini Claude alt işlemine geçirmez.
3. [Vislign](https://github.com/OGskrrt/Vislign) modülünü Python yoluna ekleyin. Çalışan denemede CPU PyTorch 2.8.0, torchaudio 2.8.0 ve MMS forced-alignment modeli kullanıldı. Üretim ortamında sürümleri sabitleyin ve model indirmesini ilk konuşmadan önce tamamlayın.
4. Rastgele ve en az 32 karakterli `MASAL_DEVICE_TOKEN` belirleyin. Repo, IPA veya APK içine koymayın. Yalnız yerel deneme: `python masal_server.py`. Telefon veya saate erişim için cihazların güvendiği bir HTTPS sertifikasıyla `--bind 0.0.0.0 --cert ... --key ...` kullanın. Sunucuyu internete doğrudan açmayın.
5. Servis testleri: `python -m unittest discover -s tests -v`. Testler Claude hesabına bağlanmaz ve telefon aramaz. Üretim sağlayıcılarının gerçek çalışması ayrıca doğrulanmalı.

## V1

Her istekte `Authorization: Bearer …` ve `Content-Type: application/json`.

- `POST /v1/opening`, gövde `{}`. Açılış metni, WAV, viseme zamanları, ifade.
- `POST /v1/turn`, gövde `{"session":"cihazın-ürettiği-en-az-16-karakter","audio_wav":"base64..."}`. Girdi 16 kHz mono PCM16 WAV (en fazla 20 saniye). Çıktı `text`, `expression`, `audio_wav`, `visemes`, `action`.
- `visemes` saniye cinsinden `start,end` ve `shape,amount` içerir. Sessizlikte veya `MBP` anında ağız kapanır.
- `action` ya boş ya da `{"type":"dial_contact","alias":"karıcım"}`. Cihaz lakabı kendi güvenli ayarından çözer ve sadece sistem arama akışını açar; arka uç numara görmez.
- Ses diskte oturum kaydı olarak tutulmaz. Metin oturum başına son dört konuşma turu kadar bellekte durur, yarım saat sonra kullanımdan düşer. Yerel TTS WAV geçici klasörden silinir. API sonuçları önbelleğe alınmamalı (açılış derlemesi yalnız sunucu belleğinde).
