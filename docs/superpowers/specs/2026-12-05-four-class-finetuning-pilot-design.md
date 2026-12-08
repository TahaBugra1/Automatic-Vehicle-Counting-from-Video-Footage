> Tarihsel dört sınıflı tasarım. Güncel kullanıcı kararı 2026-12-07: bisiklet de sayılır. Yeni kapsam: 2026-12-07-five-class-design.md.

# Dört sınıflı fine-tuning pilotu — hazırlık tasarımı

Tarih: 2026-12-05. Durum: pilot uygulama talebi onayli; veri hazirlama uygulandi, egitim eksiksiz etiket ve CUDA bekliyor.

## Amaç ve yaklaşım

Yerel yolo11s ağırlığını temel alarak otomobil, otobüs, kamyon ve motosiklet sınıflarını koruyan küçük bir pilot hazırlanacak. Kamyon örnekleri artırılacak; eğitim yalnız otobüs/kamyondan oluşmayacak. Önceki oylama deneyleri uygulamaya alınmayacak.

İki sınıflı bir model ürünün dört sınıf hedefini karşılamaz. 68 karelik mevcut kontrol grubu ise eğitim için yeterli, eksiksiz etiketli bir veri seti değildir; gelişim/regresyon kanıtı olarak korunur.

## Doğrulanmış durum

- UA-DETRAC train: 60 dizi, 83.791 JPEG kare.
- Ham sınıflarda dizi içi nesne kimlikleri: car 5.192, van 611, bus 106, others 43. Bunlar hedef sınıf etiketi veya kameralar arası benzersiz araç sayısı değildir.
- Yerel XML'de motorcycle sınıfı yok. Görüntüdeki motosikletlerin ayrıca bulunup kutulanması gerekiyor.
- Mevcut manuel JSON'lar geçiş anlarını etiketliyor; bir eğitim karesindeki tüm hedef araçları kapsamıyor.
- RTX 4060 Laptop, 8 GB civarı bellek mevcut. PyTorch 2.15.0+cpu ve cuda=False. GPU eğitimi şu an hazır değil.
- Kamera temas sayfaları hazır. Özellikle farklı numaralı 200xx ve 402xx/635xx dizilerinde ortak sahneler var; yalnız dizi adlarına göre rastgele bölme yapılmayacak.

## Sınıf kuralı

docs/data-labeling.md dosyasındaki 2026-12-05 onaylı kural kullanılacak:
binek/SUV=otomobil; yolcu minibüsü/otobüs=otobüs; yük panelvanı/pickup/kamyonet/kamyon/çekici=kamyon; motorlu iki tekerli/scooter=motosiklet.
Kullanım amacı belirsiz araçlar zorla etiketlenmeyecek.

## Veri hazırlama

1. Görüntü benzerliği ve kaynak bilgisiyle kamera/sahne grupları doğrulanacak; belirsiz grup henüz bölünmeyecek.
2. Gruplar düzeyinde eğitim ve doğrulama ayrılacak. Aynı kamera, aynı video ve yakın/aynı kareler iki kümeye girmeyecek.
3. Başlangıç hedefi: sınıf başına eğitimde en az 20, doğrulamada en az 10 farklı nesne kaydı. En az iki eğitim kamera grubu ve ayrı bir doğrulama kamera grubu hedeflenecek. Bunlar hazır bulunduğu iddia edilen miktarlar değil, pilot veri toplama hedefleridir.
4. Aynı araçtan çok yakın karelerle miktar şişirilmeyecek; nesne başına en fazla üç örnek kare seçilecek. Seçilen görüntüdeki bütün görünür hedef araçlar etiketlenecek; yalnız kamyon kutusu bırakılmayacak.
5. UA car/bus kutuları ön etiket olabilir; van/others ve görünür motosikletler tek tek kontrol edilecek. Tamlığı ve belirsizlikleri kontrol edilmemiş kare eğitim dışı kalacak.
6. Her örneğin kaynak kimliği, kamera grubu, kare numarası, sınıf/kutu bilgisi, dışlanma nedeni ve SHA256'sı tutulacak. Test/validation kareleri artırma işlemiyle eğitim kopyasına dönüştürülmeyecek.
7. Eski 24 nesneli kontrol grubu bu pilotun eğitim verisine katılmayacak. Yalnız aynı sahneyi gören başka bir video kullanmak bağımsızlık sayılmayacak.
8. Resmi test etiketleri pilotta model seçimi için kullanılmayacak. Mevcut kabul sözleşmesindeki daha büyük bağımsız test gereksinimleri geçerlidir.

## Eğitim ve karşılaştırma

- Başlangıç ağırlığı yerel yolo11s.pt; deney çıktıları depo ve ham veri dışında tutulacak.
- Hedef sınıf kimlikleri: 0 car, 1 bus, 2 truck, 3 motorcycle. COCO başlangıç modelinin kimlikleriyle karıştırılmayacak.
- İlk deney en fazla 20 epoch, imgsz=960, seed=42, workers=0, cache=False. GPU hazırsa device=0 ve başlangıç batch=2 kullanılacak. Bunlar pilot ayarlarıdır, daha iyi sonuç iddiası değildir.
- GPU kurulumu için kullanılacak CUDA destekli PyTorch sürümü, mevcut proje bağımlılıkları ve resmi paket uyumu kontrol edilmeden ortam değiştirilmeyecek. Veri hazır değilken uzun CPU eğitimi başlatılmayacak.
- Eğitim öncesi mevcut model aynı doğrulama verisinde ölçülecek. Yeni modelle aynı çözünürlük, güven=0,25 ve IoU=0,5 eşleştirmesi kullanılacak; sınıf eşleştirme aşamasında önceden filtrelenmeyecek.
- Sınıf başına precision/recall/F1, yanlış sınıf, eşleşmeyen tespit ve nesne bazlı sonuçlar raporlanacak. Dört sınıftan birinin etiket/örnek desteği eksikse dört sınıflı başarı iddiası yapılmayacak.
- İyileşme adayı için kamyon F1 yükselmeli; diğer üç sınıfın doğru nesne sayısı düşmemeli. Ek olarak ayrılmış kesintisiz kliplerde aynı çizgiyle sayım eksiği/fazlası kontrol edilecek.
- İyileşme varsa bile model otomatik olarak uygulamanın varsayılanı olmayacak. Ağırlık kimliği, sınıf haritası ve doğrulama sonuçlarıyla ayrıca değerlendirilecek.

## Hazırlık tamamlanma koşulu

Sınıf kuralları, eksiksiz dört sınıflı etiketler, doğrulanmış kamera ayrımı, geçerli veri manifesti ve çalışan eğitim ortamı olmadan pilot READY sayılmayacak. 83.791 hazır görüntü bulunması bu koşulları tek başına sağlamaz.
