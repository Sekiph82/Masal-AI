# Gerçek konuşma: davranış ve bitiş ölçütleri

- iPhone ve Android: ön planda açıldığında mikrofon iznini alın, yankı önleme ile girişi açın, açılışı aynı anda oynatın. Arka plana geçince mikrofon ve oyuncu kapanır. Apple Watch ayrı cihaz sınamasına tabidir. Saatte ekran yalnız portre; sistem izinleri ve Telefon ekranı istisna.
- Açılış: “Selam baba, naber? Seni çok özledim. Önce bana bir öpücük ver, sonra benden ne istediğini söyle.”
- Kullanıcı açılışta ya da sonraki bir yanıtta araya girerse oyuncuyu durdurun; son 250 ms giriş tamponunu koruyun. Tur numarası artırılır, eski ağ yanıtı ve eski cihaz eylemi hiçbir koşulda oynatılmaz. Oturum ve mikrofon uygulama arka plana geçince kapanır.
- Yankıyı konuşma sanmamak için cihazın yankı giderimine ihtiyacımız var. iPhone: AVAudioEngine voice processing. Android: AudioRecord VOICE_COMMUNICATION, gerekliyse AcousticEchoCanceler. Destek yoksa bunu cihazda açıkça durum olarak ele alın, sessizce “çalışıyor” varsaymayın.
- Cihaz yerel arama lakaplarını saklar. “Karıcım’ı ara” yalnız izinli eylemse sistem arama ekranına gider; numarayı AI üretemez. İsim belirsizse sesli netleştirme gerekir. Ana yüzün konuşma nötr referansı aynen kalır; duygular ve tek göz kırpma ayrı katmanlar.
- İmzalı dağıtım paketlerinden önce bir Windows canlı/provider testi, iki telefon ve bir Series 7 uçtan uca testi gerekir. Doğrulamalar: açılış selamı; izinsiz mikrofon açılmaması; açılışın ortasında araya girme; ikinci farklı soru; cevap kaçırılması veya iptali; yüzün sesle hareketi; ağ kesintisi; arama ekranı ve sistem onayı. APK/IPA derlemesini kullanıcı hazır olana kadar otomatik çalıştırmayın. Bu liste tamamlanmış işleri değil, kabul ölçütlerini tanımlar.

- MASAL proje reposunun kodunu ya da özelliklerini araştırmaz. Onay alınca GitHub Issue açar ve bağlantıyı doğru Claude Code Channels oturumuna iletir. Issue’yu okuyup projede çalışan Claude Code’dur.
