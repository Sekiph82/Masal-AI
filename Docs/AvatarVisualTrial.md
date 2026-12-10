# MASAL: LivePortrait + MuseTalk, ayrı görsel deneme

Bu deney MASAL arka ucunu, iPhone/Android/Watch uygulamalarını ve onaylı iki tek göz kırpma klibini değiştirmez. Ücretli API, ses klonlama, GitHub Actions veya uygulama derlemesi içermez.

1. **LivePortrait**: Nötr portre + nötrden başlayan örnek hareket videosu → baş/göz/yanak hareketi olan tek sessiz video.
2. **MuseTalk 1.5**: Bu video + aynı Türkçe WAV → aynı görüntü üzerinde sese uyan ağız/çene. İkinci bir yüz videosunu üstüne oynatmaz. İlk deneme modelin önerdiği 25 FPS'te yapılır; bu, MASAL'ın mevcut 30 FPS bekleme kliplerini değiştirmez.
3. **A/B**: Aynı portre, ses ve mümkünse aynı baş/göz hareketiyle mevcut Vislign çıktısını model çıktısıyla karşılaştır. /b/, /p/, /m/ kapanışlarında diş görünmemeli, açık ünlülerde ağız gerçekten açılmalı. Alt dudak, diş teli ve gözlük korunmalı. Bunlar kare kare görsel kabul ölçütleridir; FFmpeg kontrolleri bunları kanıtlamaz.

## Çalıştırma

`Tools/avatar_visual_trial.py --help` gerekli yerel girişleri ve iki ayrı Python ortamını gösterir. Model ve bağımlılıkları otomatik indirmez. İki kaynak temiz ve sabit revizyonda olmalı:
- [LivePortrait](https://github.com/KlingAIResearch/LivePortrait/tree/9b294b3d0536135442ea73cb01e6cb3ca7029dd3)
- [MuseTalk](https://github.com/TMElyralab/MuseTalk/tree/c7513c27150a86d8c11222a5058940269fd06196)

İlk gerçek çalıştırma için yerel, izinli veya sentetik bir portre, sesi olmayan örnek MP4 ve en fazla 8 saniyelik Türkçe WAV kullan. Çıktı ve kaynaklar GitHub'a konmaz. Kaynak kodlar MIT; [LivePortrait'in InsightFace model uyarısı](https://github.com/KlingAIResearch/LivePortrait/blob/9b294b3d0536135442ea73cb01e6cb3ca7029dd3/LICENSE) ve [MuseTalk'un bağımlılık koşulları](https://github.com/TMElyralab/MuseTalk#disclaimerlicense) ayrı. Bu çalıştırıcı üretim ürünü olarak model ağırlığı dağıtmaz.
