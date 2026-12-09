# Türkçe çevrimdışı tanıma: ölçüm ve kabul

`Backend/benchmark_turkish_stt.py` yerel model dizinleri, açık veri ve varsa izinli kısa komut WAV'larıyla çalışır. Mikrofon, telefon, GPT, Claude veya üretim servisi açmaz. Rapor, metin dökümlerini veya sesleri dışarı yollamaz ve yayımlamaz. Kararları otomatik uygulamaz.

## İki ayrı veri grubu

1. Genel okuma: [Google FLEURS](https://huggingface.co/datasets/google/fleurs), `tr_tr/test`, CC BY 4.0. Resmî `data/tr_tr/test.tsv` ve `data/tr_tr/audio/test.tar.gz` kullanılır. WAV dosya adının SHA-256 sırasından sabit örnek seçilir. Toplu kelime hatası (WER), boş yanıt, yanlış arama/onay adayı ve CPU çözme süresi ölçülür.
2. Kısa komut: Aynı karşılaştırma için izinli gerçek seslerden saat, arama, açık onay ve benzer ama geçersiz komutlar ayrı ölçülür. FLEURS bu komutların pozitif ve birbirine yakın negatif örneklerinin yerini tutmaz. Yapay sesleri bu gruba katma. Özel ses/parça veya kişisel kelime dökümü GitHub'a konmaz. İzin varsa WAV'lar yalnızca yerel klasörde saklanır. Bu klasördeki JSONL satırları `file`, `text`, `intent` (`clock`, `call`, `confirm`, `none`), `kind: human`, `source` ve `license` içerir. JSONL, örnek seçimi ve veri kaynağını belgelemek içindir; izin varmış gibi davranmaz.

## Çalıştırma

Python ortamında kurulu faster-whisper ve SciPy ile; modeller önceden indirilmiş ve `model.bin` içeren dizinler olmalı:

```sh
python Backend/benchmark_turkish_stt.py --fleurs-tsv /path/test.tsv \
  --fleurs-archive /path/test.tar.gz --count 24 \
  --model small /path/faster-whisper-small --model tiny /path/faster-whisper-tiny
```

Varsa `--commands-jsonl /path/commands.jsonl` ekle. `--nickname-ab` aynı model, ses dosyası ve VAD ayarıyla iki kol çalıştırır: `baseline` (ipucu yok) ve `nickname_prompt` (yalnız testte “Karıcım, karıcım.”). Çıktıda `intent_matrix` beklenen komut → duyulan komut sayısıdır; saat, arama isteği, arama onayı ve diğer sözler ayrı satırlardır. Yanlış arama isteği ve yanlış onay adayı ayrı sayılır. Aday sayısı gerçek arama sayısı değildir: bir onay cümlesi yalnız aynı oturumda bekleyen arama varsa işe yarar.

Metin sınıflandırması canlı sunucuyla ortaktır. Örneğin “Saat   kaç?” kabul edilir; “Evet  ara” onay sayılmaz. Yeni ölçüm, canlı tanımadaki gibi önceki metin koşullamasını faster-whisper varsayılanına bırakır; Aralık 8 tablosu önceki, koşullama kapalı ölçümdür. VAD açık kol canlı ayarla eşleşir; VAD kapalı kol sadece kıyas içindir. Süreler yükleme/ısınma ve paket taşımayı kapsamaz; sunucu ölçümü Windows cihazı gecikmesi sayılmaz.

**Önerilen arama kabul kapısı:** En az 20 geçerli kısa örnek ve 20 benzer geçersiz örnekte ayrı ölçüm al; geçerli komutta en az %90 tanıma ve yanlış arama/onay adayında sıfır hata hedefle. Bu küçük deneme gerçek kullanım garantisi değildir; kişi eşleştirmesi ve açık “Evet ara” onayı her hâlükârda kalır. Veri yoksa arama tanımasını doğrulanmış sayma ve üretim modelini yalnız genel WER ölçüsüne dayanarak değiştirme.

## İlk karşılaştırma — 8 Aralık 2026

Bulut CPU, 4 işlem iş parçacığı, int8, 24 aynı kayıt / 463 kelime. Aşağıdaki karşılaştırma Windows gecikmesi değildir:

| Model | VAD | Kelime hatası | Ortanca kayıt süresi |
|---|---|---:|---:|
| small | Açık | %14,04 (65/463) | 1,896 sn |
| small | Kapalı | %14,25 (66/463) | 2,073 sn |
| tiny | Açık | %38,01 (176/463) | 0,490 sn |
| tiny | Kapalı | %41,04 (190/463) | 0,486 sn |

Dört koşulda da bu genel konuşma kayıtlarından arama/onay adayı çıkmadı. Gerçek kısa komut örneği **0**: bu sonuç arama kabulünü karşılamaz. Small + VAD açık korunacak, tiny üretime geçirilmedi. Tekrar üretim için model revizyonları small `536b066`, tiny `d90ca5f`; kaynak TSV SHA-256 `52adb452a258976a2428da88fe7ac4d9bce27d4c10f9358ba3acf48a9b59577a`, arşiv SHA-256 `a7db7a681e4460d2922626bf2037ddc1a9146efba27d78bfc9543250eabc3a09`.

## Lakap ipucu A/B — 9 Aralık 2026

Aynı arşiv ve model revizyonuyla `--count 6 --nickname-ab` çalıştı. 6 genel FLEURS kaydı, 96 sözcük. VAD açıkken ipucusuz 13, ipucuyla 12 kelime hatası; VAD kapalıyken sırasıyla 12 ve 13. Hiçbir kolda yanlış arama ya da onay adayı çıkmadı. Bu örneklerde hedef kısa komut yok; sonuç ipucunun arama komutunu iyileştirdiğini göstermez. Canlı tanıma ayarları değişmedi.
