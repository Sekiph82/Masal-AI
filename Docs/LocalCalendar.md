# MASAL: yerel, salt okunur takvim

Kapsam ilk tur için yalnız “Bugün takvimimde ne var?”: cihaz saat dilimindeki gün, zaman sıralı en çok beş kayıt, tüm gün için ayrı söz. Saat dışındaki alanlara ihtiyaç yoktur: açıklama, davetli, konum, URL, hesap ve eski günler alınmaz. Etkinlik ekleme/silme, hatırlatıcı ve takvim yazma yoktur. Kullanıcı takvim seçebilirse yalnız seçilen takvimler; varsayılan erişim kapalı.

- **iPhone:** EventKit'te mevcut etkinlikleri okumak için sistem tam erişim izni ister; Apple ayrı okuma-only yetki sunmaz. Bu genişliği izin ekranından önce açıkça söyle. MASAL'a yalnız etkinlik arama yeteneği ver; uygulama bu yolda hiçbir yazma işlemi çağırmaz. [Apple EventKit erişimi](https://developer.apple.com/documentation/EventKit/accessing-the-event-store).
- **Android:** Android Calendar Provider ve `READ_CALENDAR`. Örnekleri `CalendarContract.Instances` üzerinden yalnız istenen zaman aralığında sorgula; `WRITE_CALENDAR` ekleme. [Android Calendar Provider](https://developer.android.com/identity/providers/calendar-provider).
- **Saat:** İlk kapsamda gerçek takvim erişimi telefonda doğrulanır. Saat görünümü gerekiyorsa yalnız kullanıcının talep ettiği kısa cevabı iPhone'dan eşleşmiş saate iletme, ayrıca izin/cihaz testi gerektirir.
- **Veri akışı:** Genel konuşma sağlayıcısına devirden önce kesin takvim niyeti yakalanır. Yerel takvim satırları telefonda filtrelenir ve telefonun Türkçe ses çıkışından okunur. Gerçek etkinlik metni MASAL Windows servisine, GPT'ye, Claude'a veya repo/telemetriye gitmez. Çevrimdışı takvim yolu yoksa genel AI'ya sessizce düşme. Özellik açık olmadığı sürece yerel niyet sonucu veri okunmaz.
- **Kenar durumları:** Yerel gün [00:00, ertesi gün 00:00); 24 saat eklemek yerine takvim gün sınırını kullan. Gece yarısını geçen kayıt bir kez gösterilir, ardışık günler çift sayılmaz. Tüm gün kayıtları tarih olarak ele alınır; kesin saat uydurulmaz. Ardışık tekrarlar gerçek oluşumlarıyla; boş, ret ve sağlayıcı hatası birbirinden ayrı sesli yanıt verir.

Sentetik [kontrolü](../Tools/check_local_calendar.py) tarih/saat sözleşmesini sınar; EventKit/Android uygulaması veya gerçek veri izni kanıtı değildir. Fiilî izin isteme ve uygulamaya entegrasyon, sahibin açık kararı olmadan yapılmaz.

## Uygulama (MAS-019, 2026-12-11)

- Sahip onayı: iPhone EventKit tam okuma izni ve Android `READ_CALENDAR`; yalnız bugün, yalnız telefonda, yazma yok.
- Niyet: aynı kesin ifade listesi `Backend/masal_server.py` (`CALENDAR_REQUESTS`), `Shared/MasalLocalCalendar.swift` ve `Android/.../CalendarDay.java` içinde; örnekler `Tools/Tests/calendar_cases.json`. Windows yolu yalnız “Takvimine bakıyorum.” ve `{"type":"local_calendar_today"}` döndürür; yapay zekâ çağrılmaz, etkinlik satırı sunucuya gelmez. iPhone yerel önizleme yolunda niyet, metin buluta gitmeden telefonda yanıtlanır.
- Ayar: “Takvim okuma” varsayılan kapalı (iOS `@AppStorage`, Android `masal_features`). Kapalıyken izin istenmez ve takvim okunmaz; “Takvim okuma kapalı” denir. İzin reddi, boş gün ve sağlayıcı hatası ayrı cümlelerdir.
- Okuma: Android `Instances.query` yalnız başlık/başlangıç/bitiş/tüm gün sütunları, görünür takvimler; iOS `predicateForEvents`, sistemde görünen takvimler. Ayrı takvim seçimi bu turda yok. Ses: iPhone Apple Türkçe sesi, Android `TextToSpeech` tr-TR. Saat: yalnız “Takvim yalnız telefonda okunur.”
- Doğrulama: `py -3 Tools/check_calendar_bridge.py` (JDK 11+; Android sözleşmesi + liste eşliği + salt okunur bağlantı), macOS'ta `Tools/check_calendar_bridge.sh` (Swift sözleşmesi). Gerçek cihazda izin, ret ve sesli okuma imzalı paket gerektirir.
