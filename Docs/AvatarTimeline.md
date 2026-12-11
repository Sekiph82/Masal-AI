# Ortak ses ve kare zaman çizelgesi (MAS-051)

`Shared/MasalAvatarTimeline.swift` yalnızca Foundation kullanır ve iki Apple hedefine kaydedilmiştir. Henüz mevcut oynatıcıyı değiştirmez, Duix veya DH_live çekmez, görüntü üretmez ve ağa bağlanmaz. Android adaptörü ileride aynı sözleşmeye göre yazılır.

- Her konuşma mevcut MASAL yanıt neslinden artan bir kimlik alır. Tek sıralı çağrı noktası kullan. Giriş, ham signed PCM16 little-endian / 16 kHz / mono; WAV başlığı dışarıda ayrıştırılır. Bir sıra numarası ve sıfırdan başlayan 16 kHz örnek ofseti taşır. Boşluk ve tekrar kabul edilmez.
- BGRA8 kare kendi baytlarını/satır adımını ve aynı saat üzerinde sunum ofsetini taşır. SDK geçici tamponundan adaptörde kopyalanır. Duix/başka motor ikinci kez ses çalmamalı. Tek ses çıkışı, gerçekte duyulan oynatma ilerlemesini bildirir; kuyruğa çekmek ilerleme değildir.
- Geç kareler atılır, duyulan saate uygun en yeni kare seçilir. İlk sınırlar: 45 sn toplam ses, en fazla 1 sn ileri ses, 32 ses parçası, 4 kare, 250 ms ileri video ve 80 ms geç kare eşiği. Bunlar ölçülmüş cihaz gecikmesi değil. Geri basınçta PCM aynı sıra/PTS ile yeniden denenir; başı kesilip atılmaz.
- Doğal bitişte kalan ses duyulana dek kuyruk akar. Araya girince iki kuyruk temizlenir, eski nesil geri alınmaz; adaptör de OS oynatıcısını ve sahte/gerçek motoru durdurmalıdır. Tek başına bu sınıf donanım iptali yapmaz.
- Render hatasında yeni kare alınmaz; aynı yanıtın kalan sesi yeniden başlamadan devam eder. Görsel geri dönüş sahibi mevcut yüz/boşta oynatma motorudur. Apple Türkçe/MOSS, Silero ve 10 klip değişmedi.

`bash Tools/check_avatar_timeline.sh` ile Swift 6 üzerinde altı sentetik test grubu çalışır. Gerçek iPhone, Apple Watch, kare kodlama, video aktarımı veya dudak kalitesi kanıtı değildir.
