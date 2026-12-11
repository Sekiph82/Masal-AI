# MASAL — derleme öncesi kontrol

`python Tools/check_release_prep.py` yalnızca kaynak konfigürasyonunu okur. Derleme, imzalama, kurulum veya workflow tetiklemez. `python Tools/check_idle.py` ve gerekirse Apple kaynak hazırlığını ayrı geçici çıktı dizininde çalıştırmak da paket üretmez.

- iPhone: `app.masal.ios.prototype`, minimum iOS 18 (MOSS yedeği, MAS-048). Watch: `app.masal.ios.prototype.watchkitapp`, minimum watchOS 10; eşlik eden uygulama kimliği plist ile eşleşir. `MasalInstaller` şeması paylaşılmış. Apple workflow'u yalnız elle ve **imzasız** arşiv üretmek üzere yapılandırılmış; imzasız çıktı kurulabilir IPA değildir.
- Android: `app.masal.android`; SDK 35 (minimum 26), Java 17 ve Gradle yapılandırması mevcut. Mevcut elle workflow debug APK üretir; imzalı dağıtım ihtiyacı için sahibin seçtiği Android imza yolu ayrıca belirlenmeli.
- İmzalı test için kontrol listesi: Apple takımı, hedef iPhone/Watch uygunluğu ve eşleşmesi, imzalama yöntemi, Android hedefi, hangi paketin nereye kurulacağı. Bu incelemede kimlik bilgileri, anahtarlar, cihaz seri/UDID değerleri okunmadı veya kaydedilmedi.
- Apple staging: 1.080 ifade karesi ve 24 ağız dosyası iki hedefe girmeli. Android'de 12 sessiz MP4 ve iki onaylı tek göz varyantı pakette bulunmalı. Kontroller manual workflow'a ekli, çalıştırılmadı.
- Kesin build kapısı: MAS-023 açık sahip onayı ve bağımlılıkları. Eski prototip paketi, yeni build veya bu kabulün kanıtı değildir.

## Onaylı test paketi (MAS-023 → MAS-024, 2026-12-11)

- **iPhone + gömülü Watch:** `.github/workflows/ios-adhoc.yml`, elle ve yalnız depo sahibi tetikler. `identifiers` modu iki App ID'yi (`app.masal.ios.prototype`, `.watchkitapp`) HealthKit yeteneğiyle kaydeder; `build` modu `fastlane/Fastfile` ile Loop-Personal'ın ücretli ekibi ve `match-adhoc` deposuyla Ad Hoc imzalar (mevcut dağıtım sertifikası yeniden kullanılır, hiçbir sertifika iptal edilmez). `Tools/verify_masal_ipa.py` imza, profil ekibi, kayıtlı cihaz **sayısı**, HealthKit yetkisi, kullanım metinleri ve medya sayılarını denetler; UDID yazdırmaz. Çıktı yalnız 3 günlük Actions eki; TestFlight/mağaza yok.
- **Gizli ayarlar (değerleri sahip girer):** `TEAMID`, `FASTLANE_KEY_ID`, `FASTLANE_ISSUER_ID`, `FASTLANE_KEY`, `MATCH_PASSWORD` (Loop-Personal ile aynı), `MATCH_GIT_URL` (Loop-Personal depo adresi), `MATCH_GIT_TOKEN` (yalnız Loop-Personal için Contents okuma/yazma yetkili ince ayarlı jeton).
- **Android:** `android-build.yml` debug imzalı APK; SHA-256 ve commit iş özetine yazılır. Yayın anahtarı yok.
- Kurulum sahipçe yapılır ve ayrıca onaylanır; Ad Hoc paket yalnız profilde kayıtlı iPhone/Watch'a kurulur.
- iPhone kurulumu: `Tools/Masal_Yukle.bat` (Loop_Yukle ile aynı yol: Apple Devices + WSL köprüsü + `ideviceinstaller`, imza değişmez; `xtool` yeniden imzaladığı için kullanılmaz). IPA'nın SHA-256'sı ekteki `verify.txt` ile karşılaştırılır, `EVET` yazılmadan yüklenmez, cihaz kimliği dosyaya yazılmaz. Watch uygulaması iPhone'daki Watch uygulamasından kurulur.
