# Aynı aracın iki kimlikle sayılması — 2026-11-07

Kullanıcının onayladığı kapsam: çift sayım hatasını önce testle üret, sonra ortak
sayacı düzelt; yakındaki ayrı araçları koru. Diğer sayım/sınıflandırma hataları açık kalır.

## Karar

YOLO/ByteTrack ayarları değişmez. NMS sıkılaştırma denemeleri gerçek SUV geçişini de
kaybettirdiğinden düzeltme `LineCounter` içinde uygulanır. Kabul edilmiş bir geçişe
ait iz ile yeni geçişin izi, ortak karelerde karşılaştırılır. İkinci geçiş ancak
zamansal, uzamsal ve hareket kanıtı birlikte yeterliyse bastırılır. İlk olay korunur;
ham model kutuları ve kimlikleri değiştirilmez. Sınıf eşitliği şart değildir.

Başlangıç eşikleri (kalibre edilmiş doğruluk garantisi değildir): geçiş aralığı en
çok 0,6 sn; geçmiş 1,2 sn ve iz başına en çok 64 tamamlanmış örnek + mevcut kare;
en az 5 ortak kare ve
0,12 sn; ortak karelerin en az %80'inde IoU >= 0,5, alt orta nokta farkları küçük
kutunun genişliğinin <= %20'si ve yüksekliğinin <= %15'i. Son ortak kare de bu
koşulları sağlamalıdır. Ortak geçmişte hareketlerin skaler çarpımı pozitif,
hareket farkı küçük kutunun en küçük boyutunun <= %25'i olmalıdır.
Karşılaştırma tamamlanmış karelerden yapılır. Son ortak kanıt en fazla 0,12 sn
eski olabilir. İki geçişin kutuları uzamsal koşulları sağlamalıdır. Korunan izin
son iki tamamlanmış gözleminden hesaplanan hızla kutusu adayın geçiş zamanına
ötelenir; bu tahminle aday kutusu da uyumlu olmalıdır. Farklı zamanlardaki kutuları
doğrudan karşılaştırmak hızlı araçları yanlışlıkla ayrı sayar. Hızlı veya kesintili izlerde
kanıt yetersiz kalabilir; bu durumda iki olay korunur.
Aynı karedeki iki geçişte tahmin karşılaştırması iki yönde de yapılır; bir izin
kutusu titreşiyorsa ilk işlenen kimliğe göre farklı bir sayım kararı verilmez.

Kanıt yetersizse iki olay korunur. Geçmiş örnekleri zaman ve sayı ile sınırlanır.
Bastırılan kimlik -> korunan kimlik eşlemesi sonuçta saklanır. Bastırılmış kopya,
eksik araç veya kendi asıl izinin kalabalık komşusu olarak yeniden işaretlenmez;
gerçek üçüncü araçlar için kalabalık işaretleri korunur. Eşikler deney kimliğine girer.

## Kabul ve sınırlar

- Çift otomobil (640, 169/171) ve çift otobüs (960, 76/391) birer kez sayılır.
- Ayrı araçlar, yalnızca anlık örtüşmeler, karşıt hareketler ve yetersiz geçmiş
  birleştirilmez; 960'taki gerçek SUV 307 korunur.
- Callback, sonuç ve CSV aynı kabul edilmiş geçiş kümesini kullanır.
- Hızlı çevrimdışı testler ve aynı yerel videonun ham izlerinin yeniden oynatımı.
- Bağımsız videolarda yanlış birleştirme oranı UNVERIFIED. Motosiklet kaçırma,
  örtülme, geç tespit, sınıf oylaması ve 640'taki 295'in referansı bu işte çözülmez.

## Gözlenen sonuç (2026-11-07)

Yerel yolo11n / güven 0,25 / varsayılan NMS ve ByteTrack ile Sysvideo'nun ham
izleri yeniden alındı. Aynı izler düzeltmeden sonra production pipeline'da oynatıldı.

| Çözünürlük | Önce | Sonra | Tek değişen olay |
|---|---:|---:|---|
| 640 | 40 | 39 | Kare 928, 171 kopyası bastırıldı; 169 korundu |
| 960 | 41 | 40 | Kare 1062, 391 kopyası bastırıldı; 76 korundu |

Başka olay eklenmedi/çıkarılmadı. 960'ta 307'nin 1118. karedeki gerçek SUV geçişi
korundu. 640'taki 295 olayı belirsiz olarak kaldı. Bu sonuç toplam gerçek araç
sayısını veya dört sınıflı doğruluğu kanıtlamaz.

Tekrarlanabilir küçük izler: `tests/fixtures/sysvideo_duplicate_tracks.json`;
video/ağırlık SHA-256, çizgi, FPS, kutular ve önceki olaylar bu dosyada bulunur.
Tam ham izler yerel `%TEMP%/visionflow-duplicate-baseline-{640,960}.json`;
son karşılaştırma `%TEMP%/visionflow-duplicate-replay-{640,960}.json` (geçici kanıt).
Yeni işler audit eşlemesini `result.json/duplicate_tracks` içinde saklar; mevcut
kaydedilmiş işler kendiliğinden yeniden hesaplanmaz. Ham takip kutuları değişmez.

## Kesintili motosiklet izi için dar istisna (2026-11-10)

MVI_39931/960'ta aynı beyaz motosikletin 623 ve 611 izleri 818 ve 821. karelerde
ayrı geçiş oluşturdu. İkinci iz, ilk geçiş sırasında görünmedi; ilk iz ise her
karede görünmeye devam etti. Eski ortak kare kanıtı 0,12 sn sınırından eski ve
farklı geçiş karelerindeki kutuların doğrudan konumu uyumsuzdu.

`overlapping_tracks_v2`, yalnız bu tür yeniden beliren izler için ek kanıt yolu
kullanır: ikinci izin son eski gözlemi ilk geçişten önce olmalı; boşluk en çok
0,6 sn olmalı; ikinci izin son eski kutusu ilk izin aynı karedeki kutusuyla
(yoksa yakın hareket tahminiyle) uyumlu olmalı; ilk iz boşluk boyunca her karede
devam etmeli ve geçişten sonra anlamlı hareket etmeli. Eski ortak karelerdeki
kutu ve hareket uyumu korunur;
devam eden izin son hareketinden ikinci geçiş karesine taşınan kutu da yeni
kutuyla uyumlu olmalıdır. Diğer durumlarda önceki konservatif karar geçerlidir.

Gerçek iz fixture'ında 623 korunur, 611 bastırılır. Yeni MVI_39931 koşusu 22→21
olay, XML ile eşleşen 17→17; MVI_40243 koşusu 147→147, eşleşen 147→147.
Bu iki koşu genel yanlış birleştirme oranını veya dört sınıflı doğruluğu kanıtlamaz.
