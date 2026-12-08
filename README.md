# MASAL AI · Apple Watch prototipi 0.1

Saat için SwiftUI prototipi. Saat uygulaması işlemleri yerel yürütür; Companion hedefi iPhone üzerinden kurulum paketi içindir.

- Yüze dokun → mikrofon açılır. Yüz hafifçe yaklaşır ve saat titreşir.
- Konuşmayı bitirince yaklaşık bir saniye sonra onaylanan “Baba, naber?” yanıtı oynar. İkinci dokunuş beklemeyi atlar.
- Yanıtın görsel karesi ses oynatıcısının zamanından seçilir. Ekranda metin veya oynatıcı kontrolü yoktur. İlk mikrofon izni diyaloğu watchOS’a aittir.
- Ses yalnızca yerel konuşma algısı için kullanılır. Geçici kayıt akış bitince veya ekran kapanınca silinir. Sözcük tanıma, AI bağlantısı ve anlık yanıt bu prototipte yoktur.
- Paket Masal’ın görsellerini içerir. Herkese açık bir depoya yüklemeyin.

## Xcode ile deneme

1. Mac’te saatin watchOS sürümüyle uyumlu Xcode’u açın; watchOS desteği kurulu olmalı.
2. `Masal.xcodeproj` dosyasını açıp **MasalInstaller ve Masal → Signing & Capabilities** altında kendi Apple Developer takımınızı seçin. Örnek kimlik atanamıyorsa size ait benzersiz bir bundle ID girin. Apple hesabı veya sertifika sırrı proje dosyalarına yazılmaz.
3. Xcode’dan eşleşmiş gerçek Apple Watch’u çalıştırma hedefi olarak seçin. Xcode saati görmüyorsa eşleşmiş iPhone’u Mac’e bağlayıp eşleşme/güven ve Developer Mode yönlendirmelerini tamamlayın.
4. Uygulama açılınca yüze dokunun ve mikrofon iznini verin.

**İlk cihaz testi:** izin; dinleme ve yaklaşık bir saniye sessizlikte oynatma; sessiz kalınca kendi kendine yanıt vermemesi; B kapanışlarının sesle eşleşmesi; hoparlör çıkışı (Bluetooth kapalıyken ayrıca deneyin); yanıt boyunca görüntüde takılma olmaması; başka uygulamaya geçince mikrofonun kapanması.

**Doğrulama kapsamı:** paket dosyaları ve zamanlamalı medya incelendi. Xcode derlemesi, imzalama, ses çıkışı ve saat üzerindeki akış bu ortamda doğrulanmadı.

## IPA ve görsel önizlemeler

- `MasalInstaller` şeması, iPhone uygulamasına Watch uygulamasını gömer. GitHub derlemesi imzasız kontrol paketi üretir; bu IPA cihaza yüklenemez. Kurulum için iki hedef de kendi geliştirici takımına ait profillerle imzalanmalı.
- `Preview/Tek_Goz_Notr.mp4`: nötr yüzle tek göz kırpma.
- `Preview/Tek_Goz_Gulumseme.mp4`: gülen yüzle tek göz kırpma.
- Bu iki önizleme proje kaynaklarında bulunur; mobil uygulama paketine otomatik eklenmez.
