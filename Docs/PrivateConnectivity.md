# MASAL: özel erişim tasarımı

**Öneri:** Önce evdeki aynı ağda bir doğrulama, sonra dışarıda iPhone/Android için özel cihaz ağı. Windows servisi public internete açılmaz. Bu tasarım hiçbir ağ ayarını değiştirmedi.

| Seçenek | Windows / telefonlar | Apple Watch Series 7 GPS |
|---|---|---|
| Ev Wi-Fi + güvenilen HTTPS | Ek hesap gerektirmez. Windows uyanık, cihazlar aynı güvenilen ağda, istemci sertifika adına ve zincirine güvenmeli. Android'de yapıştırılan isteğe bağlı sertifika parmak izi varsa tam eşleşmeli. | Mevcut doğrudan HTTPS yolunu önce iPhone yakınken, sonra iPhone kapalıyken uyumlu ev Wi-Fi'sinde doğrula. Wi-Fi Arama, uygulamanın Windows'a bağlı olduğunun kanıtı değildir. |
| Windows + telefonlarda Tailscale Serve | İkinci aşama tercihi. Windows servisi localhost'ta kalır; Serve HTTPS bağlantısını yalnız özel ağa sunar. iPhone ve Android desteklenen istemciler. MASAL erişimini yalnız açıkça onaylanan cihazlara sınırla; genel Funnel, modem port yönlendirme veya çıkış düğümü kurma. | Saatte ayrı Tailscale istemcisi veya iPhone VPN'inin otomatik paylaşımı varsayılmayacak. iPhone erişilebilirken WatchConnectivity üzerinden MASAL'a özel aktarma ayrı prototip ve cihaz testi ister. Doğrudan bağlantı hâlâ ana uygulamanın tek mevcut yolu; aktarma hazır değil. |
| Dış Wi-Fi, iPhone yok | Telefonlar kendi bağlantılarıyla özel ağa girebilir. | Saat Wi-Fi'ye girebilse de özel MASAL ağına erişim doğrulanmadı. Bu kullanım ilk teslimde vaat edilmez. Hat/operatör desteği olan Wi-Fi araması ayrı bir sistem işlevi. |

## Eşleştirme ve geçiş kriterleri

1. Adres ile sunucu sertifikası aynı ada ait olmalı; sertifika doğrulamayı kapatma. Sertifika özel anahtarını ve MASAL erişim anahtarını repo, log veya APK/IPA içine koyma. Tailscale HTTPS adı, sertifika şeffaflık kayıtlarında görülebileceğinden kişisel isim kullanma. [Tailscale HTTPS belgeleri](https://tailscale.com/docs/how-to/set-up-https-certificates).
2. Evde ilk kurulumda yalnız onaylı cihazlarda HTTPS uç noktasını ve erişim anahtarını eşle. Var olan uygulama anahtarı ortak; tek cihaz bazında servis anahtarı iptali henüz yok. İlk aşamada cihazı özel ağdan çıkar ve gerekirse ortak anahtarı herkes için döndür; eski anahtarın reddedildiğini dene. iOS/Watch ve Android ayar mekanizmasını kullan; konfigürasyonu mesaj olarak herkese açık paylaşma.
3. Dış ağ provası: iPhone ve Android'i ev Wi-Fi'sinden ayır. Özel ağ yetkisi varken giriş; kaldırılınca ret; ardından tekrar yetkilendirildiğinde yeni oturum. Test sırasında dışarıdan genel IP üzerinden servis erişilememeli. Windows uykudayken yanıt beklenmez; yeniden erişimde eski ses/eylem oynatılmaz.
4. Saat matrisi: (A) iPhone yakın ve ev Wi-Fi, (B) iPhone kapalı ve uyumlu ev Wi-Fi, (C) iPhone yakın ama farklı ağda, (D) iPhone yok ve farklı ağ. Her birinde önce sadece MASAL yerel saat komutu, ayrıca sistem Telefon ekranı ve Wi-Fi Arama ayrı ölçülür. C için ulaşılabilir WatchConnectivity yolunun ses boyutu, iptal ve gecikmesi gerçek saatte doğrulanana kadar kodu açma. D şimdilik destek dışıdır.
5. Geri alma: Serve'i devre dışı bırak, cihaz erişimini kaldır ve gerekirse uygulama anahtarını döndür. Port, sertifika, VPN ve test cihazı için sahibi onaylamadan uygulanacak değişiklik yoktur.

Kaynaklar: [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve), [desteklenen cihazların kurulum listesi](https://tailscale.com/docs/install), [Apple Watch'u iPhone olmadan kullanma](https://support.apple.com/en-ae/guide/watch/apd0443fb403/26/watchos/26), [WatchConnectivity veri aktarımı](https://developer.apple.com/documentation/watchconnectivity/transferring-data-with-watch-connectivity).

## Uygulanan kurulum (MAS-013, 2026-12-11)

- Sahip onayı: yalnız Tailscale Serve; ev LAN'ı için ayrı sertifika otoritesi kurulmadı (Tailscale evde doğrudan LAN yolunu kullanıyor).
- Windows: Tailscale 1.106.4 (winget, resmî paket), makine adı `masal-host`. Tailnet adı rastgele; MagicDNS açık, HTTPS sertifikaları açık. Sertifika adı kamu kaydında görünür, kişisel ad içermez.
- Yayın: `tailscale serve --bg --https=443 http://127.0.0.1:8047` → `https://masal-host.<tailnet>.ts.net/` yalnız tailnet içinde. MASAL servisi loopback'te kalır (varsayılan port 8047, `--bind` değiştirilmez). Funnel, modem port yönlendirme, çıkış düğümü ve elle güvenlik duvarı değişikliği yok.
- Erişim denemesi: `Backend/access_probe.py` gerçek `server()` ve anahtar kontrolünü sabit yanıtla çalıştırır; anahtar her koşuda yeniden üretilir, yalnız kullanıcı dosyasına yazılır.
- Geri alma: `tailscale serve --https=443 off` (ya da `tailscale serve reset`); cihazı konsoldan kaldır; gerekirse `MASAL_DEVICE_TOKEN`'ı döndür; istenirse Tailscale'i kaldır.
