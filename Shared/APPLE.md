# MASAL · iPhone ve Apple Watch kaynak akışı

Uygulama paketlemeden önce, onaylı nötr portre ve V4 ifade setinden çalıştırma varlıklarını hazırla:

```sh
python -m pip install numpy scipy Pillow
python Shared/prepare_apple_assets.py
```

Komut FFmpeg gerektirir ve **uygulama derlemez**. Hem hedefin kullandığı `Masal/Media/SpeechAtlas` ve `Masal/Media/Expressions` dizinlerini üretir. V4 MP4 SHA-256 doğrulaması yapar. İlk açılışta konuşma yüzü kapalı nötr portredir; farklı visemeler gerçek ses saatinden izlenir. V4 ifade klipleri dinleme, düşünme ve ağız kapalı tepkilerde oynatılır. Açık ağızlı gülümseme konuşma zemini değildir. Üretilen media dizinleri kaynak kontrolüne eklenmez; CI/paketleme yalnız onay sonrası bu komutu çalıştırmalıdır.

## Özel bağlantı ve saat

İlk telefon açılışında yalnızca kurulum ekranı görünür. Kendi cihazına ait HTTPS Windows adresini ve cihaz anahtarını gir. Anahtar cihazın eşzamanlanmayan Keychain’inde saklanır; Xcode’a, Info.plist’e veya repoya yazılmaz. Gerekiyorsa “Karıcım” numarasını bizzat gir. Yalnız istersen ayarları eşleşmiş Watch’a göndermeyi seç. Watch eşleşme yoksa kendi kurulum alanı da var. Uygulama yüzünde bir saniye basılı tutarak ayarları açabilirsin. Sistemin Windows sertifikasına güvenmesi gerekir; uygulama güven denetimini atlamaz.

iPhone ön plana gelince izin alınır, mikrofon açılır ve giriş devam ederken Windows’tan açılış istenir. Watch’ta portreye bir dokunuş görüşmeyi başlatır. Her iki platformda da tek AVAudioEngine giriş/çıkışı birlikte işleyip desteklenen konfigürasyonda voice processing açar; donanım izin vermiyorsa mikrofonu açık bırakmadan durur. Ayarlar, arka plan ve ses kesintisinde akış kapanır, eski tur ve eylemler geçersizleşir.

Saat, “Karıcım” için yalnız yerelde girilmiş numarayla sistemin Telefon ekranına gider. Otomatik numara seçme veya rastgele arama yok. Bir kez eşleştirilmiş iPhone yakınken ve Wi‑Fi Arama ile gerçek cihazda deneme gerekir.

## Henüz cihazda doğrulanmayanlar

iPhone/Watch açılışı, hoparlör/mikrofon izinleri ve route seçimi, gerçek yankı önleme ve araya girme, Wi‑Fi üzerinden Windows bağlantısı, ses saati görsel eşlemesi, saat eşleme teslimi ve Telefon sistem onayı. APK/IPA bu aşamada derlenmez.
