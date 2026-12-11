# MASAL AI — Görev planı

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
- Evidence: 2026-12-08 DONE: Tools/check_idle.py: 12 medya akışı ve SHA geçti, Android 6400 tohumlu torba geçti; Apple kaynak ve süre kontrolü geçti. Swift test komutu hazır, bu ortamda Swift çalışmadı; cihaz kanıtı MAS-024/025.

#### MAS-003 — Önceden eklenmiş mimik ve dudak altyapısı
- Status: DONE
- Depends: -
- Work: Arka uç ton etiketini ve yerel komut ifadesini seçer. Ses çalarken kapalı ağızlı nötr portre üzerinde Vislign ağız şekilleri kullanılır; ifade klibi yanıt sonrasında tek kez gösterilir.
- Acceptance: Kod, V4 kaynak hazırlığı ve temel testler mevcut; cihazda gözle doğrulama MAS-024 ve MAS-025 kapsamındadır.
- Evidence: `ca3d461`; V4 hazırlığı 900 kare ve 24 ağız görseli; 15 Python + 3 köprü testi.

### Sprint 1.2 — Konuşma ve dudak doğruluğu

#### MAS-004 — Türkçe tanımayı gerçek konuşma örnekleriyle ölç
- Status: BLOCKED
- Depends: -
- Work: Açık lisanslı gerçek Türkçe seslerden bir örnek seti ve ayrı "Saat kaç?", "Karıcım ara", "Evet ara" ve benzer ama geçersiz kısa komut seti için tekrarlanabilir bir ölçüm aracı kur. Kişisel ses kaydetme veya paylaşma; sentezlenmiş örnekleri gerçek konuşmaya katma. Önce kurulu modeli ölç, daha iyi çevrimdışı adayları aynı veriyle kıyasla.
- Acceptance: Kaynak ve lisans, model sürümü, tutulan örnek sayısı, doğru komut, yanlış eylem adayı ve gecikme yayımlanabilir özetle kaydedilir. Hedef belirlenmeden "güvenilir" denmez; arama onayı korunur.
- Evidence: Canlı Windows “Saat kaç?” geçti; üç yapay saat örneği tanınmadı. Bunlar farklı testler. | 2026-12-08 BLOCKED: 24 gerçek FLEURS kaydı ölçüldü: small %14,04, tiny %38,01 WER (VAD açık). Araç ve sonuç Docs/TurkishSTT.md. Açılma koşulu: izinli gerçek kısa komutlar ve benzer negatifler; mevcut veri arama kabulünü karşılamaz. Üretim modeli değişmedi.

#### MAS-029 — Lakap ipucunu çevrimdışı ve eş koşullarda ölç
- Status: DONE
- Depends: -
- Work: Kısa komut ölçümü ile canlı komut sınıflandırmasına aynı ayrıştırıcıyı kullandır. Aynı model, ses ve çözümleme ayarlarıyla ipucusuz/ipuculu A/B seçeneği ekle. Saat, arama, onay ve diğer cümleleri ayrı say; yanlış arama adayı ile yanlış onay adayını ayır.
- Acceptance: Boşluk, noktalama, yanlış lakap ve geçersiz onay testi geçer. A/B seçeneği yalnız ölçümde çalışır; canlı ayarlar, onay ve gerçek ses kabul şartı aynen kalır. Cihaz derlemesi, arama ve dış sağlayıcı yok.
- Evidence: Henüz test edilmedi. | 2026-12-09 DONE: 29 Python testi geçti. Aynı small modeliyle 6 FLEURS kaydında 4 A/B koşulu çalıştı; yanlış arama veya onay adayı yok. Hedef kısa komut 0: MAS-004/017 kabulü değişmedi, canlı ipucu açılmadı.

#### MAS-005 — Vislign zaman çizelgesi sözleşmesini test et
- Status: DONE
- Depends: -
- Work: En az iki farklı Türkçe yanıtın yerelde üretilen gerçek WAV çıktısını aynı metne hizala; cue sıralaması, PCM süresi ve MBP/rest kapanışı için otomatik kontroller ekle. Çakışan, taşan ve bilinmeyen şekilleri güvenli ele al.
- Acceptance: Başlangıç ve bitişler ses süresinde, V4 açık ağız klibi konuşmaya karışmıyor, sessizlikte ve B/P/M seslerinde ağız kapalı. Dinamik WAV kanıtı canlı cihaz görüntüsü olarak sayılmaz.
- Evidence: Windows açılış yanıtı 9,54 sn ve 75 cue verdi. | 2026-12-08 DONE: 22 servis testi geçti. İki yeni Türkçe WAV (2,490 ve 3,042 sn): 23/29 hizalı ağız işareti, ikisinde de 5 MBP. Aralıklar ses içinde, çakışmasız, kapanışlar sıfır. qa_visemes.py ile tekrar üretilebilir; donanım testi değil.

#### MAS-006 — Türkçe sesi ve mimiği bağımsız test et
- Status: DONE
- Depends: MAS-005
- Work: Windows çevrimdışı iki farklı yanıtla ses, hizalama ve ton etiketini kontrol et. En az bir nötr bilgi ve bir olumlu/üzücü senaryoda etiket → bir kez oynayan mimik ve nötr geri dönüşü doğrula. Eğer görüntü için sadece masaüstü önizleme varsa bunu açık yaz.
- Acceptance: Hazır klip iki dinamik yanıtın yerine geçmez. Aynı sesin süre/viseme eşleşmesi, model olmadan yerel komut ve erişilemeyen sağlayıcıda nötr davranış belgelenir.
- Evidence: 2026-12-08 DONE: Windows eSpeak+Vislign: nötr 3,569 sn/26 işaret; neşeli 2,565 sn/19 işaret; yapay sağlayıcı hatasından sonra kotasız saat 1,42 sn/9 işaret. Sesler yeni ve farklı; GPT/Claude ve görsel donanım testi yok.

## M2 — Sağlayıcılar ve Windows servisi

### Sprint 2.1 — GPT canlı soru-cevap

#### MAS-007 — Başarılı OAuth ile canlı modeli ayır
- Status: BLOCKED
- Depends: -
- Work: Var olan ChatGPT iznini şifreli yerel depodan kullan; parola veya token gösterme. Kullanıcının belirttiği kota yenilenince güncel yetkiyi ve kalan kotayı tespit et. Sadece onaylanmış abonelik yolu; ücret/kredi, tekrar giriş veya sağlayıcı değişikliği yok.
- Acceptance: Yenilenme ve kullanım izni doğrulanır, sağlayıcının model listesiyle gerçek model yanıtı karıştırılmaz. Engelden çıkış: kota yenilenmesinin veya canlı test izninin doğrulanması.
- Evidence: OAuth izni başarılı; gerçek akış doğrulanmadı, kota dolu olarak bildirildi.

#### MAS-008 — İki farklı gerçek GPT sorusuyla sesli dönüşü doğrula
- Status: OPEN
- Depends: MAS-007, MAS-005
- Work: Önceden kaydedilmemiş, kişisel veri içermeyen iki Türkçe soru ile mevcut sağlayıcıyı kullan. Windows rotasında gerçek cevap → yerel ses → Vislign → istemciye dönüşü ölç. Kota veya hata olursa ısrarla retry etme.
- Acceptance: İki ilgili ve birbirinden farklı cevap, ikisi için ayrı ses/viseme; test sonucu ve gecikme özeti. Hazır klip veya sahte sağlayıcı kabul edilmez.
- Evidence: -

### Sprint 2.2 — Claude Channels ve Issue teslimi

#### MAS-009 — Yerel Channels gidiş dönüşünü belgeye bağla
- Status: DONE
- Depends: -
- Work: Ücretli API olmadan abonelik oturumunda izole yerel kanalda mesaj ve Issue okuma yanıtını doğrula.
- Acceptance: Kanaldan cevap ve yetkili bir test Issue'sundan doğru kod alınır; repo düzenleme/derleme yoktur.
- Evidence: KANAL OK ve PackLab #179 → MASAL-ISSUE-670990. Mobil cihazdan canlı göreve eşdeğer değil.

#### MAS-010 — MASAL → GitHub Issue → Claude alımını sahte uçlarla sınat
- Status: DONE
- Depends: MAS-009
- Work: Test ortamında konuşma metniyle repo ve iş seçimi, görünürlük uyarısı, “başlat” onayı, tekrar denemede aynı Issue ve doğru proje kanalına dönüşü HTTP düzeyinde sınat. Başka repo içeriğini MASAL'a okutma.
- Acceptance: Onaysız yazma yok, tekrar Issue yok, iptalde işlem yok, kanal hatasında aynı Issue kimliği korunur. Test gerçek Issue/Claude görevi yaratmaz.
- Evidence: Birim düzeyinde önizleme, iptal ve tekrar testleri mevcut. | 2026-12-08 DONE: Gerçek localhost HTTP + sahte GitHub/Claude testleri geçti. Yanlış oturum, görünürlük değişimi ve iptal yazmadı; tekrar aynı Issue kimliğini doğru projeye verdi. Harici servis çağrılmadı.

#### MAS-011 — Bir canlı abonelik görevini doğrula
- Status: OWNER APPROVAL
- Depends: MAS-010
- Work: Kota yenilendiğinde izin verilen test reposunda zararsız görev metni ve görünürlüğü kullanıcıya göster. Onaydan sonra tek test Issue'su aç ve linkin beklenen Claude oturumuna ulaştığını doğrula. Canlı edit, commit, merge veya build yetkisi verme.
- Acceptance: Açılma koşulu: test repo/görev/onay ve kullanılabilir Claude kotası. Tek Issue, bir kanal alımı, doğru repo ve işlem sınırı; sahte uç kanıt sayılmaz.
- Evidence: Beklenen sahip kararı: canlı Issue metni, test deposu ve kullanılabilir Claude kotası.

## M3 — Özel bağlantı ve cihaz işlevleri

### Sprint 3.1 — Bağlantı ve güvenli hata durumları

#### MAS-012 — Windows yerel kurulum ve kullanılabilirlik ön kontrolü
- Status: DONE
- Depends: -
- Work: Mevcut yerel Python, ses modeli, eSpeak, hizalayıcı ve HTTPS ayarlarını kontrol eden rapor üret. Varsayılan olarak yalnız localhost; yapay zekâ çağrısı, mikrofon, özel anahtar gösterimi ve yükleme yok. PC uyku/kapalı durumunu ayrı engel olarak kaydet.
- Acceptance: Yeniden çalıştırma aynı sonucu verir, eksik bileşenler ayrı gösterilir. Sertifika anahtarı depoya girmez; arka planda servis kurmak ön kontrolün işi değildir.
- Evidence: `bd09515` yerel ses denetimi var; kalıcı servis kurulumu doğrulanmadı. | 2026-12-08 DONE: Windows ön kontrolü geçti: Python 3.12, yerel Whisper, eSpeak ve MMS bulundu. Bu oturumda cihaz belirteci ve TLS verilmedi; uyku/uzak erişim ölçülmedi. Servis başlatılmadı.

#### MAS-013 — Özel erişim yöntemini güvenlice seç
- Status: DONE
- Depends: MAS-012
- Work: iPhone/Watch ve Android için LAN ve internete port açmadan özel erişim alternatiflerini karşılaştır. Watch Series 7 GPS için telefon yakında ve yalnız Wi‑Fi senaryolarını ayır. Sertifika güveni, cihaz belirteci, uç nokta ve iptal/yeni eşleştirme şartlarını yaz.
- Acceptance: Mevcut cihazlarla uyumlu en az bir yol ve doğrulama adımları belirlenir. Bu görevde firewall, yönlendirici, VPN veya DNS değişmez; doğrudan internet açılmaz.
- Evidence: 2026-12-08 DONE: Docs/PrivateConnectivity.md: önce güvenilen ev LAN HTTPS, sonra telefonlar için özel Tailscale Serve önerisi; saat için dört bağlantı senaryosu ve iPhone aktarması ayrı. Ağ ayarı değiştirilmedi.

#### MAS-014 — Özel erişimi etkinleştir ve iptali test et
- Status: OWNER APPROVAL
- Depends: MAS-013
- Work: Seçilen yöntem, etkilenen hesaplar ve portlar gösterildikten sonra yalnız onaylanan cihazlarla eşle. Doğru anahtar/yanlış anahtar, erişim iptali, dış ağ, kopma ve yeniden bağlanmayı doğrula. Kayıtlar token/telefon numarası içermesin.
- Acceptance: Açılma koşulu: kullanıcının dar kapsamlı ağ/eşleştirme onayı. Servis internete doğrudan açık değil ve iptal edilince erişim kesilir.
- Evidence: Beklenen sahip kararı: seçilecek özel erişim yöntemi ve cihaz eşleştirme izni.

#### MAS-015 — Zayıf bağlantı ve geç yanıtları sınat
- Status: DONE
- Depends: -
- Work: Sahte ağla zaman aşımı, yeniden deneme, eski yanıtın ses veya eylem başlatamaması, yinelenen tur ve yanlış token durumunu iOS/watchOS/Android akışlarında kontrol et.
- Acceptance: Başka oturuma veri gitmez; yanlış token reddedilir; ağ gelince yeni yerel tur cevaplanır; eski ses/eylem asla oynatılmaz. Gerçek cihaz kesinti kanıtı ayrıca MAS-025'te.
- Evidence: `bd09515` arka uç sağlayıcı hatası/yerel saat/eskimiş tur testi geçti. | 2026-12-08 DONE: 27 Python testi, gerçek localhost zaman aşımı ve yeni tur, eski/tekrar yanıt ve yanlış token kontrolleri geçti. Android Java nesil testi geçti, Apple kaynak korumaları doğrulandı; Swift çalıştırma ve gerçek bağlantı kesintisi cihaz kabulünde kaldı.

### Sprint 3.2 — Saat, arama, takvim ve Loop

#### MAS-016 — Yerel saat ve arama onayı kodunu kaydet
- Status: DONE
- Depends: -
- Work: Saati cihazın saat diliminde ve kotasız söyle. “Karıcım ara”dan sonra “Evet ara” onayı iste. Rehber eşleşmesi cihazda, AI tarafından numara tahmini yok.
- Acceptance: Windows sesli saat canlı geçti; kod ve arka uç testleri geçmiş. Gerçek cihaz araması bu görevin ölçütü değil.
- Evidence: `c33a7ef`, `c80a51a`; Windows'ta kullanıcı “Saat kaç?” dedi ve sesli yanıtı doğruladı.

#### MAS-017 — Arama komutunun kişi ve onay güvenliğini genişlet
- Status: OPEN
- Depends: MAS-004, MAS-016
- Work: Tanıma ipucunu arama bağlamıyla sınırla. Benzer lakap, olumsuz cümle, zaman aşımı ve yanlış oturumda onayın geçersizliğini test et. Sessiz çağrı veya sistem adımını atlama yok.
- Acceptance: Doğru lakap ancak açık “Evet ara” sonrasında Telefon ekranına aktarılır; farklı kişi, süresi dolmuş onay ve araya girme arama üretmez.
- Evidence: Sunucu birim testleri var; mobil ve akustik doğrulama açık.

#### MAS-018 — Takvimde önce salt okunur işlevi tasarla
- Status: DONE
- Depends: -
- Work: “Bugün takvimimde ne var?” örneği için iPhone ve Android'de sistem izniyle sadece gerekli gün/saat aralığını oku. İzin yoksa anlaşılır sesli hata; Windows/AI sağlayıcısına özel ayrıntı gönderme. Etkinlik oluşturma/değiştirme ayrı kapsam.
- Acceptance: Sahte kayıtlarla saat dilimi, gün değişimi, boş takvim ve izin reddi geçer. Gerçek kişisel takvim okuma için ayrıca kullanıcı onayı ve cihaz testi gerekir.
- Evidence: 2026-12-08 DONE: iOS tam izin/Android READ_CALENDAR ayrımı, dar veri akışı ve izin sınırı tasarlandı. Üç sentetik izin, gün sınırı ve yaz saati testi geçti. Gerçek takvim okunmadı veya izin açılmadı.

#### MAS-019 — Loop için yalnız görüntüleme yolunu tasarla
- Status: DONE
- Depends: -
- Work: Var olan Loop/Nightscout düzenine uygun, yalnız görüntüleme amaçlı en az izin ve veri kaynağını belirle. Güncellik, birim, veri yok ve bağlantı kesildi davranışını sentetik verilerle tasarla. Doz, bolus veya sağlık kararı kapsam dışı.
- Acceptance: Yazma veya doz ucu yok. Gerçek hesaba bağlanmak, sağlık verisi okumak ve cihazda göstermek ayrıca sahibin onayı ve kaynak doğrulaması ister.
- Evidence: 2026-12-08 DONE: Okuma-only Nightscout tasarımı; kaynak, birim, zaman, bağlantı ve veri yok/eskilik sözleşmesi iki sentetik testle sınandı. Gerçek kayıt, hesap veya doz işlevi yok.

#### MAS-027 — İzinli takvim okumasını telefona bağla
- Status: OWNER APPROVAL
- Depends: MAS-018
- Work: Onaydan sonra iPhone'da EventKit, Android'de yalnız READ_CALENDAR ile bugünkü etkinlikleri cihazdan oku. Dar kapsamlı tarih filtresi ve yapay zekâya gitmeden yerel Türkçe ses. Üçüncü taraf verisini loglama, oluşturma/değiştirme yapma.
- Acceptance: Açılma koşulu: iOS'un geniş okuma izni ve Android'in okuma izni için açık kullanıcı kararı. Gerçek cihazda izin reddi, seçilen takvim ve yapay zekâya aktarılmama doğrulanır.
- Evidence: Tasarım MAS-018; canlı erişim onayı henüz yok.

#### MAS-028 — Loop okuma kaynağını kullanıcı onayıyla bağla
- Status: OWNER APPROVAL
- Depends: MAS-019
- Work: Kullanıcı onaylı ve gerçekten veri alan kaynak doğrulandıktan sonra yalnız en yeni glikoz kaydını cihazdan oku. Kaynak, birim, güncellik kontrolü ve veri yok durumu; tedavi/doz/yazma yok.
- Acceptance: Açılma koşulu: kaynak ve salt okunur erişim için açık onay. Yetki iptalinde okuma durur; eski kayıt yeni diye gösterilmez; veri AI sistemlerine gitmez.
- Evidence: Tasarım MAS-019; gerçek kaynak ve yetki belirlenmedi.

## M4 — Cihaz kabulü ve dağıtım

### Sprint 4.1 — Derleme öncesi kabul kapısı

#### MAS-020 — Cihaz test planı ve yerel kontrol listesi
- Status: DONE
- Depends: -
- Work: iPhone, Android ve Series 7 için ayrı matriste açılış, araya girme, mikrofon izni, arka plan, ekranın metinsiz kalması, ses çıkışı, iki cevap, mimikler ve ağ kopması senaryolarını yaz. Sürüm, sonuç ve kanıt alanı olsun.
- Acceptance: Kod incelemesi/masaüstü testleri donanım kabulüyle karıştırılmaz. Arama senaryoları telefon yakın ve Wi‑Fi Arama olarak ayrı, arama başlatmadan ekran açılması ayrıca ölçülür.
- Evidence: 2026-12-08 DONE: Docs/DeviceAcceptance.md: iPhone ve Android için 8 senaryo, Watch için 6 senaryo, ayrı ağ/Telefon ve kanıt formatı. Gerçek cihaz test edilmedi.

#### MAS-021 — İmza ve derleme ön hazırlığını kontrol et
- Status: DONE
- Depends: -
- Work: iPhone/Watch paket kimlikleri, eşleşme, 12 kliplik kaynak planı, imza gereksinimleri ve Android SDK beklentilerini kontrol et. Anahtarları/logları veya kişisel medyayı yeniden paylaşma. CI tetiklerinin manuel kaldığını kontrol et.
- Acceptance: Gerçek build veya dağıtım olmadan eksik araç/cihaz ve onayların listesi hazır. IPA/APK bu görevde çıkmaz.
- Evidence: 2026-12-08 DONE: İki Apple kimliği, Watch eşleşmesi, paylaşılmış şema, Android SDK ve yalnız manuel workflow kaynakları doğrulandı. Android paket kaynak kontrolü genişletildi. Gerçek imzalama, Xcode/Gradle build ve kurulum yapılmadı.

#### MAS-022 — İlk imzalı test paketi için sahip onayı
- Status: OWNER APPROVAL
- Depends: MAS-002, MAS-004, MAS-006, MAS-008, MAS-011, MAS-014, MAS-015, MAS-017, MAS-018, MAS-019, MAS-020, MAS-021, MAS-027, MAS-028
- Work: Code-complete kapsamını, açık cihaz risklerini ve imzalama/kurulum hedeflerini kullanıcıya sun. Onaysız GitHub Actions çalıştırma, yayınlama, IPA/APK oluşturma veya cihazdaki uygulamayı değiştirme.
- Acceptance: Bağımlılıklar doğrulanmış ya da kapsam dışı bırakılması açıkça onaylanmış; iPhone/Watch ve Android için test paketi üretimine kullanıcı açık onay vermiş.
- Evidence: Derleme bekletiliyor.

### Sprint 4.2 — Paket, cihaz testi ve son teslim

#### MAS-023 — Onaylı test paketlerini üret
- Status: OPEN
- Depends: MAS-022
- Work: Onaylı imza ve hedef cihaz için Windows/GitHub yolu üzerinden iPhone + gömülü Watch paketi ve Android APK üret. Hazırlanan 12 animasyon ve 24 ağız görselinin Apple'a, ilgili kaynakların Android'e girdiğini doğrula.
- Acceptance: Paketler imzalı, SHA ve sürüm kayıtlı, yalnız onaylı konuma teslim edilir. Kurulumu veya dağıtımı ayrıca onaylanmamışsa başlatma.
- Evidence: -

#### MAS-024 — Telefonlarda açılış, ses, yüz ve araya girme
- Status: OPEN
- Depends: MAS-023
- Work: iPhone ve Android'de onaylı selam, eşzamanlı dinleme, barge-in, baş hecesi, iki yeni yanıt, mimik/iki göz kırpma varyantı ve arka plana geçince mikrofonun kapanmasını cihaz üstünde ölç.
- Acceptance: Telefonlar ayrı ayrı kabul edilir; gerçek hoparlör, mikrofon, tutarlı yüz ve MBP kapanışı kanıtlanır. Kullanıcı sesi dışarı gönderilmez veya test kaydı tutulmaz.
- Evidence: -

#### MAS-025 — Series 7, Wi‑Fi Arama ve kesinti kabulü
- Status: OPEN
- Depends: MAS-023, MAS-014
- Work: Series 7'de metinsiz yüz, gerçek mikrofon/hoparlör, GPT ve Claude yol seçimi, özel erişim kopması ve yeniden bağlantı, yakın iPhone ve yalnız Wi‑Fi Arama senaryolarını test et. Kişiyi ve eylemi sesle/doğru ekranda doğrula.
- Acceptance: Gerçek kişiye arama yalnız açık ayrı kullanıcı onayıyla. Yanlış kişiyi aramaz; eski cevap oynatılmaz; Watch ve telefon yolları ayrı kanıtlanır.
- Evidence: -

#### MAS-026 — Kullanıma hazır teslim ve açık riskleri kapat
- Status: OPEN
- Depends: MAS-024, MAS-025
- Work: Sürüm, imza, hangi cihazların geçtiği, geri alma, özel eşleştirme ve kullanım adımlarını teslim et. Repo görünürlüğü, App Store veya otomatik yükleme gibi son onayları varsayma.
- Acceptance: Kabul kanıtı ve bilinen sınırlamalar görünür; kullanıcı isterse repoyu kendisi private yapar. Yeni kapsam yoksa sıra boş kalır.
- Evidence: -

## M5 — iPhone'da kotasız ses ve avatar

### Sprint 5.1 — Kaynak ve cihaz kapıları

#### MAS-032 — iPhone yerel STT ve metin tabanlı Claude akışının ilk bağlantısı
- Status: DONE
- Depends: -
- Work: iPhone önizlemesinde Türkçe WhisperKit ve Apple TTS; Worker'a yalnız metin ve sahte sağlayıcıyla SSE doğrulaması.
- Acceptance: Yetkisiz, sesli ve büyük gövdeler upstream'e gitmez; akış ilk veriyi sonunu beklemeden iletir. Eski cihaz akışı varsayılan kalır.
- Evidence: 3 Worker testi, 29 mevcut arka uç testi geçti; Swift/gerçek cihaz henüz çalıştırılmadı. Uçtan uca kabul MAS-034.

#### MAS-048 — Duix olmadan nötr avatarı çevrimdışı Türkçe konuştur
- Status: DONE
- Depends: -
- Work: Onaylı nötr DH_live Mini paketini CPU'da, ağ ve görüntü sunucusu olmadan, yerel 16 kHz Türkçe WAV ile çalıştır. Çalıştırıcı sabit upstream revizyonunu ve iki ağırlığın SHA-256 değerlerini doğrulasın; sadece tensör yüklesin. MP4 ile sesi yerel ve depo dışında tut.
- Acceptance: Aynı WAV ile tekrar çalıştırılabilen H.264/AAC çıktı, 336×336/25 FPS ve bir video karesi içinde eşleşen akış süreleri. Sessizlik ve konuşma karelerinde farklı ağız pozları gözlenir. Canlı cihaz ve mimik kalitesi kabulü MAS-033/034 kapsamında kalır.
- Evidence: 2026-12-11 DONE: Sabit DH_live Mini + iki SHA-256 ağırlıkla OSMesa/CPU üzerinden “Baba, naber?” işlendi. H.264 336×336/25 FPS, 62 kare, 2,480 sn video ve 2,479 sn AAC. Sessizlikte kapalı, konuşmada açık poz gözlendi. Görsel kabul ve gerçek iPhone/Watch testi yapılmadı; medya depoya eklenmedi.

#### MAS-050 — DH_live Mini Türkçe kapanış ve kimlik korunumu ölçümü
- Status: DONE
- Depends: MAS-048
- Work: B, P ve M içeren yeni yerel Türkçe WAV ile dört onaylı konuşma profilini yeniden üret. Dudak açıklığını kapanış ve ünlü boyunca zaman çizelgesinde karşılaştır. Aynı karedeki kaynak yüzle gözlük çevresini ve telin görünebildiği ağız bölgesini karşılaştır; nötr sonuçları ve telin seçilemediği örnekleri ayır.
- Acceptance: Kaynak kare eşleşmesi, kapanış/ünlü zamanları ve kimlik ayrıntıları için açık kabul veya gözlenebilir engel belgelenir. Ücretsiz, çevrimdışı, Duix’siz kalır. Kişisel görüntü ve ses GitHub'a yazılmaz.
- Evidence: 2026-12-11 DONE: eSpeak NG Türkçe fonem olaylarıyla dört CPU profili karşılaştırıldı. Her H.264 25 FPS/76 kare ve 3,040 sn, AAC 3,002 sn; fark <40 ms. 240 ms B ve 1040 ms P’de dört profilde dudak aralık kalıyor; açık A görüntüsü var ama diş teli açık karede güvenilir görünmüyor. 600 ms kaynak/çıktı eşleştirmesinde gözlük genel biçimi korunuyor. Bu bir ölçüm tamamlaması; MAS-033 görsel kabulden geçmedi.

#### MAS-052 — Çevrimdışı A/B için sabit görüntü gecikmesi ekle
- Status: DONE
- Depends: MAS-050
- Work: DH önizleme aracında 0–5 karelik isteğe bağlı gecikme. Varsayılan sıfır. Ses ve kare sayısı aynı kalır; ayar cihaz uygulamasına taşınmaz.
- Acceptance: Sentetik FFmpeg testi sıfır ve üç kare davranışını doğrular. İki Türkçe cümle ve dört profilde sekiz karşılaştırmanın ses özeti ve kare sayısı değişmez; görüntü/ses uzunluğu farkı <40 ms.
- Evidence: 2026-12-11 DONE: Çevrimdışı --delay-frames eklendi, varsayılan 0. İki sentetik FFmpeg testi geçti. İki cümle × dört profilde 0/3 kareli sekiz A/B çiftinde ses özeti ve kare sayısı eşit; A/V süre farkı 32–38 ms. Üretim ayarı ve kişisel medya değişmedi.

#### MAS-051 — DH_live Mini dudak kapanış gecikmesini gider
- Status: DONE
- Depends: MAS-050, MAS-052
- Work: Aynı eSpeak NG WAV ve fonem zamanlarıyla upstream Audio2bs pencere/başlangıç kırpmasının video saatine etkisini ölç. Sabit ofsetin bütün örneklerde işe yarayıp yaramadığını birden çok Türkçe cümlede karşılaştır. Gerekirse onaylı kapalı ağız referansını yalnız B/P/M ve sessizlikte, yumuşak geçişle kullanmayı deneysel olarak sınat; yüz ve gözlük katmanını değiştirme.
- Acceptance: Dört ifade için B/P/M kapanışları ve açık A önce/sonra karelerle doğrulanır. Ses kesilip uzatılmaz ve <40 ms toplam akış farkı korunur; diğer seslerin doğallığı bozuluyorsa düzeltme üretimde açılmaz. Tel koruması MAS-033 için ayrı kabul ölçütüdür. Duix, ücretli servis, IPA/APK veya medya paylaşımı yok.
- Evidence: 2026-12-11: Ağız içi koyu piksel oranıyla ±120 ms tarandı. Bu tek WAV'da dört profilde 120 ms daha eski görüntüyü seçmek B/P/M ile açık A'yı mevcut sıralamadan daha iyi ayrıştırdı. Bu kaba ölçü, kesin ofset veya görsel kabul değildir; ikinci farklı cümle ve kare incelemesi gerekli. İkinci cümlede nötr profil: üç kare (120 ms) gecikme 240/400 ms B kapanışlarını ve 320/560 ms A açılışlarını örnek karelerde iyileştirdi. 94 kare/25 FPS; AAC içeriği değişmedi, toplam A/V süre farkı 32 ms. Üretim ayarı değişmedi; diğer profiller ve P/M kabulü açık. İki cümle dört mimikte tekrar karşılaştırıldı: erken B ve açık A örnekleri genel olarak iyileşti, fakat 1040 ms P ve 1480 ms M hâlâ bazı profillerde aralık; 1480 ms M'de dört profil de koyu ağız alanı ölçüsünde kötüleşti. Sabit ofset üretim için doğrulanmadı; sıradaki iş zaman işaretli, yalnız ağız bölgesine uygulanan geçici kapanış denemesi. | 2026-12-11: Piksel tabanlı kapanış maskesi bazı P/M karelerinde çift dudak çizgisi bıraktı, elendi. DH hareket katsayılarında üç kare gecikme ve B/P/M anında kapalı ağız değerine yumuşak geçiş, iki cümle × dört profilde denendi; ses özetleri değişmedi. Çift çizgi yok, fakat endişeli/ciddi açık kalan bazı M ve P örnekleri var. Sabit ortak ağız değeri yerine profil bazında doğrulanmış kapalı ağız değeri denenecek; üretim değişmedi. | 2026-12-11 DONE: Yalnız çevrimdışı --closure-events: B/P/M aralığında DH hareket katsayıları yumuşakça sıfıra çekiliyor; yüz yaması yok. İki Türkçe cümle × dört profil: örnek kapanışlarda tahmini dudak aralığı ≤0,465 px, açık A ≥5,337 px; sekiz ses özeti eş, A/V farkı 32–38 ms. İlk cümledeki P/M iyileşti; ikinci cümlede eski yöntemden küçük sayısal gerilemeler subpiksel kaldı. Üretim varsayımı değişmedi. Tel ve gerçek cihaz ayrı.

#### MAS-053 — Tel görünürlüğünü koruyan konuşma örneğini araştır
- Status: BLOCKED
- Depends: MAS-051
- Work: Onaylı nötr ve speech_ready klipleri konuşma temeli olarak koru. Telin göründüğü smile_wink klibini yalnız diş ayrıntısını karşılaştırmak için kullan; konuşma tabanı olarak kullanma. Açık A karesinde dişin gerçekten göründüğü bölgeyi ve kapalı B/P/M karelerini ayrı incele. Yalnız gerçek diş görünüyorsa referansa sadık, çift katman üretmeyen çevrimdışı düzeltmeyi dene.
- Acceptance: Tel görünürlüğü ile gözlük ve alt dudak biçimi, açılan ve kapanan ağızda önce/sonra karelerle kontrol edilir. Kaynakta olmayan diş, tel veya yüz ayrıntısı icat edilmez. Örnek yeterli değilse izlenebilir bir engelle kapat ve üretim ayarını değiştirme.
- Evidence: 2026-12-11: 20 kaynak karelik incelemede nötr/listening, soft_smile, speech_ready ve joy referanslarında tel görünmüyor. Mevcut smile_wink referansında tel seçiliyor; bu yalnız karşılaştırma referansı. Yeni medya GitHub'a eklenmedi. | 2026-12-11 BLOCKED: 320/560 ms açık A karelerinde üst diş yüzeyi ayırt edilemiyor; 2400 ms örneğinde ince parlak hat var ancak tel seçilmiyor. Mevcut diş teli referansı yalnız geniş gülümseme, konuşma tabanı olarak kullanılmayacak. Açılma koşulu: mevcut onaylı arşivde normal konuşma açıklığında teli seçilen kaynak veya gerçek üst diş yüzeyini koruyan alternatif çevrimdışı render. Tel çizilmedi, kişisel medya paylaşılmadı.

#### MAS-033 — Onaylı klipleri DH_live Mini ile gerçek dönüştür ve görsel kaliteyi denetle
- Status: BLOCKED
- Depends: MAS-048, MAS-050, MAS-051, MAS-053
- Work: Onaylı kısa klipleri önce nötrde, sonra diğer ruh hallerinde yerel avatar verisine çevir. MiniMates, ücretsiz bulut GPU veya yeni açık medya yok.
- Acceptance: Aynı Türkçe sesle B/P/M kapanışı, açık A, gözlük, tel ve mimik kontrolü. Üretilen kişisel medya depoya eklenmez.
- Evidence: 2026-12-11: Resmî arşivdeki dört model indirildi; üç hazırlık ağırlığı SHA-256 ile sabitlendi. Onaylı nötr klipten CPU ile 336×336, 25 FPS, 154 video karesi ve 77 eşleşen poz kaydı hazırlandı. Orijinal klip değişmedi. Açılma koşulu: güvenli yerel görüntüleyici/renderer ile aynı Türkçe sesin gerçek dudak hareketini üretip B/P/M, açık A, gözlük ve teli gözle doğrulamak. Hazırlanan paket konuşan video değildir. | 2026-12-11 OPEN: MAS-048: yerel renderer ve ilk gerçek Türkçe çıktı artık var. Aynı sesle kalan konuşma profillerini işle ve ağız, gözlük, tel ve mimikleri denetle. | 2026-12-11 BLOCKED: Nötr, hafif gülümseme, endişeli ve ciddi kaynaklar aynı WAV ile CPU’da gerçek videoya dönüştü. Dördü 62 kare; ses/görüntü 1 ms farkla bitti. Örnek karelerde kapalı ve açık ağız görüldü, ifadeler ayrışıyor; açık ağız karelerinde diş teli güvenilir şekilde seçilemiyor, P/M bu cümlede yok. Açılma koşulu: farklı fonemli örnek ve kaynakla karşılaştırılmış gözlük/tel koruması. Üretim bağlantısı yapılmadı.

#### MAS-049 — iPhone önizlemesinde yerel açılış ve söz kesme
- Status: DONE
- Depends: MAS-047
- Work: Mikrofon açıldıktan sonra onaylı açılış cümlesini Apple Türkçe sesinden, mevcut yerel yedek kurallarını koruyarak söyle. Açılış için uzak bir uç çağırma. Kullanıcı konuşmaya başladığında mevcut tur numarasıyla hazırlanan veya oynayan karşılama iptal edilsin; eski callback yeni tura sızmasın.
- Acceptance: Kaynakta çağrı yalnız ilk açılışta, mikrofon aktifken ve yerel sesle yapılır. İptal, normal kapanış ve hata geçişleri test edilir; fiziksel iPhone kabulü ve Watch ayrı kalır. IPA/APK ve canlı sağlayıcı çağrısı yok.
- Evidence: 2026-12-11 DONE: iPhone deney modunda mikrofon başlatıldıktan sonra onaylı Türkçe açılış yerel Apple TTS ve mevcut MOSS yedeğine bağlı; açılış endpointi kullanılmaz. Swift 6.2.4: normal akış, sentez sırasında tur değişimi, oynatma sırasında yeni tur, hata ve görev iptali için 5 kontrol geçti. iOS/watchOS kaynak ayrıştırma ile akış regresyonu geçti; Apple SDK ve gerçek cihaz kabulü yok.

#### MAS-054 — Claude önizlemesi için harcama ve hız sınırını çevrimdışı hazırla
- Status: DONE
- Depends: MAS-032
- Work: Mevcut MAS-034 güvenlik işini bağımsız ayır. /v2/reply için doğrulanmış isteklerden önce güvenli bütçe rezervasyonu ve hız sınırlama sözleşmesi tasarla; eşzamanlı istek, takvim dönümü, yetersiz bütçe, rezervasyon servisi hatası ve iptali sahte uçlarla test et. Canlı sağlayıcı, dağıtım veya ücret yok.
- Acceptance: Bütçe/hız kapısı güvenli biçimde kapalı kalır; reddedilen veya ölçülemeyen istek sağlayıcıya ulaşmaz. Sınırlar değiştirilmeden önce mevcut fiyat ve ücretsiz çalışma koşulları resmî kaynakla doğrulanır; sahte rezervasyon tek başına canlı sert sınır diye raporlanmaz.
- Evidence: 2026-12-11 DONE: Sabit dakika ve UTC ay için atomik SQLite rezervasyonu; geçersiz/eksik ayar, limit, kesinti ve iptalde Claude çağrısı yok. Altı yerel Node/SQLite ve sahte sağlayıcı testi geçti. Cloudflare veya Claude üzerinde ayar/harcama/çağrı yok; gerçek harcama sınırı ayrı workspace ayarıyla doğrulanmalı.

#### MAS-055 — Apple ses işaretini ortak zaman çizelgesine çevirmek için kaynak hazırla
- Status: DONE
- Depends: MAS-040, MAS-051
- Work: Apple ses sentezinin fonem işaretini yalnız hangi PCM tamponuna ait olduğu doğrulanırsa 16 kHz saatine çevir. Bayt hizası, kaynak formatı ve tamponlar arası ofseti denetle. İşaret yoksa, belirsizse veya sırası yanlışsa dudak override kapalı kalsın.
- Acceptance: Sentetik tamponlar arası örnek ve geçersiz girdi testleri geçer; AVFAudio callback ve gerçek Türkçe ses davranışı henüz kabul sayılmaz. eSpeak zamanını Apple sesine taşıma; uygulama davranışını değiştirme.
- Evidence: 2026-12-11 DONE: Swift 6 sentetik zaman çizelgesi geçti: 48 kHz iki tampondan 16 kHz kapatma aralıkları; belirsiz sahip, yanlış ofset/hiza, geriye giden/çakışan işaret, desteklenmeyen hız ve seyrek durumda override boş. Kaynak adaptörü AVFAudio'ya bağlanmadı; MAS-056 gerçek cihazı bekliyor.

#### MAS-056 — iPhone Türkçe Apple sesinde gerçek fonem işaretlerini doğrula
- Status: BLOCKED
- Depends: MAS-055
- Work: İlk izinli gerçek iPhone kabulünde, aynı Apple tr-TR sesiyle kullanıcının seçtiği “Babacım, seni çok seviyorum” ile bir P içeren cümle kullan. Callback sırasını, tampon ve bayt ofseti ilişkisini ve eşleşen ses dalgasını cihazda ölç. Tampon eşlemesi kesin değilse tahmin etme; ses normal devam eder, override açılmaz.
- Acceptance: Gerçek iPhone’da B/P/M işaretleri aynı PCM’ye güvenilir bağlanırsa isteğe bağlı önizlemeye geç; ses ve işaretleri yalnız cihazda tut, araya girince eski turu at. Model kaynağı/tel ve saatte canlı aktarım ayrı kabul edilir.
- Evidence: 2026-12-11 BLOCKED: Apple iki callback ve tampon içi bayt ofsetini belgeliyor, seçili tr-TR sesinde sıralama/tampon eşleme deneyi yok. Açılma koşulu: izinli cihaz önizlemesi; IPA/APK üretilmedi. MAS-055 yalnız dönüşüm sözleşmesi.

#### MAS-057 — Duix ve yüz kalitesinden bağımsız Watch medya alıcısını sına
- Status: DONE
- Depends: MAS-040
- Work: Var olan ses saati üstünde anonim/sentetik PCM ve küçük BGRA kareleri alacak kaynak düzeyi önizleme kutusu oluştur. Boyut, oturum, yeni tur, sıra ve geç gelen paketi denetle. Araya girince ve arka plana geçince eski sesi/kareyi at.
- Acceptance: Swift sentetik testinde kare ses saatinden önce çıkmaz, tekrar/sıra hatası reddedilir, iptalden veya oturum yenilemeden sonra bayat paket çalışmaz. Canlı ağ/Watch oturumu, gerçek medya ve paketleme kullanma.
- Evidence: 2026-12-11 DONE: Swift 6 kaynak testi: ses saati, boyut, sıra, iptal, eski oturum ve arka plan doğrulandı; altı MAS-040 regresyon grubu geçti. Anonim 64×64 BGRA ve PCM dışında gerçek medya yok. WatchConnectivity entegrasyonu ve cihaz/hoparlör kabulü yapılmadı.

#### MAS-058 — Watch sentetik ölçüm göndericisi ve iptal protokolünü hazırla
- Status: DONE
- Depends: MAS-057
- Work: Güvenli anonim ses/kare deneyi için teker teker paket gönderen küçük gönderim durumu hazırla. Her gönderim için ACK veya hata/timeout bekle; iptalde eski kuyruğu ve yoldaki yanıtı geçersiz kıl. Ağ bağlama veya gerçek veri yok.
- Acceptance: Sahte bağlantıda bir paket uçuşta, başarısızlıkta otomatik tekrar yok, iptal/yeni oturumdan sonra eski ACK hiçbir işi başlatmıyor. Tamamlandı sinyali son ses teslimine göre sıra koruyor. Gerçek WatchConnectivity teslim testi ayrı.
- Evidence: 2026-12-11 DONE: Swift 6 sahte uçtan uca testinde bir paket uçuşta, ses bitişten önce, timeout ve red otomatik tekrarsız; iptalde kuyruk/önceki ACK geçersiz. Ağ ve gerçek cihaz yok. Saat hoparlörü, bağlantı ve kilitli iPhone kabulü MAS-034/025 kapsamında.

#### MAS-059 — WatchConnectivity için kapalı-varsayılan anonim paket deneyi ekle
- Status: DONE
- Depends: MAS-057, MAS-058
- Work: Aynı WCSession delegesiyle, yalnız iki uygulama da geliştirici bayrağıyla açılmışsa, ön plandaki saatten başlatılan sentetik aktarım deneyi ekle. Gerçek konuşma/medya/kimlik bilgisi aktarma; gönderimde sıra, onay, kesinti ve eski oturum kurallarını koru.
- Acceptance: Dört paketlik sentetik uç testi, iOS/watchOS Swift ayrıştırma ve Xcode proje sözdizimi geçer; varsayılan kullanım değişmez. Gerçek SDK derlemesi, saat hoparlörü ve fiziksel teslim başarısı bu işin kabulü değildir.
- Evidence: 2026-12-11 DONE: Geliştirici bayrağıyla aynı eşleşmiş WCSession delegesinde nonce ve dört sentetik paket yolu eklendi; gerçek mikrofon akışı bu modda çalışmaz. Üç Swift sentetik alıcı/gönderici/protokol testi, iki Apple hedefi kaynak ayrıştırması ve plutil proje kontrolü geçti. Xcode derleme, kurulum ve fiziksel bağlantı yok.

#### MAS-061 — Anonim saat deneyinde ses ve kare oynatmayı kaynakta bağla
- Status: DONE
- Depends: MAS-059
- Work: Yalnız mevcut geliştirici modu için kısa sentetik ton ve iki sentetik renk karesi kullan. Ses oynatıcı konumunu 16 kHz saate çevir, gelen kareleri bu saate göre göster. Ön plandan çıkınca, bağlantı kopunca ve kesilince temizle.
- Acceptance: PCM/WAV ve kare zamanlaması yerel testlerden geçsin; eski oturum, fazla paket ve üretim medyası kabul edilmesin. Gerçek hoparlör, ekran ve Apple SDK doğrulaması MAS-060'da açık kalsın. Derleme ve kişisel medya yok.
- Evidence: 2026-12-11 DONE: Beş sıralı paket, 16 kHz WAV, iki PCM saatine bağlı kare ve yabancı veri reddi yerel Swift testlerinden geçti. Inbox/outbox ve iOS/watchOS ayrıştırma kontrolleri geçti. Apple SDK derlemesi ve gerçek cihaz testi yok.

#### MAS-060 — Eşleşmiş cihazlarda anonim aktarımı ölç
- Status: BLOCKED
- Depends: MAS-061
- Work: İlk yetkili cihaz testinde iki uçta geliştirici modunu aç; saat ön planda ve şarjda değil, telefon kilitli, laptop kapalı. Önce anonim paketlerin geçiş ve ACK sürelerini ölç; sonra gerçek hoparlör/kare ve araya girme ölçümlerini ayrı test et. Cihaz kabulü olmadan başarı ilan etme.
- Acceptance: Gerçek iPhone ve Apple Watch sonuçları, kilitli telefon, kopan bağlantı, eski oturum, ilk ses/kare ve kesinti olarak ayrı kaydedilir. Kaynak testi veya eş cihazın uyanması fiziksel kabul değildir.
- Evidence: 2026-12-11 BLOCKED: Yetkili cihaz paketi ve Watch doğrulaması yok; MAS-059 ve MAS-061 aktarım ve oynatma için kaynak sağlar; fiziksel ölçüm yok.

#### MAS-034 — iPhone ve Series 7 uçtan uca konuşma, video ve iptal
- Status: OPEN
- Depends: MAS-032, MAS-033, MAS-047, MAS-054, MAS-058
- Work: Sert harcama ve hız sınırı, parçalı TTS ses kuyruğunu gerçek iPhone’da ölçme, DH_live Mini oynatma ve WatchConnectivity taşıması. İlk sesi ve görüntüyü ölç; araya girince eski tura ait medyayı at. Kilitli iPhone, mobil veri ve kapalı laptopu dene.
- Acceptance: Gerçek saatten yeni soru, uygun yeni ses ve video, doğru mimik, kesintide tekrar etmeme. Apple derleme/imza ve sağlayıcıyı canlı açma izinleri korunur.
- Evidence: -

#### MAS-046 — Türkçe akışı konuşulabilir bölümlere ayır
- Status: DONE
- Depends: MAS-032
- Work: MAS-034'ün DH_live ve Watch gerektirmeyen kısmını ayır. Birden fazla akış parçasında tamamlanan cümleyi gecikmeden kuyruklayacak saf Swift bileşen yaz. Türkçe kısaltma, sayı/sürüm, tırnak, uzun metin, son eksik cümle ve kesmede gecikmiş veri için sentetik test ekle.
- Acceptance: Bitmemiş son parça veya iptalden sonra gelen metin ses kuyruğuna verilmez; başarılı bitişte kuyrukta kalan metin bir kez çıkabilir. Claude çağrısı, gerçek TTS akışı, avatar ve Watch teslimi bu göreve dahil değil.
- Evidence: 2026-12-11 DONE: Swift 6.2.4 üzerinde yedi örnekte karakter akışı ve tüm iki parça sınırları, Türkçe kısaltma/sayı/alıntı, iptal, uzun cevap ve UTF-8 bütçesi geçti. TTS/Watch akışına henüz bağlı değil.

#### MAS-047 — iPhone önizlemesinde Claude cümlelerini geldikçe seslendir
- Status: DONE
- Depends: MAS-032, MAS-035, MAS-036, MAS-046
- Work: MAS-034'ün avatar gerektirmeyen kısmı. Son olaydan önce gelen tamamlanmış cümleleri Apple Türkçe sesine, yalnız hata olursa MOSS'a ver. En çok iki ses tamponu, tek hoparlör hattı ve nesil iptali. Eksik/hatayla biten son kısmı seslendirme.
- Acceptance: Sahte SSE ile ilk cümle normal kapanıştan önce çıkar; yanlış ve eski çağrılar sırayı etkilemez. Bu görev iPhone/Watch canlı kabulü, DH_live veya üretim yayını değildir.
- Evidence: 2026-12-11: Swift SSE ve kuyruk testleri, iOS kaynak sözdizimi, 29 arka uç ve 3 Worker testi geçti. Apple SDK derlemesi, gerçek ses oynatma ve Claude çağrısı yapılmadı.

### Sprint 5.2 — Ücretsiz iPhone ses katmanı

#### MAS-035 — Silero konuşma algılamasını iPhone önizlemesine bağla
- Status: DONE
- Depends: MAS-032
- Work: İzinli mikrofonun yankı azaltılmış 16 kHz PCM akışında Silero'yu yerelde çalıştır. Model durumunu tek sırada tut; konuşmanın başından önce 250 ms sesi koru. Konuşma başlangıcı mevcut yanıtı iptal eder; uygulama kapanınca sırayı at. Model yoksa/hata verirse/geride kalırsa eski enerji algılamasına dön.
- Acceptance: Kaynak, yerel model sözleşmesi ve yalnız iPhone hedefi doğrulanır. WhisperKit Türkçe STT, Watch ve Android yolu değişmez. Gerçek gürültü ve araya girme ölçümü MAS-037.
- Evidence: 2026-12-11: Swift sözdizimi, yalnız iPhone paket bağları ve model pinleri kontrol edildi. Core ML cihazda çalıştırılmadı.

#### MAS-036 — Apple Türkçe sesi ana tut, MOSS-TTS-Nano'yu yerel yedek bağla
- Status: DONE
- Depends: MAS-032
- Work: Önce Apple tr-TR ile üret. Apple sesinin üretimi hata verirse ve yerel model hazırsa MOSS'u kullan. İptalde MOSS'u çalıştırma. MOSS tamponunu tek 16 kHz mono PCM/WAV sözleşmesine dönüştür; boş/yarım ses oynatma. Klonlama, bulut TTS ve konuşma sırasında model indirme yok.
- Acceptance: İki motorun kod yolu ayrı; ana varsayılan Apple; iPhone hedefi iOS 18+; Apple Watch'a TTS paketi bağlanmaz. Gerçek Türkçe okuma ve cihaz gecikmesi MAS-037.
- Evidence: 2026-12-11: Apple → iptal kontrolü → MOSS sırası statik denetlendi. 29 Python ve 3 Worker regresyon testi geçti; ses cihazda çalıştırılmadı.

#### MAS-037 — Silero ve MOSS'u gerçek iPhone'da doğrula
- Status: BLOCKED
- Depends: MAS-035, MAS-036
- Work: Hazırlanmış modellerle “Karıcım ara”, “Saat kaç?” ve birkaç normal Türkçe cümleyi sessizlik, TV, kendi sesi ve gerçek araya girme koşullarında dene. İlk hecenin korunmasını, yanlış kesmeleri ve eski yanıtın geri gelmemesini ölç. Apple ana sesi, zorlanmış Apple hatasında MOSS çıkışı, model eksikliği ve iptali ayrıştır.
- Acceptance: İlk sese ve kesmeye kadar geçen süre, Türkçe telaffuz ve kaçan kesmeler kayıt altına alınır. Kullanıcı onayından önce gerçek arama veya imzalı paket yok.
- Evidence: Açılma koşulu: Xcode 26 ve iOS 18+ test cihazı, yerel Core ML modelleri ve mevcut derleme izin kapısı. Henüz cihaz çalıştırılmadı.

### Sprint 5.3 — Duix-Mobile kaynak denetimi ve bağımsız hazırlık

#### MAS-038 — Duix kodunu MASAL ile eşle, doğrudan kullanım ve referansı ayır
- Status: DONE
- Depends: -
- Work: Duix'in sabit commit'inde iOS SDK ve Metal çıkışını, Android render/ses/JNI yolunu, örnek avatar kaynaklarını, yayın ve lisans sınırlarını incele. MASAL'ın yerel ses, mimik ve nesil iptaliyle nelerin uyuştuğunu ayır.
- Acceptance: Somut dosya/simge referansları, doğrudan kullanım/referans/almama kararı, özel yüz ve Watch kapıları [Docs/DuixMobileAudit.md](Docs/DuixMobileAudit.md) içinde. Deneme veya cihaz kabulü gibi sunma.
- Evidence: 2026-12-11: Duix 690fe81 ve MASAL 5858835 kaynakları incelendi. SDK kodu veya ağırlıkları projeye alınmadı.

#### MAS-039 — Duix materyallerini kullanma ve izole cihaz deneyi için sahip onayı
- Status: OWNER APPROVAL
- Depends: MAS-038
- Work: Community License, atıf, kullanım eşiği, hazır avatar/model ZIP hakları ve ONNX Runtime/OpenCV/ncnn gibi ikililerin koşullarını ayrı kontrol et. Yalnız yerel deneme için sabit sürüm, kaynak listesi, boyut ve SHA256 bekle; ağsız kurulum planı hazırla. Cihaz deneyi için ana MASAL paketinden ayrı, yalnız örnek/sentetik içerik kullanan deney ve derleme sınırını netleştir.
- Acceptance: İzole kullanım ve gerekiyorsa test derlemesi açıkça onaylı; ücret yok, hazır avatar hiçbir kişinin yerine geçmez, lisansı kanıtlanmamış parça kullanılmaz, açık repoya SDK/ağırlık/kişisel medya konulmaz. Uzaktan indirme, izin değiştirme ve normal sürüm paketleme onaylanmış sayılmaz.
- Evidence: 2026-12-11: Sahip Duix’i şimdilik bekletmeyi ve ilk sürümü Duix’siz değerlendirmeyi seçti. SDK eklenmez ve test uygulaması derlenmez. Yalnızca sahip yeniden isterse ele alınır; MAS-034 bunu beklemez.

#### MAS-040 — Duix bağımlılığı olmadan ortak PCM, kare ve iptal sözleşmesini hazırla
- Status: DONE
- Depends: MAS-038, MAS-035, MAS-036
- Work: 16 kHz mono PCM16, yanıt nesli, parça sırası, ortak PTS, ses ve video sahipliği ile sınırlı tampon sözleşmesini mevcut MASAL test düzenine ekle. Sahte motorla hazırla/başlat/besle/bitir/iptal/yeniden başlatı ayır; gerçek model veya Watch bağlantısı taklit sonuç olarak etiketlensin.
- Acceptance: Geç veya eski kare/ses atılır, doğal bitiş kesmeden ayrılır, motor hatasında normal yüz/ses yolu korunur. 10 klip, iki onaylı tek göz kırpma ve 12+3 bekleme akışı değişmez. Apple Türkçe ana ve MOSS yalnız yedek kalır. SDK, cihaz paketi veya ücretli çağrı gerekmez.
- Evidence: 2026-12-11 DONE: Swift 6.2.4 üzerinde altı sentetik grup, 250 tekrar/nesil senaryosu geçti. 12 varlığın hash ve kare sayısı, 6.400 Android / 64 Apple bekleme sırası, 29 Python ve 3 Worker testi geçti. Canlı motor/cihaz yok.

### Sprint 5.4 — Duix mobil/Watch karşılaştırması ve seçim

#### MAS-041 — iPhone'da Duix hazır avatarı ve bağımsız video kare çıkışını ölç
- Status: OPEN
- Depends: MAS-039, MAS-040
- Work: Xcode ve gerçek iPhone'da yalnız onaylı izole deney. Standart yerel PCM'yi GJLDigitalManager oturumuna ver. İç render callback'inden sahipliği güvenli kare/PTS çıkar; audio sampleBuffer'ı video sanma. Tek ses çıkışı, doğal bitiş, kesme ve yeniden giriş dene. Model kurulumu sonrası uçak modu ve ağ gözlemi yap.
- Acceptance: Gerçek video kareleri, ilk görüntü/ilk ses, A/V farkı, kesme süresi, RAM/ısı ve 5 dk performansı kayda girer. İlk hece/son paket kaybolmaz, eski tura kare dönmez. Gerçek iPhone veya kare çıkışı yoksa BLOCKED; bu test Watch kabulü değildir.
- Evidence: -

#### MAS-042 — Android'de Duix RenderSink ve native modülü doğrula
- Status: OPEN
- Depends: MAS-039, MAS-040
- Work: DUIX + RenderSink ile ImageFrame'in ham tamponu, maske, renk düzeni ve yeniden kullanım ömrünü gerçek ARM64 cihazda doğrula. PCM girişini, adlandırılmış hareketi ve stopPush/stopAudio farkını test et; eski JNI/NDK, paket boyutu ve 16 KB native uyumunu kaydet.
- Acceptance: Normal Android akışı değişmeden isteğe bağlı demo çalışır; maske/kare bozukluğu, çift ses, eski tur ve arka plan mikrofonu olmaz. 16 KB doğrulanmadan dağıtım veya başarı kaydı yok. Ana APK derlenmez.
- Evidence: -

#### MAS-043 — Masal için ücretsiz, yerel ve yeniden üretilebilir özel avatar paketi yolu bul
- Status: BLOCKED
- Depends: MAS-038
- Work: Önce sentetik veya lisanslı bir kaynakla Duix-Mobile'a uygun model hazırlama/aktarma aracının kanıtını bul. Çıktının hem temel kaynak hem avatar modeli gereklilikleri, ağırlık lisansı, kabul ettiği formatlar ve donanımı kaydet. Sonra kanıt varsa mevcut onaylı klipleri yalnız yerelde değerlendirecek güvenli A/B hazırla.
- Acceptance: Kişisel fotoğraf/ses yükleme, sağlayıcıya gönderme, ücretli servis veya izin atlatma yok. Yerelde tekrar üretilebilen paketle B/P/M kapanışı, A açıklığı, alt dudak, gözlük ve tel ayrıntıları korunur. Duix-Avatar'ın MP4 çıktısı tek başına yeterli değildir.
- Evidence: İncelenen Mobile checkout'ta doğrulanmış fotoğraf/klip → kişiye özel model üretim yolu bulunmadı. Açılma koşulu: resmi veya lisansı doğrulanmış uyumlu yerel hazırlama aracı ve sentetik kanıt.

#### MAS-044 — iPhone çıktısını Series 7'ye senkronlu aktar ve iptali doğrula
- Status: OPEN
- Depends: MAS-041
- Work: Duix yalnız iPhone'da. Anonim kısa ses+videoyu ortak PTS ile, üretimden sonra değil akarken, Series 7'ye taşıyabilecek yolu ayrı deneyde ölç. WatchConnectivity ayar kanalını medya kanalı sayma. Kilitli iPhone + mobil veri + kapalı laptop, bağlantı değişimi, geç gelen paket ve araya girme senaryolarını ölç.
- Acceptance: Saatte yalnız yüz, ses ve canlı hareket birlikte; kesmede eski ses/görüntü tekrar oynatılmaz; laptop/ücretli altyapı yok. Dosya aktarımı veya önceden hazırlanmış klip canlı kanıt sayılmaz. Kilitli iPhone yolu çalışmazsa BLOCKED.
- Evidence: -

#### MAS-045 — Aynı Türkçe sesle DH_live Mini ve Duix karşılaştır, motoru değiştirme kararını kaydet
- Status: OPEN
- Depends: MAS-033, MAS-041, MAS-042, MAS-043, MAS-044
- Work: Aynı ses, portre, senaryo ve cihaz koşullarıyla ilk ses/kare, dudak kalitesi, A/V farkı, iptal, ısı/bellek ve ağ/ücret bağımlılığını kıyasla. Sayısal kabul sınırlarını ölçümden önce belgeye yaz. Hazır avatarın teknik ölçümü kişisel yüz kabulünden ayrı tutulur.
- Acceptance: Yalnız gerçek kanıt üstünse ve lisans/mahremiyet koşulları sağlanırsa kullanıcıya motor değişimi önerilir; aksi halde DH_live Mini ve mevcut animasyonlar korunur. Bu sprint IPA/APK, üretim bağımlılığı veya otomatik ana dal birleşimi yetkisi vermez.
- Evidence: -
