# MASAL AI — sıradaki açık işi çalıştırma

`TASKS.md` tek görev kaydıdır. Milestone, sprint ve görevlerin dosyadaki sırası önceliktir. Ara güncellemeler MASAL Activity'ye yazılır; yalnız gerektiğinde kullanıcıya ayrı soru gönderilir.

1. GitHub'daki son `experiment/on-device-voice-avatar` durumunu al. Bu çalışma döngüsü `main` dalına yazmaz. `python Tools/task_queue.py check` ile biçim/bağımlılıkları doğrula. `current` açık bir çalışma döndürürse önce onu bitir veya kesin engelini kaydet. Başka çalışan sahibin görevi ise aynı işi üstlenme.
2. `python Tools/task_queue.py next` sıradaki hazır görevi gösterir. `claim` bunu `IN PROGRESS` yapar. Paralel çalışan varsa görev sahipliğini önce ayrı bir küçük commit ile GitHub'da kaydet; normal fast-forward kullan. Karşılıklı commit çakışmasında yeniden oku, force-push kullanma. Çalışmaya başlamadan sahipliği doğrula.
3. Görevin Work ve Acceptance satırlarını uygula. Sonucu `python Tools/task_queue.py finish MAS-001 DONE --note "test ve kanıt"` ile kaydet. Aynı komutta `BLOCKED` veya tırnak içinde `"OWNER APPROVAL"` de kabul edilir; engelin neyle kalkacağını veya kimin neye onay vermesi gerektiğini nota yaz. Değişiklikleri ve sonucu aynı commit'te tut. Test edilemeyen cihaz işini DONE işaretleme.
4. Sonraki hazır işi `next` ile al. BLOCKED ve OWNER APPROVAL atlanır; bunlara bağımlı OPEN işler bekler. Gerçek engel kalktıktan veya kullanıcı açık onay verdikten sonra `reopen ID --note "..."` kullan; komut tek başına onay vermez. Yeni bir işi onaysız canlı görev, ücret, arama, güvenlik yapılandırması, paket veya dağıtım için yetki sayma.
5. Hazır iş yoksa veya yalnız onay/harici engel kaldıysa işi durmuş gibi gizleme. Nedenini Activity'ye kaydet, işi otomatik olarak tekrar tekrar açma; mevcut kota/bağlantı takibini ve yeni kullanıcı yönlendirmesini kullan. Gerçek bir çalışanın işi hâlâ devam ediyorsa yeni birini başlatma.

CLI seçme ve kayıt aracıdır; tek başına kod yazmaz veya dış sistemlere işlem yaptırmaz. Aktif oturum hazır işleri ara vermeden sırayla yürütür. Saatlik Dot kontrolü yalnız bir oturum kesilirse kaldığı yerden devam etmek içindir; Claude Desktop/Channels yerine geçmez. Açık ama bağımlı işler, hazır iş sayılmaz. Saatlik döngü hazır görev yokken de açık kalır. Yalnız yeni çalışılabilir iş veya değişen engel aranır; hazır görev yoksa sessizce sonraki çalışmayı bekler. Aynı engel kanıt olmadan yeniden açılmaz. Duix, kullanıcı yeniden gündeme getirene kadar beklemededir. Otomatik paketleme başlatılmaz.

## Bitiş kuralı

Sırada başlanabilir iş kalmaması bitiş değildir. `OPEN`, `IN PROGRESS`, `BLOCKED` veya `OWNER APPROVAL` varsa döngü sessizce açık kalır. Doğrulanmış `TASKS.md` içindeki bütün görevler `DONE` olduğunda tek nihai rapor (görev sayısı, başlıca sonuçlar, doğrulamalar ve son commit) gönderilir; gönderimden sonra saatlik döngü kapatılır.
