# VisionFlow veri ve etiketleme sözleşmesi

Amaç, çizgi geçişini ve otomobil/otobüs/kamyon/motosiklet sınıfını bağımsız insan referansıyla ölçmektir. UA-DETRAC'ın `car`, `bus`, `van`, `others` ham sınıfları korunur; `van` ve `others` otomatik olarak dört hedef sınıfa çevrilmez. UA tanı sayımı ürün kabulü değildir.

## Kaynak ve ayrım

Her sekans için kaynak/izin, kamera grubu, kaynak video kimliği, koşul, FPS, çözünürlük, çizgi, video/etiket SHA256 ve train/val/test ayrımı manifestte tutulur. Aynı kamera, kaynak video veya aynı içerik hash'i iki ayrı split'e giremez. Hedef yaklaşık %60/%20/%20 grup ayrımıdır; grup sızıntısını önlemek oranı tutturmaktan önce gelir. Ardışık kareler rastgele kümelere dağıtılmaz. Veri ve model ağırlıkları repo dışında tutulur.

## Sınıflar ve belirsizlik

- Otomobil: binek otomobil ve SUV.
- Otobüs: yolcu taşımaya yönelik otobüs.
- Kamyon: yük taşımaya yönelik kamyon ve çekici.
- Motosiklet: motorlu iki tekerli; scooter dahil.

Minibüs, van, pickup ve görüş nedeniyle anlaşılamayan tipler pilot örnekleriyle karara bağlanana kadar `ambiguous` olur; zorla dört sınıfa atanmaz. Ağır örtüşme, görüntü dışı kesilme ve yok sayılan bölgeler ayrı işaretlenir; dışlanan örneklerin sayısı raporlanır.

## Kutu ve geçiş referansı

Eğitim için seçilen karede tüm görünür hedef araçlar kutulanır; yalnızca hatalı örnek kutulanmaz. Kutu görünür araç gövdesini kapsar ve piksel `xyxy` biçimindedir. Kare numarası sıfır tabanlıdır; zaman `frame/fps` saniyedir. UA XML `num` alanı bir tabanlı olduğundan dönüşümde tam bir kez `num-1` uygulanır. Sayım testi kesintisiz klipte fiziksel araç kimliği, nihai sınıf, yön ve çizgi geçiş karesini içerir. Seyrek eğitim kareleri sayım referansı olarak kullanılmaz. Test çizgisi model sonuçları görülmeden seçilir ve dondurulur; yok sayılan bölgeyi kesen çizgi kabul koşusunda kullanılmaz.

Önce küçük pilot etiketlenir. İkinci kişi pilotun tamamını, devam eden eğitim etiketlerinin en az %10'unu ve testteki bütün çizgi geçişlerini bağımsız kontrol eder. Uyuşmazlıklar örnekleriyle kılavuza eklenir. Pilot bitmeden geniş ölçekli etiketlemeye geçilmez.

Bağımsız testte her sınıf için en az 50 gerçek geçiş, toplam en az üç kamera grubu ve sınıf başına en az iki kamera grubu gerekir. Eksik destek `INCOMPLETE` sonucudur; eşik düşürülmez.
