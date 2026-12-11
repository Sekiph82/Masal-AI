# MASAL: iPhone'da ses, hazır kliplerden canlı yüz

Bu dal ilk kaynak entegrasyonudur, dağıtım değildir. Üretim iPhone/saat yolu ve Android değişmez.
Tek ücretli seçenek Claude Messages API; Cloudflare Free kullanılır, ses ve video için ücretli hizmet yok.

- iPhone hedefi WhisperKit 1.1.1'i içerir. Yalnız geliştirme başlatma argümanı `--masal-cloud-preview` ile mevcut iPhone mikrofon akışı yerel Türkçe Whisper small modeline, oradan metin olarak Worker'a bağlanır. İlk hazırlık yalnız model dosyalarını indirir. Saat hedefi WhisperKit içermez.
- Worker `POST /v2/reply` yalnız `{"text":"..."}` alır; 16 KiB sınırı, cihaz yetkisi, sabit Anthropic hedefi ve yanıt başına 240 çıktı tokenı vardır. Claude anahtarı ve cihaz anahtarı Secret olmalıdır, kaynakta veya mobil pakette yer almaz. Model adı kurulumda seçilir. Bu prototipte aylık harcama kontrolü/cihaz başına hız sınırı henüz yoktur: kurulumdan önce eklenmelidir. Node testleri sağlayıcıyı taklit eder ve kota harcamaz.
- Worker Claude SSE akışını olduğu gibi iletir. iPhone önizlemesi tam yanıtı alır, mimik etiketini ayırır ve Apple'ın Türkçe sesini PCM olarak üretip mevcut ses oynatıcısına verir. Bu ilk geçişte parça parça **ses** çalma, açılış selamı, canlı video ve Watch→iPhone aktarımı bağlı değildir. Önizleme cihaz komutu veya GitHub işlemi çalıştırmaz.
- `python Tools/prepare_dh_avatars.py`: nötr/dinleme, hafif gülümseme, empatik/endişe ve ciddi için kaynak SHA ve dosya biçimini doğrular. Onaylı 10 klip ve iki göz kırpma değişmez. Açık ağızlı klipler konuşma kaynak seçimine otomatik eklenmez. Mimik profilleri henüz görsel olarak kabul edilmedi.
- `python Tools/prepare_dh_avatars.py --upstream <DH_live-checkout> --out <private-new-directory>`: yalnız pinlenmiş, değiştirilmemiş DH_live ile yerel iki aşamalı avatar paketi üretir. Önce resmi checkpoint'lerin lisans ve kaynağı doğrulanmalı ve yerelde hazırlanmalı; araç hiçbir model indirmez veya medya yüklemez. Çıktı repo dışındadır. Varsayılan yalnız nötr; diğerleri açık `--profile` ile denenir. MiniMates kullanılmaz.
- Sonraki kapılar: Nötr kaynak paketi ve Türkçe lip-sync denemesi → iPhone'da akıcı çıktı ve iptal → kilitli iPhone'dan Series 7'ye anlık teslim → ilk ses/görüntü, ağız kapanması/açılması, gözlük ve diş teli, mimik. Kilitli telefon ve saat kabulü doğrulanana kadar hazır sayılmaz. Paketleme ve canlı hizmet açma ayrı onayla.

## Silero ve MOSS: iPhone ses önizlemesi

- Yalnız `--masal-cloud-preview` akışında devreye girer. WhisperKit metne çevirir, Cloudflare'a yine yalnızca metin gider. Apple Watch model yüklemez; Android ve eski Windows akışı değişmez.
- Önce Apple `tr-TR` sesi denenir. Apple ses üretimi başarısız olursa hazır MOSS yedeği devreye girer. İptal yedeği tetiklemez. MOSS 48 kHz stereo üretir; MASAL ses çıkışına 16 kHz mono WAV verir. MAS-047, iPhone önizlemesinde gelen tam cümleleri sırayla oynatma yolunu bağlar; canlı Watch akışı MAS-034 kapsamındadır.
- Silero 256 ms pencereyle çalışır; bu pencere gerçek araya girme gecikmesi değildir. Mevcut yankı azaltma açık kalır. Model yüklenemezse, geçersiz olasılık verirse veya bekleyen veri bir saniyeyi aşarsa enerji algılamasına dönülür. Eşik ve gecikme cihazda ölçülecek; başa 250 ms tampon bırakılır.
- Bu deneme dalının iPhone deployment target'ı MOSS nedeniyle iOS 18.0; watchOS hedefi 10.0 olarak kalır. SPM ve Core ML doğrulaması için Xcode 26/macOS gerekir. Bu değişiklik paketleme onayı değildir.
- Modeller depoya eklenmez. Yalnızca test kurulumunda aşağıdaki salt model varlıklarını sabit sürümden indir. Kişisel ses veya yüz bu servislerle paylaşılmaz. Xcode şema argümanlarına kendi uygulama alanında erişilebilir mutlak yolları ver. Paketleme kararı sonrası aynı varlıklar ana bundle'a sırasıyla `silero-vad.mlmodelc` ve `MossNano` dizini olarak alınabilir.

```sh
hf download FluidInference/silero-vad-coreml --revision b419383c55c110e2c9271fa6ee0ea83d03c70d96 --include 'silero-vad-unified-256ms-v6.2.1.mlmodelc/*' --local-dir ./silero-model
hf download aufklarer/MOSS-TTS-Nano-100M-CoreML --revision fdef5dc64de5b68b126d6ff726ff32a02a783e42 --include 'GlobalDecoder.mlmodelc/*' 'LocalDecoder.mlmodelc/*' 'CodecDecoder.mlmodelc/*' config.json tokenizer_swift.json LICENSE --local-dir ./moss-model
```

- Silero modeli: `--masal-silero-model /…/silero-model/silero-vad-unified-256ms-v6.2.1.mlmodelc`. MOSS: `--masal-moss-model /…/moss-model`. Kullanıcı kaydı için encoder gerekmez; klonlama dahil değil.
- SPM sabitlemeleri: [FluidAudio](https://github.com/FluidInference/FluidAudio/tree/21da845be254c736aa7f02e68e0b5e129f8deb6f), [speech-swift](https://github.com/soniqo/speech-swift/tree/1318a06ac39b401b565f8877d48408e49c8f0c41). Alt bağımlılıklarda çift paket kimliği oluşmasın diye WhisperKit aynı 1.1.1 sürümünde eski canonical giriş adresiyle çözülür.

## Türkçe yanıt parçaları (MAS-046)

`Shared/MasalSpeechSegments.swift` cümlelerin model akışında farklı paketlere bölünmesine dayanır. Cümle noktalamasını, Türkçe kısaltmaları, sayıları ve alıntıları korur, uzun metni sözcük sınırından böler. Denetim başlığını (`MIMIK:`) ayırmak çağıranın işidir. Tamamlanma olayı alınırsa son metin bir defa okunabilir; ağ hatasında, kesmede veya yeni nesilde kalan tampon atılır.

`bash Tools/check_speech_segments.sh` yerel Swift testidir. Bu parça MAS-047 ile iPhone ses önizlemesine bağlandı. İlk cümlenin gerçek cihazda ne zaman duyulduğu ve saat aktarımı MAS-034'te kalır.


## Parçalı iPhone ses çıkışı (MAS-047)

Deneme kipinde Claude SSE olayı tamamlanmış bir cümle verince yerel TTS çalışır; bütün yanıtı bitirme olayı beklenmez. Apple Türkçe birincil, MOSS yerel yedek. Tek oynatıcıda en çok iki tampon planlanır. Konuşmaya girince bekleyen nesil iptal edilir, eski sistem callback'leri yeni yanıta dokunmaz. Eksik bağlantı veya sağlayıcı hatasında kayıp son parça okunmaz; token sınırında yarım cümle atılır. Bu değişiklik dudak hareketi, Watch aktarımı, sağlayıcının canlı yayını veya cihaz kabulü değildir. Duix ilk sürüme dahil değil.

`bash Tools/check_progressive_reply.sh` ile sentetik Claude olayları ve ses kuyruğu sayaçları derlenip test edilir. Ağ, gerçek TTS ve gerçek cihaz bu testin kapsamı dışındadır.

## DH_live Mini: nötr görüntünün çevrimdışı hazırlanması

2026-12-11: Resmî [DH_live checkpoint açıklamasından](https://github.com/kleinlee/DH_live/blob/4467e97cd97194c2c54762043cf121c6d313db12/README_en.md#checkpoint) bağlı arşivdeki SCRFD, face landmarker, DINet Mini ve LSTM modelleri yerelde alındı. Hazırlık aracı çalıştırmadan önce kaynak kodu sürümünü ve üç hazırlık dosyasının SHA-256 değerini karşılaştırır. Bunlar bu indirmede sabitlenen değerlerdir, geliştirici imzası değildir. Dış ağırlık yükleme PyTorch'un tensor-only kipindedir; model dosyaları ve çıktı GitHub'a yüklenmez.

CPU denemesi için Python 3.12, PyTorch 2.8 CPU, OpenCV, tqdm, scikit-learn, kaldi-native-fbank, PyGLM ve FFmpeg kullanıldı. Upstream kaynak dosyaları değiştirilmeden Windows'a özgü FFmpeg bayrağı Linux'ta etkisizleştirildi. Onaylı `listening.mp4` klibinden yerelde 336×336, 25 FPS bir paket üretildi: 154 sessiz video karesi, 77 poz kaydı. Orijinal 30 FPS klip değişmedi. Bu paket ağız hareketi üretmeye girdi sağlar; **Türkçe sesle konuşan video veya Watch testi değildir.**

### Duix olmadan yerel DH_live önizlemesi

Hazırlanmış nötr avatarı doğrulamak için Linux'ta GLFW 3.4, Mesa OSMesa,
PyOpenGL, CPU PyTorch, OpenCV Headless, Kaldi Native Fbank ve FFmpeg gerekir.
Bu yol bir görüntü sunucusu açmaz, model servisine bağlanmaz ve iOS SDK'sı değildir.

```sh
python Tools/render_dh_preview.py --upstream /path/to/DH_live \
  --avatar /private/dh/neutral --audio /private/turkish-16k-mono.wav \
  --out /private/masal-neutral.mp4
```

Araç yalnız sabit upstream revizyonunu ve doğrulanmış tensör ağırlıklarını
kullanır. CPython 3.12 / PyTorch 2.8 CPU ile ölçülen ilk nötr çıktı:
25 FPS, 336×336, 62 kare, 2,480 sn H.264 ve 2,479 sn AAC. Kayıtlı
Türkçe WAV çevrimdışı üretildi. Dudak kapanışı ve mimiklerin tamamı için
görsel kabul, iPhone/Watch performansı ve canlı entegrasyon bundan ayrıdır.

İkinci ölçümde, eSpeak NG 1.52.0 Türkçe sesi (hız 145, 220 ms ön sessizlik)
ile dört profil aynı koşulda karşılaştırıldı. Görüntü/ses 3,040/3,002 sn.
Motorun B (234–263 ms) ve P (1019–1054 ms) aralıklarındaki 240 ms ve
1040 ms karelerinde dudaklar aralık kaldı. 600 ms'de onaylı kaynakla
çıktı karşılaştırıldığında gözlük biçimi genel olarak korunuyordu, ancak
açık ağızda tel güvenilir seçilmiyordu. A/V toplam süre farkının bir
kareden kısa olması fonem senkronunun doğrulandığı anlamına gelmez.

Çevrimdışı, eş sesli A/B için isteğe bağlı `--delay-frames 3` seçeneği
vardır; varsayılan sıfırdır. İki cümle ve dört mimikten oluşan sekiz
çiftte ses ve kare sayısı değişmedi. Bazı B/A geçişleri iyileşti,
ancak tek sabit gecikme her P/M kapanışını düzeltmedi. Bu seçenek cihaz
uygulamasında etkin değildir.

Farklı ifadelerde kalan B/P/M açıklığı için çevrimdışı
`--closure-events /private/phonemes.txt` deneyi eklendi. İz, WAV ile aynı
saatte ve her satırda `milisaniye fonem` olarak hazırlanır; varsa öndeki
sessizlik zamanlara dahil edilir. Bu seçenek kafa/görüntü zamanını
kaydırmaz ve `--delay-frames` ile birleştirilmez. Yalnız B/P/M hareket
katsayıları yumuşakça sıfıra iner. İki Türkçe cümlenin dört profilinde
örnek kapanış aralığı yerel yüz noktası kestiriminde 0,465 pikseli
aşmadı. Ses özetleri değişmedi, A/V farkı 32–38 ms kaldı. Bu ölçüm diş
teli görünürlüğü, gerçek zamanlı çalışma veya iPhone/Watch kabulü değildir.

### Claude önizleme sınırı (yerel test, dağıtım yok)

Worker, doğrulanmış metni Claude'a göndermeden önce SQLite Durable
Object içinde bir aylık rezervasyon ve dakikalık istek hakkı alır.
Eksik ayar veya depolama hatası durumunda Claude çağrısı yapmaz.
Ayarlar: `MASAL_MAX_PER_MINUTE`, `MASAL_MONTHLY_RESERVE_MICROS` ve
`MASAL_PER_TURN_RESERVE_MICROS`. Model ve fiyat kararı verilmeden bu
değerler doldurulmamalı. İptal veya belirsiz ağ hatası krediyi otomatik
iade etmez. Dakika sınırı sabit UTC dakikasına göre işler. Bir MASAL
hesabındaki tüm önizleme talepleri aynı defteri paylaşır.

Bu defter gerçek fatura garantisi değildir. Claude token sayımı
tahminidir; gerçek aylık harcama sınırı için özel Claude workspace
üzerinde [sağlayıcı harcama sınırı](https://platform.claude.com/docs/en/manage-claude/workspaces)
ayrıca yapılandırılıp doğrulanmalıdır. Cloudflare Workers Free,
[SQLite Durable Object'i](https://developers.cloudflare.com/durable-objects/platform/pricing/)
destekler ve ücretsiz sınır aşılırsa ilgili işlemler hata verir.
Bu değişiklikle hesap, kota ve dağıtım ayarı yapılmadı.

### Apple konuşma işaretleri: gerçek sesle aynı saat

Apple, [ses ve işaret callback'lerini](https://developer.apple.com/documentation/avfaudio/avspeechsynthesizer/write(_:tobuffercallback:tomarkercallback:))
ve işaret için [tampon içi bayt ofsetini](https://developer.apple.com/documentation/avfaudio/avspeechsynthesismarker/bytesampleoffset)
belgeliyor. Bu, seçili iPhone Türkçe sesinin güvenilir B/P/M işaretleri
verdiğini veya iki callback'in tampon ilişkisinin kendiliğinden açık
olduğunu göstermez. Yerel adaptör yalnız doğrulanmış tampon eşleşmesini
16 kHz'e dönüştürür. Gerçek sesle doğrulanmadan devreye girmez.
eSpeak zaman verileri Apple sesi için kullanılmaz.

Yetkili donanım kabulünde, saat şarjda değilken ve uygulama ön plandayken,
eşleşmiş iPhone kilitli, laptop kapalı ve kulaklık bağlı değilken önce
kişisel veri içermeyen ses/karelerle saatin gerçek hoparlörünü, ilk ses
ve kareyi, iptali ve eski yanıtın dönmemesini ölç. WatchConnectivity
ile iPhone'un uyanması, kesintisiz medya aktarımını kanıtlamaz. Aktarım
ve mimik/diş teli kabulünü ayrı kaydet.

Claude önizlemesinin canlı kurulumu öncesi Console'da gerçek kuruluş,
promosyon kredisi, bitiş/yenileme tarihi ve satın alınmış kredi,
otomatik yükleme veya faturalandırmaya geçiş olasılığı doğrulanmalı.
[Abonelik kredileri](https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers)
faturalama döngüsüne bağlı olabilir; yerel UTC aylık rezervasyonu bunun
yerine geçmez. Hesap veya ödeme ayarına dokunulmadı.

Geliştirici bayrağı `--masal-watch-media-bench` her iki uçta açıkken
saat, ön planda tek kullanımlık oturumla anonim WatchConnectivity
deneyini başlatabilir. Testte 200 ms'lik sabit bir ton ve iki 16×16
renk karesi kullanılır. Kareler 20 ve 100 ms'de
[AVAudioPlayer oynatma konumuna](https://developer.apple.com/documentation/avfaudio/avaudioplayer/currenttime)
göre seçilir. Paket onayı ile çizim isteği ayrı loglanır; ikisi de gerçek
hoparlör sesi, ekrandaki ilk piksel ya da dudak senkronu kanıtı değildir.
Arka plana geçiş, kopma ve ses kesintisi sentetik oynatmayı temizler.
Bu modda gerçek konuşma başlatılmaz. Normal başlangıçta deney kapalıdır.
[Apple'ın mesaj API'si](https://developer.apple.com/documentation/watchconnectivity/wcsession/sendmessagedata(_:replyhandler:errorhandler:))
eş cihazın etkinliğine ve ulaşılabilirliğine bağlıdır; cihaz verimi
ve kilitli iPhone kabulü henüz ölçülmedi.
