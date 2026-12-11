# MASAL — cihaz kabul planı

Bu plan donanım testi yapıldığı anlamına gelmez. Önce kapsam ve paket üretimi onaylanır (MAS-023), sonra imzalı test paketi (MAS-024), ardından gerçek cihazlar (MAS-025/MAS-026). Eski prototip paketi güncel kanıt değildir. Huawei dahil değil.

## Hazırlık

Her test için tarih, commit, cihaz ve OS sürümü, paket kimliği, ağ senaryosu, beklenen/görülen davranış, PASS/FAIL/BLOCKED ve kanıt yolu yaz. Telefon numarası, rehber adı, sağlık bilgisi, gerçek ses, token, imza bilgisi ve kişisel önizleme görüntüsü ekleme. Tekrar testte önceki kaydı silme. Onaylı hesabın kotasını veya ağ erişimini test koşulu olarak ayrıca kaydet.

## iPhone ve Android (iki ayrı kayıt)

| ID | İşlem | Kabul |
|---|---|---|
| PH-01 | Temiz açılış, mikrofon iznini reddet | Mikrofon kullanılmaz. Yanlışlıkla dinleme ve dış istek yok; anlaşılır izin yolu görünür. |
| PH-02 | İzin ver, uygulamayı aç | Onaylı “Selam baba, naber?…” otomatik bir kez söylenir; ana ekranda sadece Masal görünür (sistem izin/ayar ekranları hariç). |
| PH-03 | Selamın ve daha sonraki yanıtın ortasında konuş | Eski ses durur. Yeni cümlenin ilk hecesi korunur. Önceki turun sesi veya eylemi sonradan gelmez. |
| PH-04 | Ekranı arka plana al, geri dön | Mikrofon ve oyuncu bırakılır. Geç gelen ağ sonucu eylem başlatmaz; dönünce yeni tur çalışır. |
| PH-05 | “Saat kaç?” ve sonra iki yeni genel soru | Saat cihazın yerel saati, GPT kotası harcamaz. İki ayrı güncel soru, ayrı gerçek yanıt ve ayrı sesi gösterir; GPT doğrulanmadan PASS yok. |
| PH-06 | 1 dakika bekle; ardından kısa nötr ve neşeli cevap | 12+3 düzeniyle hafif gülümseme ve iki onaylı klip görünür; eski ifade tekrarlanmaz. Seste B/P/M ve duraklarda dudak kapanır, açık ağızlı V4 klibi arkada oynamaz. |
| PH-07 | Wi-Fi kaybı sırasında soru, Wi-Fi gelince yeni soru | Ağ hatası anlaşılır; eski ses ve eylem yok, yeni tur başarılı. Yanlış erişim belirteci reddedilir. |
| PH-08 | Takvim/Loop izinleri kapalı ve açık (yalnız onaylanırsa) | Rette özel veri yok. Açık halde yalnız istenen veri ve yerel görüntüleme; yazma veya GPT aktarımı yok. |

## Apple Watch Series 7 GPS

| ID | Ağ ve işlem | Kabul |
|---|---|---|
| W-01 | iPhone yakın + ev Wi-Fi; MASAL'ı aç, mikrofon onayı | Metinsiz portre, gerçek mikrofon/hoparlör. Dinleme tetikleme ve cihazın yerel saat yanıtı. |
| W-02 | iPhone uzak/kapalı + uyumlu ev Wi-Fi; önce aynı yerel saat komutu | Doğrudan özel HTTPS çalışıyorsa PASS. Arka uç erişimi ile Wi-Fi Arama ayrı kaydedilir. |
| W-03 | iPhone yakın, dış ağ | Özel telefon yolu ve Watch aktarımı gerçekten hazırsa doğrula. Başarısızsa interneti public açma; doğru kısıtı kaydet. |
| W-04 | iPhone yok, farklı Wi-Fi | Bu ilk teslimde desteklenmeyen özel arka uç senaryosu: izinli bir yol yoksa doğru “bağlanamadı” davranışı. |
| W-05 | Araya girme, ekran kilidi ve yeniden açma | Eski oyuncu ve mikrofon durur; dönüşte eski yanıt oynatılmaz. Duygu ve sesle hizalama gözle kontrol edilir. |
| W-06 | Cihazdaki “Karıcım” lakabı ve sistem Telefon ekranı | Belirsiz kişi/yanlış sözcük/“hayır” arama açmaz. “Evet ara” onayı sonrası doğru kişi için sistem ekranına geçer. Yakın iPhone ve Wi-Fi Arama senaryoları ayrı. Son arama düğmesine basmak için ayrı açık kullanıcı onayı gerekir. |

## Claude ve yayın sınırları

- Canlı görev denemesi ancak MAS-010 kapsamında repo, görev metni ve görünürlük onaylanırsa. Önce yalnız bir kontrollü Issue; gerçek ref/derleme/yayın yok.
- Paket içi kaynaklar: Apple için 12 ifade × 90 kare ve 24 ağız görseli; Android'de 12 sessiz ifade videosu. Kullanıcı isterse son aşamada repo görünürlüğünü ayrı değiştirir.
- “Test edilmeyen cihaz” eşdeğer geçiş veya tamamlanmış olarak işaretlenmez.
