# MASAL AI

Windows’ta çalışan özel ses servisi; iPhone, Android ve Apple Watch’ta Masal’ın yüzüyle etkileşim. İlk kullanımda yalnız bağlantı ve izin ekranları; konuşma ekranında yazı yok.

## Kaynaklar

- [Windows arka ucu ve Claude API](Backend/README.md)
- [GitHub Issue → Claude Code Channels](Backend/ClaudeChannel/README.md)
- [iPhone ve Apple Watch](Shared/APPLE.md)
- [Android](Android/README.md)
- [On animasyon, V4](Assets/Animations/V4)
- [Davranış ve kabul ölçütleri](Docs/Conversation.md)

**Durum:** Kaynak kod, yerel servis testleri ve örnek ses hizalaması hazır. Windows sunucusunun canlı Claude API çağrısı, gerçek Claude oturumu, dış ağdan saat erişimi ve cihaz mikrofonu/yankı/arama akışı henüz doğrulanmadı. Takvim ve Loop bilgilerini bu sürümde okuyormuş gibi göstermeyin. Otomatik APK ve IPA derlemeleri kapalı.

## Gizlilik

Kişi numaraları yalnız cihazda tutulur. GitHub projesini ve Issue metnini MASAL işlemden önce geri okur; repo herkese açıksa ayrıca uyarır. GitHub anahtarı, Claude kanal anahtarı, cihaz bağlantı anahtarı, özel sertifika ve ChatGPT kimlik bilgisi hiçbir zaman repoya veya uygulama paketine yazılmaz. MASAL’a ait görseller ayrı kullanıma izin verilmeden yeniden dağıtılmamalıdır.
