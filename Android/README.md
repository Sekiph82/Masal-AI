# MASAL AI — Android konuşma istemcisi

Uygulama özel MASAL Windows sunucusuyla çalışır. Normal kullanımda yalnız yüz gösterilir; bağlantı ve kişi eşleşmesi için ayrı, cihaz içi bir ayar penceresi var. İlk kurulumda pencere açılır; daha sonra yüze uzun basarak ulaşılabilir. Mikrofon açılışta ön planda ve sistem izniyle çalışır. Yüze kısaca dokunmak isteğe bağlı susturma/açma kısayoludur, konuşmak için gerekmez.

1. Windows sunucusunun HTTPS adresi ve en az 32 karakterlik cihaz erişim anahtarıyla eşleştir. Anahtar ve “Karıcım” numarası Android Keystore ile şifrelenir; kaynak kod veya paket içinde bulunmaz.
2. Yerel, kamuya açık CA ile imzalanmamış sertifika kullanılıyorsa Windows’ta doğruladığın SHA‑256 **sertifika** parmak izini ayrıca gir. HTTPS adresinin adı/IP’si sertifikanın SAN alanıyla eşleşmeli; yanlış ad veya parmak izi kabul edilmez. Parmak izini ağ üzerinden iletilen bir uyarıdan değil, sunucudan güvenli kanalla al.
3. İsteğe bağlı olarak “Karıcım” numarasını sistem rehber seçicisinden seç ya da elle gir. Uygulama rehbere toplu erişim istemez. Eşleşme yoksa tahmin etmez. Arama komutundan sonra Android Telefon ekranı açılır, aramayı sistem üzerinden sonlandırmak/başlatmak kullanıcıya kalır.

## Davranış

İzin verilince mikrofon Türkçe açılış isteğiyle birlikte çalışır. Yeterince uzun kullanıcı sesi mevcut oynatmayı ve eski yanıt/arama işlemlerini iptal eder; ilk hece için 250 ms kayıt öncesi tampon korunur. Sessizlik algılandığında mono 16 kHz PCM16 WAV, ağa geçici istek olarak gönderilir ve kaydedilmez. Sistem yankı giderimi kullanılır; giderim sağlanmıyorsa sesli yanıt sırasında daha yüksek giriş eşiği kullanılır, gerçek cihazda ayrıca doğrulanmalıdır. Arka plana geçince mikrofon, oynatma, ağ yanıtı ve bekleyen eylemler iptal edilir.

Dudaklar ses oynatıcısının zamanındaki Vislign verisine göre yalnız kapalı ağızlı ana portre üzerinden hareket eder. Gözlük kenarı dudak hareketine katılmaz. Gelen ifade, yanıt sırasında hafif kaş ve baş değişikliği olarak ve ardından V4 sessiz klibiyle görünür. V4 dosyaları varsa `Assets/Animations/V4` dizininden alınır; yoksa yerel nötr portre kullanılır.

## Henüz cihazda teyit edilmesi gerekenler

- İlk kurulum, yanlış sertifika parmak izi, geçerli TLS ve mikrofon izni; ağ ve izin hatalarından kurtulma.
- Hoparlörden açılış sırasında araya girme (kulaklık ve normal hoparlör ile ayrı), ilk hecenin tutulması, yankının yanlış tur başlatmaması.
- İki farklı gerçek soru, güncel sesli cevaplar ve gözle görülür dudak eşleşmesi. Araya girince veya arka plana geçince eski cevapların hiçbirinin oynatılmaması.
- “Karıcım” için boş eşleşme, eşleşmiş numara ve iptal edilen yanıt durumları; yalnız sistem arama ekranının çağrılması.
- 10 V4 döngüsünün telefon üzerinde sorunsuz açılması, ekran ve mikrofonun arka plan davranışı.

Android SDK/cihaz doğrulaması ve APK derlemesi, proje tamamlanana kadar özellikle ertelenmiştir.
