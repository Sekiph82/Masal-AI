# MASAL AI — Görev planı

Eski numaralar için [görev numarası eşleştirmesi](Docs/TaskIdMigration.md).

Kapsam: Windows arka ucu, iPhone, Android ve Apple Watch Series 7. Huawei, Claude API dışındaki ücretli servisler, ses klonlama ve repo içeriğini MASAL'ın doğrudan okuması kapsam dışı. Build workflow'ları manuel kalır. Kullanıcı ayrıca onaylamadan yeni IPA/APK, gerçek arama, canlı proje görevi, harcama veya ağ erişimi açılmaz. Mevcut onaylı medya yeniden üretilmez.

**Çalışma kuralı:** Milestone → sprint → görev sırası önceliktir. Bağımlılıkları tamamlanmış ilk OPEN işi seç; tek seferde bir iş üstlen. Tamamlanma ölçütüne kanıt yoksa DONE yazma. İzin gerekiyorsa OWNER APPROVAL, dış engel varsa BLOCKED yaz ve engeli / açılma koşulunu belirt. Bağımsız sıradaki işe geç. Kabul testi kullanıcıya aitse kod ve canlı test ayrı tutulur. [Çalıştırma kuralları](Docs/TaskQueue.md).

## M1 — Avatar ve ses deneyimi

### Sprint 1.1 — Animasyon politikası ve onaylı içerik

#### MAS-001 — Onaylı iki tek göz kırpmayı bekleme sırasına al
- Status: DONE
- Depends: -
- Work: `Preview/Tek_Goz_Notr.mp4` ve `Preview/Tek_Goz_Gulumseme.mp4` dosyalarını doğrudan kullan. Sağ/sol için yeni klip üretme; iki varyant nötr ve gülümseyen. V4'ün onaylı on ifadesini değiştirme. Android ve iOS/watchOS kaynak hazırlığına varyantları bağla.
- Acceptance: 12 sn dinleme → 3 sn karışık seçim (hafif gülümseme, nötr tek göz, gülümseyen tek göz) → yeniden dinleme. Üçlü torbada her aday bir kez ve aynı klip art arda değil. Açılış/düşünme/yanıt sırası ve araya girme önceliği değişmez. İki mevcut kaynak hash'i ve paketleme öncesi medya kontrolleri doğrulanır; APK/IPA üretilmez.
- Evidence: 2026-12-08 DONE: İki mevcut Preview kaynağı değişmedi; ikisi de 30 FPS/90 kare. Apple 1080 ifade karesi ve 24 ağız yaması üretti; Android seçiminde 6400 rastgele torba geçti. Açılış/konuşma değişmedi; cihaz derlenmedi.

#### MAS-002 — Animasyon ve kaynak sözleşmesi için otomatik test
- Status: DONE
- Depends: MAS-001
- Work: İzinli klip kimlikleri, kaynak eşleşmesi, süre ve kare sayısı için tekrar çalıştırılabilir test yaz. Sabit rastgele tohumlarla torba sırasını, sınırda tekrar olmamasını ve üç adayın kapsanmasını doğrula. Düşünme, konuşma ve görünmezken bekleme hareketini durdur.
- Acceptance: Hatalı isim veya eksik medya testte belirgin hata verir; iki göz kırpma için ayrı kayıt vardır. 12+3 zaman politikası üç platformda aynı, sessizlikte şaşkınlık/kızgınlık seçilmez. Sonuç build gerektirmeden ölçülür.
- Evidence: 2026-12-08 DONE: Tools/check_idle.py: 12 medya akışı ve SHA geçti, Android 6400 tohumlu torba geçti; Apple kaynak ve süre kontrolü geçti. Swift test komutu hazır, bu ortamda Swift çalışmadı; cihaz kanıtı MAS-025/MAS-026.

#### MAS-003 — Önceden eklenmiş mimik ve dudak altyapısı
- Status: DONE
- Depends: -
- Work: Arka uç ton etiketini ve yerel komut ifadesini seçer. Ses çalarken kapalı ağızlı nötr portre üzerinde Vislign ağız şekilleri kullanılır; ifade klibi yanıt sonrasında tek kez gösterilir.
- Acceptance: Kod, V4 kaynak hazırlığı ve temel testler mevcut; cihazda gözle doğrulama MAS-025 ve MAS-026 kapsamındadır.
- Evidence: `ca3d461`; V4 hazırlığı 900 kare ve 24 ağız görseli; 15 Python + 3 köprü testi.

### Sprint 1.2 — Konuşma ve dudak doğruluğu

#### MAS-004 — Türkçe tanımayı gerçek konuşma örnekleriyle ölç
- Status: BLOCKED
- Depends: -
- Work: Açık lisanslı gerçek Türkçe seslerden bir örnek seti ve ayrı "Saat kaç?", "Karıcım ara", "Evet ara" ve benzer ama geçersiz kısa komut seti için tekrarlanabilir bir ölçüm aracı kur. Kişisel ses kaydetme veya paylaşma; sentezlenmiş örnekleri gerçek konuşmaya katma. Önce kurulu modeli ölç, daha iyi çevrimdışı adayları aynı veriyle kıyasla.
- Acceptance: Kaynak ve lisans, model sürümü, tutulan örnek sayısı, doğru komut, yanlış eylem adayı ve gecikme yayımlanabilir özetle kaydedilir. Hedef belirlenmeden "güvenilir" denmez; arama onayı korunur.
- Evidence: Canlı Windows “Saat kaç?” geçti; üç yapay saat örneği tanınmadı. Bunlar farklı testler. | 2026-12-08 BLOCKED: 24 gerçek FLEURS kaydı ölçüldü: small %14,04, tiny %38,01 WER (VAD açık). Araç ve sonuç Docs/TurkishSTT.md. Açılma koşulu: izinli gerçek kısa komutlar ve benzer negatifler; mevcut veri arama kabulünü karşılamaz. Üretim modeli değişmedi.

#### MAS-005 — Lakap ipucunu çevrimdışı ve eş koşullarda ölç
- Status: DONE
- Depends: -
- Work: Kısa komut ölçümü ile canlı komut sınıflandırmasına aynı ayrıştırıcıyı kullandır. Aynı model, ses ve çözümleme ayarlarıyla ipucusuz/ipuculu A/B seçeneği ekle. Saat, arama, onay ve diğer cümleleri ayrı say; yanlış arama adayı ile yanlış onay adayını ayır.
- Acceptance: Boşluk, noktalama, yanlış lakap ve geçersiz onay testi geçer. A/B seçeneği yalnız ölçümde çalışır; canlı ayarlar, onay ve gerçek ses kabul şartı aynen kalır. Cihaz derlemesi, arama ve dış sağlayıcı yok.
- Evidence: Henüz test edilmedi. | 2026-12-09 DONE: 29 Python testi geçti. Aynı small modeliyle 6 FLEURS kaydında 4 A/B koşulu çalıştı; yanlış arama veya onay adayı yok. Hedef kısa komut 0: MAS-004/MAS-016 kabulü değişmedi, canlı ipucu açılmadı.

#### MAS-006 — Vislign zaman çizelgesi sözleşmesini test et
- Status: DONE
- Depends: -
- Work: En az iki farklı Türkçe yanıtın yerelde üretilen gerçek WAV çıktısını aynı metne hizala; cue sıralaması, PCM süresi ve MBP/rest kapanışı için otomatik kontroller ekle. Çakışan, taşan ve bilinmeyen şekilleri güvenli ele al.
- Acceptance: Başlangıç ve bitişler ses süresinde, V4 açık ağız klibi konuşmaya karışmıyor, sessizlikte ve B/P/M seslerinde ağız kapalı. Dinamik WAV kanıtı canlı cihaz görüntüsü olarak sayılmaz.
- Evidence: Windows açılış yanıtı 9,54 sn ve 75 cue verdi. | 2026-12-08 DONE: 22 servis testi geçti. İki yeni Türkçe WAV (2,490 ve 3,042 sn): 23/29 hizalı ağız işareti, ikisinde de 5 MBP. Aralıklar ses içinde, çakışmasız, kapanışlar sıfır. qa_visemes.py ile tekrar üretilebilir; donanım testi değil.

#### MAS-007 — Türkçe sesi ve mimiği bağımsız test et
- Status: DONE
- Depends: MAS-006
- Work: Windows çevrimdışı iki farklı yanıtla ses, hizalama ve ton etiketini kontrol et. En az bir nötr bilgi ve bir olumlu/üzücü senaryoda etiket → bir kez oynayan mimik ve nötr geri dönüşü doğrula. Eğer görüntü için sadece masaüstü önizleme varsa bunu açık yaz.
- Acceptance: Hazır klip iki dinamik yanıtın yerine geçmez. Aynı sesin süre/viseme eşleşmesi, model olmadan yerel komut ve erişilemeyen sağlayıcıda nötr davranış belgelenir.
- Evidence: 2026-12-08 DONE: Windows eSpeak+Vislign: nötr 3,569 sn/26 işaret; neşeli 2,565 sn/19 işaret; yapay sağlayıcı hatasından sonra kotasız saat 1,42 sn/9 işaret. Sesler yeni ve farklı; GPT/Claude ve görsel donanım testi yok.

## M2 — Sağlayıcılar ve Windows servisi

### Sprint 2.2 — Claude Channels ve Issue teslimi

#### MAS-008 — Yerel Channels gidiş dönüşünü belgeye bağla
- Status: DONE
- Depends: -
- Work: Ücretli API olmadan abonelik oturumunda izole yerel kanalda mesaj ve Issue okuma yanıtını doğrula.
- Acceptance: Kanaldan cevap ve yetkili bir test Issue'sundan doğru kod alınır; repo düzenleme/derleme yoktur.
- Evidence: KANAL OK ve PackLab #179 → MASAL-ISSUE-670990. Mobil cihazdan canlı göreve eşdeğer değil.

#### MAS-009 — MASAL → GitHub Issue → Claude alımını sahte uçlarla sınat
- Status: DONE
- Depends: MAS-008
- Work: Test ortamında konuşma metniyle repo ve iş seçimi, görünürlük uyarısı, “başlat” onayı, tekrar denemede aynı Issue ve doğru proje kanalına dönüşü HTTP düzeyinde sınat. Başka repo içeriğini MASAL'a okutma.
- Acceptance: Onaysız yazma yok, tekrar Issue yok, iptalde işlem yok, kanal hatasında aynı Issue kimliği korunur. Test gerçek Issue/Claude görevi yaratmaz.
- Evidence: Birim düzeyinde önizleme, iptal ve tekrar testleri mevcut. | 2026-12-08 DONE: Gerçek localhost HTTP + sahte GitHub/Claude testleri geçti. Yanlış oturum, görünürlük değişimi ve iptal yazmadı; tekrar aynı Issue kimliğini doğru projeye verdi. Harici servis çağrılmadı.

#### MAS-010 — Bir canlı abonelik görevini doğrula
- Status: DONE
- Depends: MAS-009
- Work: Kota yenilendiğinde izin verilen test reposunda zararsız görev metni ve görünürlüğü kullanıcıya göster. Onaydan sonra tek test Issue'su aç ve linkin beklenen Claude oturumuna ulaştığını doğrula. Canlı edit, commit, merge veya build yetkisi verme.
- Acceptance: Açılma koşulu: test repo/görev/onay ve kullanılabilir Claude kotası. Tek Issue, bir kanal alımı, doğru repo ve işlem sınırı; sahte uç kanıt sayılmaz.
- Evidence: Beklenen sahip kararı: canlı Issue metni, test deposu ve kullanılabilir Claude kotası. | 2026-12-11 OPEN: Sahip onayı (sohbet): test deposu Sekiph82/FormuLab, tek Issue metni 'projenin şu anki durumunu özetle'. Yalnız tek Issue + kanal alımı; edit, commit, merge, build yetkisi yok. Claude kotası kullanılabilir olduğunda çalıştırılır. | 2026-12-11 DONE: Canlı: Sekiph82/FormuLab#20 tek Issue (herkese açık, yorum yok, gövde SHA-256 7cb7a5b2… değişmedi), üretim GithubIssueRegister+ChannelProjectJobs ile; STT atlandı, metin elle onaylandı. 1. kanal teslimi: alıcı Claude gh çıktısını cp1252 çözdü (1200c6c0…, yerelde yeniden üretildi), doğru şekilde blocked dedi. Düzeltme: kanal mesajına ham UTF-8 node özet komutu (e67682d). 2. teslim aynı Issue/iş 85d978b7 ile: channel_accepted, özet eşleşti, report_masal done; FormuLab'da yalnız okuma, dosya/commit/yorum yok. Backend 30/30 test.

## M3 — Özel bağlantı ve cihaz işlevleri

### Sprint 3.1 — Bağlantı ve güvenli hata durumları

#### MAS-011 — Windows yerel kurulum ve kullanılabilirlik ön kontrolü
- Status: DONE
- Depends: -
- Work: Mevcut yerel Python, ses modeli, eSpeak, hizalayıcı ve HTTPS ayarlarını kontrol eden rapor üret. Varsayılan olarak yalnız localhost; yapay zekâ çağrısı, mikrofon, özel anahtar gösterimi ve yükleme yok. PC uyku/kapalı durumunu ayrı engel olarak kaydet.
- Acceptance: Yeniden çalıştırma aynı sonucu verir, eksik bileşenler ayrı gösterilir. Sertifika anahtarı depoya girmez; arka planda servis kurmak ön kontrolün işi değildir.
- Evidence: `bd09515` yerel ses denetimi var; kalıcı servis kurulumu doğrulanmadı. | 2026-12-08 DONE: Windows ön kontrolü geçti: Python 3.12, yerel Whisper, eSpeak ve MMS bulundu. Bu oturumda cihaz belirteci ve TLS verilmedi; uyku/uzak erişim ölçülmedi. Servis başlatılmadı.

#### MAS-012 — Özel erişim yöntemini güvenlice seç
- Status: DONE
- Depends: MAS-011
- Work: iPhone/Watch ve Android için LAN ve internete port açmadan özel erişim alternatiflerini karşılaştır. Watch Series 7 GPS için telefon yakında ve yalnız Wi‑Fi senaryolarını ayır. Sertifika güveni, cihaz belirteci, uç nokta ve iptal/yeni eşleştirme şartlarını yaz.
- Acceptance: Mevcut cihazlarla uyumlu en az bir yol ve doğrulama adımları belirlenir. Bu görevde firewall, yönlendirici, VPN veya DNS değişmez; doğrudan internet açılmaz.
- Evidence: 2026-12-08 DONE: Docs/PrivateConnectivity.md: önce güvenilen ev LAN HTTPS, sonra telefonlar için özel Tailscale Serve önerisi; saat için dört bağlantı senaryosu ve iPhone aktarması ayrı. Ağ ayarı değiştirilmedi.

#### MAS-013 — Özel erişimi etkinleştir ve iptali test et
- Status: DONE
- Depends: MAS-012
- Work: Seçilen yöntem, etkilenen hesaplar ve portlar gösterildikten sonra yalnız onaylanan cihazlarla eşle. Doğru anahtar/yanlış anahtar, erişim iptali, dış ağ, kopma ve yeniden bağlanmayı doğrula. Kayıtlar token/telefon numarası içermesin.
- Acceptance: Açılma koşulu: kullanıcının dar kapsamlı ağ/eşleştirme onayı. Servis internete doğrudan açık değil ve iptal edilince erişim kesilir.
- Evidence: Beklenen sahip kararı: seçilecek özel erişim yöntemi ve cihaz eşleştirme izni. | 2026-12-11 OPEN: Sahip onayı (sohbet): ev LAN HTTPS + dış ağ için özel Tailscale Serve (Funnel ve genel port yok). Yalnız sahibin onayladığı cihazlar eşlenir; hesap/port bilgisi uygulamadan önce gösterilir. | 2026-12-11 DONE: Tailscale Serve (yalnız tailnet, Funnel/port yönlendirme yok) masal-host → 127.0.0.1:8047; LAN CA sahip kararıyla kapsam dışı. Gerçek MASAL auth katmanı (access_probe.py) Windows'tan tailnet HTTPS: doğru anahtar 200, yanlış 401, sertifika geçerli. iPhone ve Android: ev Wi-Fi ve hücresel 501 (servise ulaştı); Tailscale kapalı: iPhone ERR_NAME_NOT_RESOLVED, Android NXDOMAIN; genel DNS'te adres yok. iPhone konsoldan kaldırıldı: girişsiz erişim yok, yeniden girişte 501. Uygulama içi davranış MAS-025/026'da. Deneme servisi kapatıldı, anahtar dosyası silindi.

#### MAS-014 — Zayıf bağlantı ve geç yanıtları sınat
- Status: DONE
- Depends: -
- Work: Sahte ağla zaman aşımı, yeniden deneme, eski yanıtın ses veya eylem başlatamaması, yinelenen tur ve yanlış token durumunu iOS/watchOS/Android akışlarında kontrol et.
- Acceptance: Başka oturuma veri gitmez; yanlış token reddedilir; ağ gelince yeni yerel tur cevaplanır; eski ses/eylem asla oynatılmaz. Gerçek cihaz kesinti kanıtı ayrıca MAS-026'te.
- Evidence: `bd09515` arka uç sağlayıcı hatası/yerel saat/eskimiş tur testi geçti. | 2026-12-08 DONE: 27 Python testi, gerçek localhost zaman aşımı ve yeni tur, eski/tekrar yanıt ve yanlış token kontrolleri geçti. Android Java nesil testi geçti, Apple kaynak korumaları doğrulandı; Swift çalıştırma ve gerçek bağlantı kesintisi cihaz kabulünde kaldı.

### Sprint 3.2 — Saat, arama, takvim ve Loop

#### MAS-015 — Yerel saat ve arama onayı kodunu kaydet
- Status: DONE
- Depends: -
- Work: Saati cihazın saat diliminde ve kotasız söyle. “Karıcım ara”dan sonra “Evet ara” onayı iste. Rehber eşleşmesi cihazda, AI tarafından numara tahmini yok.
- Acceptance: Windows sesli saat canlı geçti; kod ve arka uç testleri geçmiş. Gerçek cihaz araması bu görevin ölçütü değil.
- Evidence: `c33a7ef`, `c80a51a`; Windows'ta kullanıcı “Saat kaç?” dedi ve sesli yanıtı doğruladı.

#### MAS-016 — Arama komutunun kişi ve onay güvenliğini genişlet
- Status: OPEN
- Depends: MAS-004, MAS-015
- Work: Tanıma ipucunu arama bağlamıyla sınırla. Benzer lakap, olumsuz cümle, zaman aşımı ve yanlış oturumda onayın geçersizliğini test et. Sessiz çağrı veya sistem adımını atlama yok.
- Acceptance: Doğru lakap ancak açık “Evet ara” sonrasında Telefon ekranına aktarılır; farklı kişi, süresi dolmuş onay ve araya girme arama üretmez.
- Evidence: Sunucu birim testleri var; mobil ve akustik doğrulama açık.

#### MAS-017 — Takvimde önce salt okunur işlevi tasarla
- Status: DONE
- Depends: -
- Work: “Bugün takvimimde ne var?” örneği için iPhone ve Android'de sistem izniyle sadece gerekli gün/saat aralığını oku. İzin yoksa anlaşılır sesli hata; Windows/AI sağlayıcısına özel ayrıntı gönderme. Etkinlik oluşturma/değiştirme ayrı kapsam.
- Acceptance: Sahte kayıtlarla saat dilimi, gün değişimi, boş takvim ve izin reddi geçer. Gerçek kişisel takvim okuma için ayrıca kullanıcı onayı ve cihaz testi gerekir.
- Evidence: 2026-12-08 DONE: iOS tam izin/Android READ_CALENDAR ayrımı, dar veri akışı ve izin sınırı tasarlandı. Üç sentetik izin, gün sınırı ve yaz saati testi geçti. Gerçek takvim okunmadı veya izin açılmadı.

#### MAS-018 — Loop için yalnız görüntüleme yolunu tasarla
- Status: DONE
- Depends: -
- Work: Var olan Loop/Nightscout düzenine uygun, yalnız görüntüleme amaçlı en az izin ve veri kaynağını belirle. Güncellik, birim, veri yok ve bağlantı kesildi davranışını sentetik verilerle tasarla. Doz, bolus veya sağlık kararı kapsam dışı.
- Acceptance: Yazma veya doz ucu yok. Gerçek hesaba bağlanmak, sağlık verisi okumak ve cihazda göstermek ayrıca sahibin onayı ve kaynak doğrulaması ister.
- Evidence: 2026-12-08 DONE: Okuma-only Nightscout tasarımı; kaynak, birim, zaman, bağlantı ve veri yok/eskilik sözleşmesi iki sentetik testle sınandı. Gerçek kayıt, hesap veya doz işlevi yok.

#### MAS-019 — İzinli takvim okumasını telefona bağla
- Status: BLOCKED
- Depends: MAS-017
- Work: Onaydan sonra iPhone'da EventKit, Android'de yalnız READ_CALENDAR ile bugünkü etkinlikleri cihazdan oku. Dar kapsamlı tarih filtresi ve yapay zekâya gitmeden yerel Türkçe ses. Üçüncü taraf verisini loglama, oluşturma/değiştirme yapma.
- Acceptance: Açılma koşulu: iOS'un geniş okuma izni ve Android'in okuma izni için açık kullanıcı kararı. Gerçek cihazda izin reddi, seçilen takvim ve yapay zekâya aktarılmama doğrulanır.
- Evidence: Tasarım MAS-017; canlı erişim onayı henüz yok. | 2026-12-11 OPEN: Sahip onayı (sohbet): iPhone EventKit tam okuma ve Android READ_CALENDAR. Yalnız bugünün etkinlikleri, cihazda okunur, yapay zekâya gitmez, oluşturma/değiştirme yok. | 2026-12-11 BLOCKED: Kod tamam: sunucu kesin niyette yalnız local_calendar_today eylemi döner (AI çağrısı yok); iPhone önizleme yolu niyeti buluttan önce yanıtlar; iPhone EventKit/Android Instances yalnız başlık+saat, bugün, görünür takvimler; varsayılan kapalı ayar, ret/boş/hata ayrı Türkçe cümle, yerel TTS, saat yalnız uyarı. Kanıt: check_calendar_bridge (Java 6 özet, 16 niyet, sunucu/Java/Swift listeleri aynı, WRITE yok), Backend 31/31, Android kaynakları android-37 jar ile javac. Swift derlenmedi (Windows). Açılma koşulu: imzalı paketle (MAS-023/024) gerçek iPhone ve Android'de izin ver/ret, sesli okuma ve sunucuya veri gitmediği kontrolü; macOS'ta check_calendar_bridge.sh. | 2026-12-11 OPEN: CI kanıtı ekleniyor | 2026-12-11 BLOCKED: 2026-12-11 GitHub Actions watch-build run 48815370277 (commit 1cdb836, macos-26, Xcode 26.6, imzasız): Swift sözleşme kontrolleri (takvim 6 özet/16 niyet, Loop 9 özet/15 niyet) ve iPhone+Watch arşivi geçti. Gerçek cihaz kanıtı hâlâ yok; açılma koşulu aynı (imzalı paket MAS-023/024).

#### MAS-020 — Loop okuma kaynağını kullanıcı onayıyla bağla
- Status: BLOCKED
- Depends: MAS-018
- Work: Kullanıcı onaylı ve gerçekten veri alan kaynak doğrulandıktan sonra yalnız en yeni glikoz kaydını cihazdan oku. Kaynak, birim, güncellik kontrolü ve veri yok durumu; tedavi/doz/yazma yok.
- Acceptance: Açılma koşulu: kaynak ve salt okunur erişim için açık onay. Yetki iptalinde okuma durur; eski kayıt yeni diye gösterilmez; veri AI sistemlerine gitmez.
- Evidence: Tasarım MAS-018; gerçek kaynak ve yetki belirlenmedi. | 2026-12-11 OPEN: Sahip onayı (sohbet): yalnız iPhone/Watch HealthKit Kan Glikozu okuma izni; yazma izni yok. Kaynağı Loop (com.C8NYQF627W.loopkit.Loop) olan en yeni örnek, mg/dL, 15 dk'dan eskiyse 'güncel değer yok'. Nightscout yok; Android Dexcom Share kapsam dışı. Loop ajanı: G7 her 5 dk, Loop Health yazma izni sahipçe kontrol edilecek. | 2026-12-11 BLOCKED: Kod tamam: sunucu kesin niyette yalnız local_glucose_latest eylemi (AI yok, değer gelmez); iPhone önizleme niyeti buluttan önce yanıtlar; iPhone/Watch HealthKit yalnız okuma (toShare boş), kaynak com.C8NYQF627W.loopkit.Loop, mg/dL, >15 dk değer söylenmez, gelecek/geçersiz ayrı, varsayılan kapalı ayar, cihazda Türkçe ses; entitlements+NSHealthShareUsageDescription; Android yalnız uyarı. Kanıt: check_local_glucose (9 özet, 15 niyet, listeler aynı, yazma yok), Backend 32/32, Android javac. Swift derlenmedi (Windows). Açılma: imzalı paketle (MAS-023/024) gerçek iPhone/Watch'ta izin ver/iptal, Loop'un Sağlık'a yazdığı ve değerin sunucuya gitmediği kontrolü; macOS check_local_glucose.sh. | 2026-12-11 OPEN: CI kanıtı ekleniyor | 2026-12-11 BLOCKED: 2026-12-11 GitHub Actions watch-build run 48815370277 (commit 1cdb836, macos-26, Xcode 26.6, imzasız): Swift sözleşme kontrolleri (takvim 6 özet/16 niyet, Loop 9 özet/15 niyet) ve iPhone+Watch arşivi geçti. Gerçek cihaz kanıtı hâlâ yok; açılma koşulu aynı (imzalı paket MAS-023/024).

## M4 — Cihaz kabulü ve dağıtım

### Sprint 4.1 — Derleme öncesi kabul kapısı

#### MAS-021 — Cihaz test planı ve yerel kontrol listesi
- Status: DONE
- Depends: -
- Work: iPhone, Android ve Series 7 için ayrı matriste açılış, araya girme, mikrofon izni, arka plan, ekranın metinsiz kalması, ses çıkışı, iki cevap, mimikler ve ağ kopması senaryolarını yaz. Sürüm, sonuç ve kanıt alanı olsun.
- Acceptance: Kod incelemesi/masaüstü testleri donanım kabulüyle karıştırılmaz. Arama senaryoları telefon yakın ve Wi‑Fi Arama olarak ayrı, arama başlatmadan ekran açılması ayrıca ölçülür.
- Evidence: 2026-12-08 DONE: Docs/DeviceAcceptance.md: iPhone ve Android için 8 senaryo, Watch için 6 senaryo, ayrı ağ/Telefon ve kanıt formatı. Gerçek cihaz test edilmedi.

#### MAS-022 — İmza ve derleme ön hazırlığını kontrol et
- Status: DONE
- Depends: -
- Work: iPhone/Watch paket kimlikleri, eşleşme, 12 kliplik kaynak planı, imza gereksinimleri ve Android SDK beklentilerini kontrol et. Anahtarları/logları veya kişisel medyayı yeniden paylaşma. CI tetiklerinin manuel kaldığını kontrol et.
- Acceptance: Gerçek build veya dağıtım olmadan eksik araç/cihaz ve onayların listesi hazır. IPA/APK bu görevde çıkmaz.
- Evidence: 2026-12-08 DONE: İki Apple kimliği, Watch eşleşmesi, paylaşılmış şema, Android SDK ve yalnız manuel workflow kaynakları doğrulandı. Android paket kaynak kontrolü genişletildi. Gerçek imzalama, Xcode/Gradle build ve kurulum yapılmadı.

#### MAS-023 — İlk imzalı test paketi için sahip onayı
- Status: DONE
- Depends: MAS-002, MAS-007, MAS-010, MAS-013, MAS-014, MAS-017, MAS-018, MAS-021, MAS-022
- Work: Code-complete kapsamını, açık cihaz risklerini ve imzalama/kurulum hedeflerini kullanıcıya sun. Onaysız GitHub Actions çalıştırma, yayınlama, IPA/APK oluşturma veya cihazdaki uygulamayı değiştirme.
- Acceptance: Bağımlılıklar doğrulanmış ya da kapsam dışı bırakılması açıkça onaylanmış; iPhone/Watch ve Android için test paketi üretimine kullanıcı açık onay vermiş.
- Evidence: Derleme bekletiliyor. | 2026-12-11 OPEN: 2026-12-11 sahip onayı: MAS-004/016/019/020 cihazda doğrulanmak üzere ertelendi; bu bağımlılıklar MAS-023'ten çıkarılıp MAS-027'ye eklendi. | 2026-12-11 DONE: 2026-12-11 sahip onayı (sohbet): ilk test paketi üretilsin; MAS-004/016/019/020 açık kalır, cihazda doğrulanır (MAS-027'ye bağlandı). iPhone+gömülü Watch: Ad Hoc, Loop-Personal ile aynı ücretli Apple ekibi (fastlane match); Apple anahtarlarını sahip GitHub gizli ayarlarına kendisi ekler. Android: debug imzalı APK. Teslim yalnız GitHub Actions eki (3 gün), SHA-256+sürüm kaydı; kurulum sahipçe. TestFlight/mağaza/yayın yok.

### Sprint 4.2 — Paket, cihaz testi ve son teslim

#### MAS-024 — Onaylı test paketlerini üret
- Status: DONE
- Depends: MAS-023
- Work: Onaylı imza ve hedef cihaz için Windows/GitHub yolu üzerinden iPhone + gömülü Watch paketi ve Android APK üret. Hazırlanan 12 animasyon ve 24 ağız görselinin Apple'a, ilgili kaynakların Android'e girdiğini doğrula.
- Acceptance: Paketler imzalı, SHA ve sürüm kayıtlı, yalnız onaylı konuma teslim edilir. Kurulumu veya dağıtımı ayrıca onaylanmamışsa başlatma.
- Evidence: 2026-12-11 DONE: 2026-12-11: iPhone+gömülü Watch Ad Hoc IPA: watch-build.yml mode=adhoc run 48826306146 (commit 015c3f2, Xcode otomatik imza, ekip anahtarı): ARCHIVE/EXPORT OK; verify_masal_ipa: 0.1.0 (1) iPhone+Watch, profillerde 2/2 cihaz, bitiş 2027-12-11, imza+HealthKit okuma yetkisi+kullanım metinleri+1080 kare/24 ağız/90 Watch karesi OK; SHA-256 e26b57738324bbed3f1496d40e17192e27e7446355e72c14faa925c040c4472b. App ID'ler HealthKit ile kaydedildi (run 48826047864). Android debug APK run 48821404353 (commit a98163d) SHA-256 95cd147c9704d4e6cc61fb29cdcf39b1aeba785ad62944fd0f58395836e6bf30, 12 MP4+2 göz kırpma kontrolü OK. Teslim yalnız 3 günlük Actions eki. Kurulum yapılmadı.

#### MAS-025 — Telefonlarda açılış, ses, yüz ve araya girme
- Status: OPEN
- Depends: MAS-024
- Work: iPhone ve Android'de onaylı selam, eşzamanlı dinleme, barge-in, baş hecesi, iki yeni yanıt, mimik/iki göz kırpma varyantı ve arka plana geçince mikrofonun kapanmasını cihaz üstünde ölç.
- Acceptance: Telefonlar ayrı ayrı kabul edilir; gerçek hoparlör, mikrofon, tutarlı yüz ve MBP kapanışı kanıtlanır. Kullanıcı sesi dışarı gönderilmez veya test kaydı tutulmaz.
- Evidence: -

#### MAS-026 — Series 7, Wi‑Fi Arama ve kesinti kabulü
- Status: OPEN
- Depends: MAS-024, MAS-013
- Work: Series 7'de metinsiz yüz, gerçek mikrofon/hoparlör, Claude API yanıt akışı, özel erişim kopması ve yeniden bağlantı, yakın iPhone ve yalnız Wi‑Fi Arama senaryolarını test et. Kişiyi ve eylemi sesle/doğru ekranda doğrula.
- Acceptance: Gerçek kişiye arama yalnız açık ayrı kullanıcı onayıyla. Yanlış kişiyi aramaz; eski cevap oynatılmaz; Watch ve telefon yolları ayrı kanıtlanır.
- Evidence: -

#### MAS-027 — Kullanıma hazır teslim ve açık riskleri kapat
- Status: OPEN
- Depends: MAS-025, MAS-026, MAS-004, MAS-016, MAS-019, MAS-020
- Work: Sürüm, imza, hangi cihazların geçtiği, geri alma, özel eşleştirme ve kullanım adımlarını teslim et. Repo görünürlüğü, App Store veya otomatik yükleme gibi son onayları varsayma.
- Acceptance: Kabul kanıtı ve bilinen sınırlamalar görünür; kullanıcı isterse repoyu kendisi private yapar. Yeni kapsam yoksa sıra boş kalır.
- Evidence: -

## M5 — iPhone'da kotasız ses ve avatar

### Sprint 5.1 — Kaynak ve cihaz kapıları

#### MAS-028 — iPhone yerel STT ve metin tabanlı Claude akışının ilk bağlantısı
- Status: DONE
- Depends: -
- Work: iPhone önizlemesinde Türkçe WhisperKit ve Apple TTS; Worker'a yalnız metin ve sahte sağlayıcıyla SSE doğrulaması.
- Acceptance: Yetkisiz, sesli ve büyük gövdeler upstream'e gitmez; akış ilk veriyi sonunu beklemeden iletir. Eski cihaz akışı varsayılan kalır.
- Evidence: 3 Worker testi, 29 mevcut arka uç testi geçti; Swift/gerçek cihaz henüz çalıştırılmadı. Uçtan uca kabul MAS-044.

#### MAS-029 — Duix olmadan nötr avatarı çevrimdışı Türkçe konuştur
- Status: DONE
- Depends: -
- Work: Onaylı nötr DH_live Mini paketini CPU'da, ağ ve görüntü sunucusu olmadan, yerel 16 kHz Türkçe WAV ile çalıştır. Çalıştırıcı sabit upstream revizyonunu ve iki ağırlığın SHA-256 değerlerini doğrulasın; sadece tensör yüklesin. MP4 ile sesi yerel ve depo dışında tut.
- Acceptance: Aynı WAV ile tekrar çalıştırılabilen H.264/AAC çıktı, 336×336/25 FPS ve bir video karesi içinde eşleşen akış süreleri. Sessizlik ve konuşma karelerinde farklı ağız pozları gözlenir. Canlı cihaz ve mimik kalitesi kabulü MAS-034/MAS-044 kapsamında kalır.
- Evidence: 2026-12-11 DONE: Sabit DH_live Mini + iki SHA-256 ağırlıkla OSMesa/CPU üzerinden “Baba, naber?” işlendi. H.264 336×336/25 FPS, 62 kare, 2,480 sn video ve 2,479 sn AAC. Sessizlikte kapalı, konuşmada açık poz gözlendi. Görsel kabul ve gerçek iPhone/Watch testi yapılmadı; medya depoya eklenmedi.

#### MAS-030 — DH_live Mini Türkçe kapanış ve kimlik korunumu ölçümü
- Status: DONE
- Depends: MAS-029
- Work: B, P ve M içeren yeni yerel Türkçe WAV ile dört onaylı konuşma profilini yeniden üret. Dudak açıklığını kapanış ve ünlü boyunca zaman çizelgesinde karşılaştır. Aynı karedeki kaynak yüzle gözlük çevresini ve telin görünebildiği ağız bölgesini karşılaştır; nötr sonuçları ve telin seçilemediği örnekleri ayır.
- Acceptance: Kaynak kare eşleşmesi, kapanış/ünlü zamanları ve kimlik ayrıntıları için açık kabul veya gözlenebilir engel belgelenir. Ücretsiz, çevrimdışı, Duix’siz kalır. Kişisel görüntü ve ses GitHub'a yazılmaz.
- Evidence: 2026-12-11 DONE: eSpeak NG Türkçe fonem olaylarıyla dört CPU profili karşılaştırıldı. Her H.264 25 FPS/76 kare ve 3,040 sn, AAC 3,002 sn; fark <40 ms. 240 ms B ve 1040 ms P’de dört profilde dudak aralık kalıyor; açık A görüntüsü var ama diş teli açık karede güvenilir görünmüyor. 600 ms kaynak/çıktı eşleştirmesinde gözlük genel biçimi korunuyor. Bu bir ölçüm tamamlaması; MAS-034 görsel kabulden geçmedi.

#### MAS-031 — Çevrimdışı A/B için sabit görüntü gecikmesi ekle
- Status: DONE
- Depends: MAS-030
- Work: DH önizleme aracında 0–5 karelik isteğe bağlı gecikme. Varsayılan sıfır. Ses ve kare sayısı aynı kalır; ayar cihaz uygulamasına taşınmaz.
- Acceptance: Sentetik FFmpeg testi sıfır ve üç kare davranışını doğrular. İki Türkçe cümle ve dört profilde sekiz karşılaştırmanın ses özeti ve kare sayısı değişmez; görüntü/ses uzunluğu farkı <40 ms.
- Evidence: 2026-12-11 DONE: Çevrimdışı --delay-frames eklendi, varsayılan 0. İki sentetik FFmpeg testi geçti. İki cümle × dört profilde 0/3 kareli sekiz A/B çiftinde ses özeti ve kare sayısı eşit; A/V süre farkı 32–38 ms. Üretim ayarı ve kişisel medya değişmedi.

#### MAS-032 — DH_live Mini dudak kapanış gecikmesini gider
- Status: DONE
- Depends: MAS-030, MAS-031
- Work: Aynı eSpeak NG WAV ve fonem zamanlarıyla upstream Audio2bs pencere/başlangıç kırpmasının video saatine etkisini ölç. Sabit ofsetin bütün örneklerde işe yarayıp yaramadığını birden çok Türkçe cümlede karşılaştır. Gerekirse onaylı kapalı ağız referansını yalnız B/P/M ve sessizlikte, yumuşak geçişle kullanmayı deneysel olarak sınat; yüz ve gözlük katmanını değiştirme.
- Acceptance: Dört ifade için B/P/M kapanışları ve açık A önce/sonra karelerle doğrulanır. Ses kesilip uzatılmaz ve <40 ms toplam akış farkı korunur; diğer seslerin doğallığı bozuluyorsa düzeltme üretimde açılmaz. Tel koruması MAS-034 için ayrı kabul ölçütüdür. Duix, ücretli servis, IPA/APK veya medya paylaşımı yok.
- Evidence: 2026-12-11: Ağız içi koyu piksel oranıyla ±120 ms tarandı. Bu tek WAV'da dört profilde 120 ms daha eski görüntüyü seçmek B/P/M ile açık A'yı mevcut sıralamadan daha iyi ayrıştırdı. Bu kaba ölçü, kesin ofset veya görsel kabul değildir; ikinci farklı cümle ve kare incelemesi gerekli. İkinci cümlede nötr profil: üç kare (120 ms) gecikme 240/400 ms B kapanışlarını ve 320/560 ms A açılışlarını örnek karelerde iyileştirdi. 94 kare/25 FPS; AAC içeriği değişmedi, toplam A/V süre farkı 32 ms. Üretim ayarı değişmedi; diğer profiller ve P/M kabulü açık. İki cümle dört mimikte tekrar karşılaştırıldı: erken B ve açık A örnekleri genel olarak iyileşti, fakat 1040 ms P ve 1480 ms M hâlâ bazı profillerde aralık; 1480 ms M'de dört profil de koyu ağız alanı ölçüsünde kötüleşti. Sabit ofset üretim için doğrulanmadı; sıradaki iş zaman işaretli, yalnız ağız bölgesine uygulanan geçici kapanış denemesi. | 2026-12-11: Piksel tabanlı kapanış maskesi bazı P/M karelerinde çift dudak çizgisi bıraktı, elendi. DH hareket katsayılarında üç kare gecikme ve B/P/M anında kapalı ağız değerine yumuşak geçiş, iki cümle × dört profilde denendi; ses özetleri değişmedi. Çift çizgi yok, fakat endişeli/ciddi açık kalan bazı M ve P örnekleri var. Sabit ortak ağız değeri yerine profil bazında doğrulanmış kapalı ağız değeri denenecek; üretim değişmedi. | 2026-12-11 DONE: Yalnız çevrimdışı --closure-events: B/P/M aralığında DH hareket katsayıları yumuşakça sıfıra çekiliyor; yüz yaması yok. İki Türkçe cümle × dört profil: örnek kapanışlarda tahmini dudak aralığı ≤0,465 px, açık A ≥5,337 px; sekiz ses özeti eş, A/V farkı 32–38 ms. İlk cümledeki P/M iyileşti; ikinci cümlede eski yöntemden küçük sayısal gerilemeler subpiksel kaldı. Üretim varsayımı değişmedi. Tel ve gerçek cihaz ayrı.

#### MAS-033 — Tel görünürlüğünü koruyan konuşma örneğini araştır
- Status: BLOCKED
- Depends: MAS-032
- Work: Onaylı nötr ve speech_ready klipleri konuşma temeli olarak koru. Telin göründüğü smile_wink klibini yalnız diş ayrıntısını karşılaştırmak için kullan; konuşma tabanı olarak kullanma. Açık A karesinde dişin gerçekten göründüğü bölgeyi ve kapalı B/P/M karelerini ayrı incele. Yalnız gerçek diş görünüyorsa referansa sadık, çift katman üretmeyen çevrimdışı düzeltmeyi dene.
- Acceptance: Tel görünürlüğü ile gözlük ve alt dudak biçimi, açılan ve kapanan ağızda önce/sonra karelerle kontrol edilir. Kaynakta olmayan diş, tel veya yüz ayrıntısı icat edilmez. Örnek yeterli değilse izlenebilir bir engelle kapat ve üretim ayarını değiştirme.
- Evidence: 2026-12-11: 20 kaynak karelik incelemede nötr/listening, soft_smile, speech_ready ve joy referanslarında tel görünmüyor. Mevcut smile_wink referansında tel seçiliyor; bu yalnız karşılaştırma referansı. Yeni medya GitHub'a eklenmedi. | 2026-12-11 BLOCKED: 320/560 ms açık A karelerinde üst diş yüzeyi ayırt edilemiyor; 2400 ms örneğinde ince parlak hat var ancak tel seçilmiyor. Mevcut diş teli referansı yalnız geniş gülümseme, konuşma tabanı olarak kullanılmayacak. Açılma koşulu: mevcut onaylı arşivde normal konuşma açıklığında teli seçilen kaynak veya gerçek üst diş yüzeyini koruyan alternatif çevrimdışı render. Tel çizilmedi, kişisel medya paylaşılmadı.

#### MAS-034 — Onaylı klipleri DH_live Mini ile gerçek dönüştür ve görsel kaliteyi denetle
- Status: BLOCKED
- Depends: MAS-029, MAS-030, MAS-032, MAS-033
- Work: Onaylı kısa klipleri önce nötrde, sonra diğer ruh hallerinde yerel avatar verisine çevir. MiniMates, ücretsiz bulut GPU veya yeni açık medya yok.
- Acceptance: Aynı Türkçe sesle B/P/M kapanışı, açık A, gözlük, tel ve mimik kontrolü. Üretilen kişisel medya depoya eklenmez.
- Evidence: 2026-12-11: Resmî arşivdeki dört model indirildi; üç hazırlık ağırlığı SHA-256 ile sabitlendi. Onaylı nötr klipten CPU ile 336×336, 25 FPS, 154 video karesi ve 77 eşleşen poz kaydı hazırlandı. Orijinal klip değişmedi. Açılma koşulu: güvenli yerel görüntüleyici/renderer ile aynı Türkçe sesin gerçek dudak hareketini üretip B/P/M, açık A, gözlük ve teli gözle doğrulamak. Hazırlanan paket konuşan video değildir. | 2026-12-11 OPEN: MAS-029: yerel renderer ve ilk gerçek Türkçe çıktı artık var. Aynı sesle kalan konuşma profillerini işle ve ağız, gözlük, tel ve mimikleri denetle. | 2026-12-11 BLOCKED: Nötr, hafif gülümseme, endişeli ve ciddi kaynaklar aynı WAV ile CPU’da gerçek videoya dönüştü. Dördü 62 kare; ses/görüntü 1 ms farkla bitti. Örnek karelerde kapalı ve açık ağız görüldü, ifadeler ayrışıyor; açık ağız karelerinde diş teli güvenilir şekilde seçilemiyor, P/M bu cümlede yok. Açılma koşulu: farklı fonemli örnek ve kaynakla karşılaştırılmış gözlük/tel koruması. Üretim bağlantısı yapılmadı.

#### MAS-035 — iPhone önizlemesinde yerel açılış ve söz kesme
- Status: DONE
- Depends: MAS-046
- Work: Mikrofon açıldıktan sonra onaylı açılış cümlesini Apple Türkçe sesinden, mevcut yerel yedek kurallarını koruyarak söyle. Açılış için uzak bir uç çağırma. Kullanıcı konuşmaya başladığında mevcut tur numarasıyla hazırlanan veya oynayan karşılama iptal edilsin; eski callback yeni tura sızmasın.
- Acceptance: Kaynakta çağrı yalnız ilk açılışta, mikrofon aktifken ve yerel sesle yapılır. İptal, normal kapanış ve hata geçişleri test edilir; fiziksel iPhone kabulü ve Watch ayrı kalır. IPA/APK ve canlı sağlayıcı çağrısı yok.
- Evidence: 2026-12-11 DONE: iPhone deney modunda mikrofon başlatıldıktan sonra onaylı Türkçe açılış yerel Apple TTS ve mevcut MOSS yedeğine bağlı; açılış endpointi kullanılmaz. Swift 6.2.4: normal akış, sentez sırasında tur değişimi, oynatma sırasında yeni tur, hata ve görev iptali için 5 kontrol geçti. iOS/watchOS kaynak ayrıştırma ile akış regresyonu geçti; Apple SDK ve gerçek cihaz kabulü yok.

#### MAS-036 — Claude önizlemesi için harcama ve hız sınırını çevrimdışı hazırla
- Status: DONE
- Depends: MAS-028
- Work: Mevcut MAS-044 güvenlik işini bağımsız ayır. /v2/reply için doğrulanmış isteklerden önce güvenli bütçe rezervasyonu ve hız sınırlama sözleşmesi tasarla; eşzamanlı istek, takvim dönümü, yetersiz bütçe, rezervasyon servisi hatası ve iptali sahte uçlarla test et. Canlı sağlayıcı, dağıtım veya ücret yok.
- Acceptance: Bütçe/hız kapısı güvenli biçimde kapalı kalır; reddedilen veya ölçülemeyen istek sağlayıcıya ulaşmaz. Sınırlar değiştirilmeden önce mevcut fiyat ve ücretsiz çalışma koşulları resmî kaynakla doğrulanır; sahte rezervasyon tek başına canlı sert sınır diye raporlanmaz.
- Evidence: 2026-12-11 DONE: Sabit dakika ve UTC ay için atomik SQLite rezervasyonu; geçersiz/eksik ayar, limit, kesinti ve iptalde Claude çağrısı yok. Altı yerel Node/SQLite ve sahte sağlayıcı testi geçti. Cloudflare veya Claude üzerinde ayar/harcama/çağrı yok; gerçek harcama sınırı ayrı workspace ayarıyla doğrulanmalı.

#### MAS-037 — Apple ses işaretini ortak zaman çizelgesine çevirmek için kaynak hazırla
- Status: DONE
- Depends: MAS-051, MAS-032
- Work: Apple ses sentezinin fonem işaretini yalnız hangi PCM tamponuna ait olduğu doğrulanırsa 16 kHz saatine çevir. Bayt hizası, kaynak formatı ve tamponlar arası ofseti denetle. İşaret yoksa, belirsizse veya sırası yanlışsa dudak override kapalı kalsın.
- Acceptance: Sentetik tamponlar arası örnek ve geçersiz girdi testleri geçer; AVFAudio callback ve gerçek Türkçe ses davranışı henüz kabul sayılmaz. eSpeak zamanını Apple sesine taşıma; uygulama davranışını değiştirme.
- Evidence: 2026-12-11 DONE: Swift 6 sentetik zaman çizelgesi geçti: 48 kHz iki tampondan 16 kHz kapatma aralıkları; belirsiz sahip, yanlış ofset/hiza, geriye giden/çakışan işaret, desteklenmeyen hız ve seyrek durumda override boş. Kaynak adaptörü AVFAudio'ya bağlanmadı; MAS-038 gerçek cihazı bekliyor.

#### MAS-038 — iPhone Türkçe Apple sesinde gerçek fonem işaretlerini doğrula
- Status: BLOCKED
- Depends: MAS-037
- Work: İlk izinli gerçek iPhone kabulünde, aynı Apple tr-TR sesiyle kullanıcının seçtiği “Babacım, seni çok seviyorum” ile bir P içeren cümle kullan. Callback sırasını, tampon ve bayt ofseti ilişkisini ve eşleşen ses dalgasını cihazda ölç. Tampon eşlemesi kesin değilse tahmin etme; ses normal devam eder, override açılmaz.
- Acceptance: Gerçek iPhone’da B/P/M işaretleri aynı PCM’ye güvenilir bağlanırsa isteğe bağlı önizlemeye geç; ses ve işaretleri yalnız cihazda tut, araya girince eski turu at. Model kaynağı/tel ve saatte canlı aktarım ayrı kabul edilir.
- Evidence: 2026-12-11 BLOCKED: Apple iki callback ve tampon içi bayt ofsetini belgeliyor, seçili tr-TR sesinde sıralama/tampon eşleme deneyi yok. Açılma koşulu: izinli cihaz önizlemesi; IPA/APK üretilmedi. MAS-037 yalnız dönüşüm sözleşmesi.

#### MAS-039 — Duix ve yüz kalitesinden bağımsız Watch medya alıcısını sına
- Status: DONE
- Depends: MAS-051
- Work: Var olan ses saati üstünde anonim/sentetik PCM ve küçük BGRA kareleri alacak kaynak düzeyi önizleme kutusu oluştur. Boyut, oturum, yeni tur, sıra ve geç gelen paketi denetle. Araya girince ve arka plana geçince eski sesi/kareyi at.
- Acceptance: Swift sentetik testinde kare ses saatinden önce çıkmaz, tekrar/sıra hatası reddedilir, iptalden veya oturum yenilemeden sonra bayat paket çalışmaz. Canlı ağ/Watch oturumu, gerçek medya ve paketleme kullanma.
- Evidence: 2026-12-11 DONE: Swift 6 kaynak testi: ses saati, boyut, sıra, iptal, eski oturum ve arka plan doğrulandı; altı MAS-051 regresyon grubu geçti. Anonim 64×64 BGRA ve PCM dışında gerçek medya yok. WatchConnectivity entegrasyonu ve cihaz/hoparlör kabulü yapılmadı.

#### MAS-040 — Watch sentetik ölçüm göndericisi ve iptal protokolünü hazırla
- Status: DONE
- Depends: MAS-039
- Work: Güvenli anonim ses/kare deneyi için teker teker paket gönderen küçük gönderim durumu hazırla. Her gönderim için ACK veya hata/timeout bekle; iptalde eski kuyruğu ve yoldaki yanıtı geçersiz kıl. Ağ bağlama veya gerçek veri yok.
- Acceptance: Sahte bağlantıda bir paket uçuşta, başarısızlıkta otomatik tekrar yok, iptal/yeni oturumdan sonra eski ACK hiçbir işi başlatmıyor. Tamamlandı sinyali son ses teslimine göre sıra koruyor. Gerçek WatchConnectivity teslim testi ayrı.
- Evidence: 2026-12-11 DONE: Swift 6 sahte uçtan uca testinde bir paket uçuşta, ses bitişten önce, timeout ve red otomatik tekrarsız; iptalde kuyruk/önceki ACK geçersiz. Ağ ve gerçek cihaz yok. Saat hoparlörü, bağlantı ve kilitli iPhone kabulü MAS-044/MAS-026 kapsamında.

#### MAS-041 — WatchConnectivity için kapalı-varsayılan anonim paket deneyi ekle
- Status: DONE
- Depends: MAS-039, MAS-040
- Work: Aynı WCSession delegesiyle, yalnız iki uygulama da geliştirici bayrağıyla açılmışsa, ön plandaki saatten başlatılan sentetik aktarım deneyi ekle. Gerçek konuşma/medya/kimlik bilgisi aktarma; gönderimde sıra, onay, kesinti ve eski oturum kurallarını koru.
- Acceptance: Dört paketlik sentetik uç testi, iOS/watchOS Swift ayrıştırma ve Xcode proje sözdizimi geçer; varsayılan kullanım değişmez. Gerçek SDK derlemesi, saat hoparlörü ve fiziksel teslim başarısı bu işin kabulü değildir.
- Evidence: 2026-12-11 DONE: Geliştirici bayrağıyla aynı eşleşmiş WCSession delegesinde nonce ve dört sentetik paket yolu eklendi; gerçek mikrofon akışı bu modda çalışmaz. Üç Swift sentetik alıcı/gönderici/protokol testi, iki Apple hedefi kaynak ayrıştırması ve plutil proje kontrolü geçti. Xcode derleme, kurulum ve fiziksel bağlantı yok.

#### MAS-042 — Anonim saat deneyinde ses ve kare oynatmayı kaynakta bağla
- Status: DONE
- Depends: MAS-041
- Work: Yalnız mevcut geliştirici modu için kısa sentetik ton ve iki sentetik renk karesi kullan. Ses oynatıcı konumunu 16 kHz saate çevir, gelen kareleri bu saate göre göster. Ön plandan çıkınca, bağlantı kopunca ve kesilince temizle.
- Acceptance: PCM/WAV ve kare zamanlaması yerel testlerden geçsin; eski oturum, fazla paket ve üretim medyası kabul edilmesin. Gerçek hoparlör, ekran ve Apple SDK doğrulaması MAS-043'da açık kalsın. Derleme ve kişisel medya yok.
- Evidence: 2026-12-11 DONE: Beş sıralı paket, 16 kHz WAV, iki PCM saatine bağlı kare ve yabancı veri reddi yerel Swift testlerinden geçti. Inbox/outbox ve iOS/watchOS ayrıştırma kontrolleri geçti. Apple SDK derlemesi ve gerçek cihaz testi yok.

#### MAS-043 — Eşleşmiş cihazlarda anonim aktarımı ölç
- Status: BLOCKED
- Depends: MAS-042
- Work: İlk yetkili cihaz testinde iki uçta geliştirici modunu aç; saat ön planda ve şarjda değil, telefon kilitli, laptop kapalı. Önce anonim paketlerin geçiş ve ACK sürelerini ölç; sonra gerçek hoparlör/kare ve araya girme ölçümlerini ayrı test et. Cihaz kabulü olmadan başarı ilan etme.
- Acceptance: Gerçek iPhone ve Apple Watch sonuçları, kilitli telefon, kopan bağlantı, eski oturum, ilk ses/kare ve kesinti olarak ayrı kaydedilir. Kaynak testi veya eş cihazın uyanması fiziksel kabul değildir.
- Evidence: 2026-12-11 BLOCKED: Yetkili cihaz paketi ve Watch doğrulaması yok; MAS-041 ve MAS-042 aktarım ve oynatma için kaynak sağlar; fiziksel ölçüm yok.

#### MAS-044 — iPhone ve Series 7 uçtan uca konuşma, video ve iptal
- Status: OPEN
- Depends: MAS-028, MAS-034, MAS-046, MAS-036, MAS-040
- Work: Sert harcama ve hız sınırı, parçalı TTS ses kuyruğunu gerçek iPhone’da ölçme, DH_live Mini oynatma ve WatchConnectivity taşıması. İlk sesi ve görüntüyü ölç; araya girince eski tura ait medyayı at. Kilitli iPhone, mobil veri ve kapalı laptopu dene.
- Acceptance: Gerçek saatten yeni soru, uygun yeni ses ve video, doğru mimik, kesintide tekrar etmeme. Apple derleme/imza ve sağlayıcıyı canlı açma izinleri korunur.
- Evidence: -

#### MAS-045 — Türkçe akışı konuşulabilir bölümlere ayır
- Status: DONE
- Depends: MAS-028
- Work: MAS-044'ün DH_live ve Watch gerektirmeyen kısmını ayır. Birden fazla akış parçasında tamamlanan cümleyi gecikmeden kuyruklayacak saf Swift bileşen yaz. Türkçe kısaltma, sayı/sürüm, tırnak, uzun metin, son eksik cümle ve kesmede gecikmiş veri için sentetik test ekle.
- Acceptance: Bitmemiş son parça veya iptalden sonra gelen metin ses kuyruğuna verilmez; başarılı bitişte kuyrukta kalan metin bir kez çıkabilir. Claude çağrısı, gerçek TTS akışı, avatar ve Watch teslimi bu göreve dahil değil.
- Evidence: 2026-12-11 DONE: Swift 6.2.4 üzerinde yedi örnekte karakter akışı ve tüm iki parça sınırları, Türkçe kısaltma/sayı/alıntı, iptal, uzun cevap ve UTF-8 bütçesi geçti. TTS/Watch akışına henüz bağlı değil.

#### MAS-046 — iPhone önizlemesinde Claude cümlelerini geldikçe seslendir
- Status: DONE
- Depends: MAS-028, MAS-047, MAS-048, MAS-045
- Work: MAS-044'ün avatar gerektirmeyen kısmı. Son olaydan önce gelen tamamlanmış cümleleri Apple Türkçe sesine, yalnız hata olursa MOSS'a ver. En çok iki ses tamponu, tek hoparlör hattı ve nesil iptali. Eksik/hatayla biten son kısmı seslendirme.
- Acceptance: Sahte SSE ile ilk cümle normal kapanıştan önce çıkar; yanlış ve eski çağrılar sırayı etkilemez. Bu görev iPhone/Watch canlı kabulü, DH_live veya üretim yayını değildir.
- Evidence: 2026-12-11: Swift SSE ve kuyruk testleri, iOS kaynak sözdizimi, 29 arka uç ve 3 Worker testi geçti. Apple SDK derlemesi, gerçek ses oynatma ve Claude çağrısı yapılmadı.

### Sprint 5.2 — Ücretsiz iPhone ses katmanı

#### MAS-047 — Silero konuşma algılamasını iPhone önizlemesine bağla
- Status: DONE
- Depends: MAS-028
- Work: İzinli mikrofonun yankı azaltılmış 16 kHz PCM akışında Silero'yu yerelde çalıştır. Model durumunu tek sırada tut; konuşmanın başından önce 250 ms sesi koru. Konuşma başlangıcı mevcut yanıtı iptal eder; uygulama kapanınca sırayı at. Model yoksa/hata verirse/geride kalırsa eski enerji algılamasına dön.
- Acceptance: Kaynak, yerel model sözleşmesi ve yalnız iPhone hedefi doğrulanır. WhisperKit Türkçe STT, Watch ve Android yolu değişmez. Gerçek gürültü ve araya girme ölçümü MAS-049.
- Evidence: 2026-12-11: Swift sözdizimi, yalnız iPhone paket bağları ve model pinleri kontrol edildi. Core ML cihazda çalıştırılmadı.

#### MAS-048 — Apple Türkçe sesi ana tut, MOSS-TTS-Nano'yu yerel yedek bağla
- Status: DONE
- Depends: MAS-028
- Work: Önce Apple tr-TR ile üret. Apple sesinin üretimi hata verirse ve yerel model hazırsa MOSS'u kullan. İptalde MOSS'u çalıştırma. MOSS tamponunu tek 16 kHz mono PCM/WAV sözleşmesine dönüştür; boş/yarım ses oynatma. Klonlama, bulut TTS ve konuşma sırasında model indirme yok.
- Acceptance: İki motorun kod yolu ayrı; ana varsayılan Apple; iPhone hedefi iOS 18+; Apple Watch'a TTS paketi bağlanmaz. Gerçek Türkçe okuma ve cihaz gecikmesi MAS-049.
- Evidence: 2026-12-11: Apple → iptal kontrolü → MOSS sırası statik denetlendi. 29 Python ve 3 Worker regresyon testi geçti; ses cihazda çalıştırılmadı.

#### MAS-049 — Silero ve MOSS'u gerçek iPhone'da doğrula
- Status: BLOCKED
- Depends: MAS-047, MAS-048
- Work: Hazırlanmış modellerle “Karıcım ara”, “Saat kaç?” ve birkaç normal Türkçe cümleyi sessizlik, TV, kendi sesi ve gerçek araya girme koşullarında dene. İlk hecenin korunmasını, yanlış kesmeleri ve eski yanıtın geri gelmemesini ölç. Apple ana sesi, zorlanmış Apple hatasında MOSS çıkışı, model eksikliği ve iptali ayrıştır.
- Acceptance: İlk sese ve kesmeye kadar geçen süre, Türkçe telaffuz ve kaçan kesmeler kayıt altına alınır. Kullanıcı onayından önce gerçek arama veya imzalı paket yok.
- Evidence: Açılma koşulu: Xcode 26 ve iOS 18+ test cihazı, yerel Core ML modelleri ve mevcut derleme izin kapısı. Henüz cihaz çalıştırılmadı.

### Sprint 5.3 — Duix-Mobile kaynak denetimi ve bağımsız hazırlık

#### MAS-050 — Duix kodunu MASAL ile eşle, doğrudan kullanım ve referansı ayır
- Status: DONE
- Depends: -
- Work: Duix'in sabit commit'inde iOS SDK ve Metal çıkışını, Android render/ses/JNI yolunu, örnek avatar kaynaklarını, yayın ve lisans sınırlarını incele. MASAL'ın yerel ses, mimik ve nesil iptaliyle nelerin uyuştuğunu ayır.
- Acceptance: Somut dosya/simge referansları, doğrudan kullanım/referans/almama kararı, özel yüz ve Watch kapıları [Docs/DuixMobileAudit.md](Docs/DuixMobileAudit.md) içinde. Deneme veya cihaz kabulü gibi sunma.
- Evidence: 2026-12-11: Duix 690fe81 ve MASAL 5858835 kaynakları incelendi. SDK kodu veya ağırlıkları projeye alınmadı.

#### MAS-051 — Duix bağımlılığı olmadan ortak PCM, kare ve iptal sözleşmesini hazırla
- Status: DONE
- Depends: MAS-050, MAS-047, MAS-048
- Work: 16 kHz mono PCM16, yanıt nesli, parça sırası, ortak PTS, ses ve video sahipliği ile sınırlı tampon sözleşmesini mevcut MASAL test düzenine ekle. Sahte motorla hazırla/başlat/besle/bitir/iptal/yeniden başlatı ayır; gerçek model veya Watch bağlantısı taklit sonuç olarak etiketlensin.
- Acceptance: Geç veya eski kare/ses atılır, doğal bitiş kesmeden ayrılır, motor hatasında normal yüz/ses yolu korunur. 10 klip, iki onaylı tek göz kırpma ve 12+3 bekleme akışı değişmez. Apple Türkçe ana ve MOSS yalnız yedek kalır. SDK, cihaz paketi veya ücretli çağrı gerekmez.
- Evidence: 2026-12-11 DONE: Swift 6.2.4 üzerinde altı sentetik grup, 250 tekrar/nesil senaryosu geçti. 12 varlığın hash ve kare sayısı, 6.400 Android / 64 Apple bekleme sırası, 29 Python ve 3 Worker testi geçti. Canlı motor/cihaz yok.
