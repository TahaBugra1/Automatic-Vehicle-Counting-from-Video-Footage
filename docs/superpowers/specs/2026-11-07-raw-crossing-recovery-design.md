# Ham kutularla geçiş kurtarma tasarımı

Tarih: 2026-11-07  
Durum: Yalnız değerlendirme aracı kapsamı 2026-11-09 tarihinde uygulandı; üretim sayacına geçiş onaylanmadı.

## Amaç

YOLO'nun gördüğü fakat ByteTrack'in çizgi yakınında kaybettiği bir aracı, çizginin ötesindeki **gözlenmiş** kutularla yeniden eşleştirmek. Sadece hareket tahminine dayanarak kesin sayıya araç eklenmez. İlk çıktı, `eval/` içinde ölçülebilen bir deneydir; mevcut web sayımı değişmez.

## Kanıt ve sınır

- MVI_40204/960: XML otomobil 145, çizgiyi kare 1123'te geçiyor. Takip 1074 kare 1122'de çizgiye 10 px kala bitiyor ve `MISSED` işareti alıyor. Ham YOLO kutuları 1123, 1125, 1126, 1127'de XML kutusuyla sırasıyla 0,924/0,889/0,940/0,920 IoU gösterdi; 1124'te kutu yok. 1125'teki başka bir kısmi kutu hareket kapısından geçmedi.
- Geliştirme kayıtları MVI_39761 ve MVI_40204, 640/960: aday seçimi yalnız bu izi buldu. MVI_20011/960 ve model sonucundan önce sabit çizgisi seçilen MVI_20032, MVI_39771, MVI_40201/960: kurtarma adayı yok. Son üç videoda toplamlar sırasıyla 5/5, 18/18, 61/61 (sistem/XML); bunlar olay bazlı doğruluk kanıtı değildir.
- UA-DETRAC tanısal verisi bağımsız dört sınıflı kabul verisi değildir. Kural şu an yalnız otomobil için sınandı; otobüs, kamyon ve motosiklete genellenmez.

## Deney sınırı

1. Değerlendirme aracı, mevcut `TrackRecorder` tarafından `MISSED` işaretlenen otomobil izlerini alır. Önceki ve son kutu arasındaki kare başına hareketten iki karelik beklenen konum hesaplanır. Son kutu çizgiye en fazla 25 px uzaktaysa ve beklenen konum öte tarafa geçiyorsa adaydır. Bu tahmin sadece ham kutu arama penceresini açar; geçiş kanıtı sayılmaz.
2. Aynı yerel model ağırlığı, `imgsz`, sınıf haritası ve `agnostic_nms` ile adaydan sonraki en fazla 8 karede `conf=0.05` ham tespit alınır. Ağ erişimi yoktur. Tespitler `TrackSource` sınırının arkasında kalır; çekirdek sayaç torch/Ultralytics import etmez.
3. Aday sınıfı otomobil olmalıdır. Ham kutunun genişlik ve yüksekliği son takip kutusunun 0,75–1,5 katı aralığında olmalıdır. Alt orta x konumu, beklenen x'ten en fazla `max(12 px, son genişliğin %30'u)`; alt y konumu, beklenen y'den en fazla `max(8 px, son yüksekliğin %20'si)` sapabilir.
4. Çizginin ötesinde, 2 px ölü bölge dışında, **iki ayrı karede** uygun ham kutu bulunmalıdır. Aradaki boş karelere izin verilir. Aynı karede çoklu uygun kutu varsa veya aday başka sayılmış izle ayırt edilemiyorsa kesin kurtarma önerilmez; belirsizlik kaydı sürer.
5. Deney sonucu aday izi, seçilen ham kutuları, skorları, kareleri, filtre ret nedenlerini ve önerilen geçiş yönünü kayıt eder. Bu aşamada `LineCounter`, kesin toplam, CSV ve web sonuçları değiştirilmez.

## Üretime geçiş koşulu

- Dondurulmuş çizgili, eşik ayarında kullanılmamış videolarda olay bazlı eşleşme ile gerçek ek geçişler ve yanlış eklemeler ayrı raporlanır. En az bir bağımsız olumlu kurtarma örneği ve kalabalık/örtülme olumsuz örnekleri incelenir; yalnız toplam sayının tutması yeterli değildir.
- Ek geçişin sayılmış başka bir izle aynı araç olmadığı ayrıca kanıtlanır. Yanlış eşleşme görülürse kural daraltılır; örnek üzerinde eşik oynatılarak kabul sonucu üretilmez.
- Hız ve bellek maliyeti ölçülür. Kurtarma onaylanırsa olay açıkça “düşük güvenli kutulardan kurtarıldı” diye işaretlenir, olası fazla sayım belirsizliğine katılır; model ve eşikler deney kimliğine eklenir. Eski kaydedilmiş işler değişmez.

## Uygulama ve test planı için sınırlar

İlk uygulama yalnız `eval/` deney aracıdır; `src/`, `web/`, API ve mevcut test kaynakları değiştirilmez. Sahte tespitlerle olumlu iz, kısmi kutu, sınıf uyuşmazlığı, ölü bölge, ters yön, aynı karede çoklu kutu ve başka sayılmış izle çakışma test edilir. Gerçek model koşuları `slow` olarak ayrı tutulur; standart testler hızlı ve çevrimdışı kalır. Kullanıcı commit/push yapar.
