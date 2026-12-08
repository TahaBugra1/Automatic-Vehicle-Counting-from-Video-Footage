# VisionFlow veri ve etiketleme sözleşmesi

Amaç, çizgi geçişini ve otomobil/otobüs/kamyon/motosiklet/bisiklet sınıflarını bağımsız insan referansıyla ölçmektir. UA-DETRAC'ın `car`, `bus`, `van`, `others` ham sınıfları korunur; `van` ve `others` otomatik olarak beş hedef sınıfa çevrilmez. UA tanı sayımı ürün kabulü değildir.

## Kaynak ve ayrım

Her sekans için kaynak/izin, kamera grubu, kaynak video kimliği, koşul, FPS, çözünürlük, çizgi, video/etiket SHA256 ve train/val/test ayrımı manifestte tutulur. Aynı kamera, kaynak video veya aynı içerik hash'i iki ayrı split'e giremez. Hedef yaklaşık %60/%20/%20 grup ayrımıdır; grup sızıntısını önlemek oranı tutturmaktan önce gelir. Ardışık kareler rastgele kümelere dağıtılmaz. Veri ve model ağırlıkları repo dışında tutulur.

## Sınıflar ve belirsizlik

2026-12-07 kullanıcı kararıyla bisiklet dahil güncel ürün sınıfları:

- Otomobil: binek otomobil ve SUV.
- Otobüs: yolcu taşımaya yönelik minibüs ve otobüs.
- Kamyon: yük panelvanı, pickup, kamyonet, kamyon ve çekici.
- Motosiklet: motorlu iki tekerli; motorlu scooter dahil.
- Bisiklet: pedallı bisiklet; ayrı sınıf olarak tespit edilir, çizgiyi geçince toplam ve yön sayımına katılır.

Panelvan/minibüs ayrımında kullanım amacı görüntüden anlaşılmıyorsa örnek `ambiguous` kalır. Gövde tipi veya UA-DETRAC `van/others` etiketi tek başına hedef sınıfı belirlemez. Daha önce belirsiz bırakılan örnekler bu kurala göre görüntüden yeniden incelenir; topluca otomatik dönüştürülmez.

Ağır örtüşme, görüntü dışı kesilme ve yok sayılan bölgeler ayrıca işaretlenir; dışlanan örneklerin sayısı raporlanır. Eğitim karesinde belirsiz bir hedef araç varsa görüntü, tüm görünür hedefler doğru etiketlenene kadar eğitim/veri dışa aktarımına alınmaz. Belirsiz araçlar sessizce arka plan sayılmaz.

## Kutu ve geçiş referansı

Eğitim için seçilen karede tüm görünür hedef araçlar kutulanır; yalnızca hatalı örnek kutulanmaz. Kutu görünür araç gövdesini kapsar ve piksel `xyxy` biçimindedir. Kare numarası sıfır tabanlıdır; zaman `frame/fps` saniyedir. UA XML `num` alanı bir tabanlı olduğundan dönüşümde tam bir kez `num-1` uygulanır. Sayım testi kesintisiz klipte fiziksel araç kimliği, nihai sınıf, yön ve çizgi geçiş karesini içerir. Seyrek eğitim kareleri sayım referansı olarak kullanılmaz. Test çizgisi model sonuçları görülmeden seçilir ve dondurulur; yok sayılan bölgeyi kesen çizgi kabul koşusunda kullanılmaz.

Önce küçük pilot etiketlenir. İkinci kişi pilotun tamamını, devam eden eğitim etiketlerinin en az %10'unu ve testteki bütün çizgi geçişlerini bağımsız kontrol eder. Uyuşmazlıklar örnekleriyle kılavuza eklenir. Pilot bitmeden geniş ölçekli etiketlemeye geçilmez.

Bağımsız testte her sınıf için en az 50 gerçek geçiş, toplam en az üç kamera grubu ve sınıf başına en az iki kamera grubu gerekir. Eksik destek `INCOMPLETE` sonucudur; eşik düşürülmez.
