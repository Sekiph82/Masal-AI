# Gerçek konuşma: davranış ve bitiş ölçütleri

- iPhone ve Android: ön planda açıldığında mikrofon iznini alın, yankı önleme ile girişi açın, açılışı aynı anda oynatın. Arka plana geçince mikrofon ve oyuncu kapanır. Apple Watch ayrı cihaz sınamasına tabidir. Saatte ekran yalnız portre; sistem izinleri ve Telefon ekranı istisna.
- Açılış: “Selam baba, naber? Seni çok özledim. Önce bana bir öpücük ver, sonra benden ne istediğini söyle.”
- Kullanıcı açılışta ya da sonraki bir yanıtta araya girerse oyuncuyu durdurun; son 250 ms giriş tamponunu koruyun. Tur numarası artırılır, eski ağ yanıtı ve eski cihaz eylemi hiçbir koşulda oynatılmaz. Oturum ve mikrofon uygulama arka plana geçince kapanır.
- Yankıyı konuşma sanmamak için cihazın yankı giderimine ihtiyacımız var. iPhone: AVAudioEngine voice processing. Android: AudioRecord VOICE_COMMUNICATION, gerekliyse AcousticEchoCanceler. Destek yoksa bunu cihazda açıkça durum olarak ele alın, sessizce “çalışıyor” varsaymayın.
- Cihaz yerel arama lakaplarını saklar. “Karıcım’ı ara” yalnız izinli eylemse sistem arama ekranına gider; numarayı AI üretemez. İsim belirsizse sesli netleştirme gerekir. Ana yüzün konuşma nötr referansı aynen kalır; duygular ve tek göz kırpma ayrı katmanlar.
- İmzalı dağıtım paketlerinden önce bir Windows canlı/provider testi, iki telefon ve bir Series 7 uçtan uca testi gerekir. Doğrulamalar: açılış selamı; izinsiz mikrofon açılmaması; açılışın ortasında araya girme; ikinci farklı soru; cevap kaçırılması veya iptali; yüzün sesle hareketi; ağ kesintisi; arama ekranı ve sistem onayı. APK/IPA derlemesini kullanıcı hazır olana kadar otomatik çalıştırmayın. Bu liste tamamlanmış işleri değil, kabul ölçütlerini tanımlar.

- MASAL proje reposunun kodunu ya da özelliklerini araştırmaz. Onay alınca GitHub Issue açar ve bağlantıyı doğru Claude Code Channels oturumuna iletir. Issue’yu okuyup projede çalışan Claude Code’dur.

## Mimik, bekleme ve dudak sırası

- Yerel işlevlerin ve durum yanıtlarının ifadesini arka uç seçer. Serbest GPT yanıtı tek bir izinli ifade döndürür: nötr, hafif gülümseme, neşe, şaşkınlık, ciddiyet, endişe veya üzüntü. İfade öncelikle MASAL'ın vereceği cevabın tonuna aittir; geçersiz veya belirsiz sonuç nötre döner.
- Açılış sesi hazırlanırken konuşmaya hazır animasyonu; normal yanıt beklerken düşünme animasyonu oynar. Beklerken 12 saniye dinleme animasyonu, sonra 3 saniye hafif gülümseme, onaylı nötr tek göz kırpma veya onaylı gülümseyen tek göz kırpma oynar. Rastgele üçlü grupta her seçenek bir kez vardır; aynı seçenek art arda gelmez. Yanıtın sonunda, varsa seçilen ifade bir kere oynar; açılışta tek göz kırpma kullanılır. Araya girme eski animasyonu/yanıtı iptal eder. Uygulama arka plandayken animasyon çalıştırılmaz.
- Konuşurken metinden yerel Türkçe ses üretilir. Vislign aynı ses dalgasını metne hizalar ve sesle aynı zaman ekseninde ağız şekilleri üretir. Cihaz kendi oynatıcısının saatini kullanır. Nötr kapalı ağız referansı korunur; B/P/M ve sessizlikte ağız kapanır. Konuşurken V4 duygu videosunun kendi ağız pozları kullanılmaz. Apple'da portre ve ağız katmanı birlikte hafifçe hareket eder, Android'de ifadeye göre kaş/baş hareketi uygulanır.
- Bu sıranın cihazda görünüşü ve gerçek sesli yanıtlarla senkronu, iPhone/Android/Watch üzerinde ayrı ayrı doğrulanmalıdır.
