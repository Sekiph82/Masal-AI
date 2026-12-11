# MASAL — derleme öncesi kontrol

`python Tools/check_release_prep.py` yalnızca kaynak konfigürasyonunu okur. Derleme, imzalama, kurulum veya workflow tetiklemez. `python Tools/check_idle.py` ve gerekirse Apple kaynak hazırlığını ayrı geçici çıktı dizininde çalıştırmak da paket üretmez.

- iPhone: `app.masal.ios.prototype`, minimum iOS 18 (MOSS yedeği, MAS-048). Watch: `app.masal.ios.prototype.watchkitapp`, minimum watchOS 10; eşlik eden uygulama kimliği plist ile eşleşir. `MasalInstaller` şeması paylaşılmış. Apple workflow'u yalnız elle ve **imzasız** arşiv üretmek üzere yapılandırılmış; imzasız çıktı kurulabilir IPA değildir.
- Android: `app.masal.android`; SDK 35 (minimum 26), Java 17 ve Gradle yapılandırması mevcut. Mevcut elle workflow debug APK üretir; imzalı dağıtım ihtiyacı için sahibin seçtiği Android imza yolu ayrıca belirlenmeli.
- İmzalı test için kontrol listesi: Apple takımı, hedef iPhone/Watch uygunluğu ve eşleşmesi, imzalama yöntemi, Android hedefi, hangi paketin nereye kurulacağı. Bu incelemede kimlik bilgileri, anahtarlar, cihaz seri/UDID değerleri okunmadı veya kaydedilmedi.
- Apple staging: 1.080 ifade karesi ve 24 ağız dosyası iki hedefe girmeli. Android'de 12 sessiz MP4 ve iki onaylı tek göz varyantı pakette bulunmalı. Kontroller manual workflow'a ekli, çalıştırılmadı.
- Kesin build kapısı: MAS-023 açık sahip onayı ve bağımlılıkları. Eski prototip paketi, yeni build veya bu kabulün kanıtı değildir.
