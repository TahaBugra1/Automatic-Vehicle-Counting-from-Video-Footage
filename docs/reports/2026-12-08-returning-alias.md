# Kesintiden dönen izde çift sayım düzeltmesi — 8 Aralık 2026

## Bulgu

MVI_20011 small-model geliştirme klibinde aynı fiziksel nesne track28/kare45 ve track64/kare48 olarak iki kez sayılıyordu.28kimliği4–31 ve45–46karelerinde;64kimliği31–36,39–56karelerinde görülüyor. Ortak kareler yalnız31,45,46. Mevcut en az5ortak kare ve kısa vadeli tahmin kuralı bu kanıtı yetersiz buluyordu. Model de aynı bölgede birden fazla kutu üretiyor; bu değişiklik detektörü yeniden eğitmez veya kutuları silmez.

Altı kaynak karede yapılan asistan görsel kontrolünde tek fiziksel araç görülüyor. Aracın motosiklet/bisiklet/yük döngüsü alt türü bağımsız insan onaylı değildir. Bu örnek genel sınıflandırma doğruluğu veya eğitim etiketi olarak kullanılmadı.

## Değişiklik

crossing_identity.py içinde, önce sayılan kimliğin kesintiden dönmesine özgü ek bir kanıt yolu var. Eski5ortak kare/NMS/eşikler genel olarak gevşetilmedi. Yeni yol yalnız farklı karelerdeki aynı yönlü yakın geçişlerde:

- Devam eden kimlik, kesinti öncesi ortak konumda ilk kez ortaya çıkmış olmalı. İlk görülme bilgisi, etkin iz geçmişi budansa da korunur; iz tamamen yaşlanınca silinir.
- Kesinti süresi mevcut sınırlara uymalı; dönüş anı ilk sayımın yakınında olmalı.
- Kesintiden dönen izde gözlenen her tamamlanmış kare, diğer izde aynı karede konum olarak eşleşmeli. Son iki dönüş karesi ardışık olmalı.
- Diğer iz aradaki yolu yeterli sayıda, küçük zaman boşluklarıyla izlemeli. Son konum/tahmin ve iki izdeki net hareket uyuşmalı; mevcut asgari kanıt süresi de korunmalı.

Kanıt eksik veya çelişkiliyse olay bastırılmaz. Algoritma kaydı overlapping_tracks_v3 oldu; model ağırlığı, sınıf eşlemesi, sınıf oylaması ve eğitim değişmedi. Bu geometrik bir kimlik sezgisidir; genel yeniden tanıma veya sıfır hata garantisi değildir.

## Doğrulama

- Gerçek54gözlemlik fixture ve pozitif kontrol, eski kodda iki geçiş nedeniyle başarısız oldu. Son kodda her iki kare içi işlem sıralamasında tek geçiş28/kare45 ve duplicate_tracks={64:28}.
- Yan yana farklı araçlar, ters/ayrılan hareket, eski/eksik kanıt, kesilen ara iz, eksik dönüş, özel kanıt süresi ve önceki gerçek kimlik örnekleri test edildi.
-19kayıt karşılaştırması:8klip×2model447→446; yalnız64/kare48 kaldırıldı, yeni geçiş eklenmedi. Diğer15koşu ve korunan olayların kimliği/kare/yönü aynı.3eski videoda34+15+150=199→199.646algoritma olayı645oldu; bunlar bağımsız646fiziksel araç değildir, veri/kameralar örtüşebilir.
-16geliştirme kaydında gerçek process_video akışı da kayıttan oynatıldı; özet sayımıyla sayaç aynı, bastırılmış kimliğe kalan şüphe işareti yok. Önceki gece otobüsü oylama düzeltmesi korundu.
- Son kodla hedef klip gerçek YOLO11s ile yeniden çalıştırıldı:664kare,28geçiş,28/kare45korundu,64için ikinci geçiş yok. İlk adayla yapılan gerçek koşu ayrıca saklandı; nihai kanıt live-20011-small-final klasörüdür. Süreler genel hız kıyaslaması için kullanılmadı.
- Son tam test:474passed,1skipped,1deselected;42,77sn;kapsam%91,5147004. Ruff,3JS sözdizimi ve git diff --check temiz.23yeni test eklendi; algoritma sürümü testi güncellendi.

## Bağımsız inceleme

Tek salt-okunur incelemede2Important bulgu yeniden üretildi: ortak konumdan önce ayrı olan izlerin birleştirilmesi; ortak karelerin kesişimi alınırken eşleşmeyen bir ayrılma gözleminin atlanması. Toplam8negatif test önce başarısız, korumalar sonrası başarılı oldu; bunlar iki işlem sırası ve geçmişin budanmasını da kapsıyor. Ardından474tam test,19kayıt karşılaştırması ve gerçek YOLO nihai koşusu tamamlandı. İkinci bağımsız inceleme yapılmadı;Critical bildirilmedi.

## Kalanlar

Bu sonuç tüm çift sayımların veya beş sınıfın doğru olduğunu göstermez. Eski otobüs344/kamyon karışması, diğer sınıf hataları, bağımsız referans/son kontrol ve uygulama teslim kontrolü açık. Sunucu yeniden başlatılmadı; yeni kodla yeniden analiz gerekir. Mevcut iş/etiket dosyaları değiştirilmedi. Sonraki adım: ayrı videolardaki son kontrolü ve kalan sınıflandırma örneklerini doğrulamak.

## Yerel kanıt

- [Replay](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/duplicate-acda3db9/replay.json)
- [Final real metadata](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/duplicate-acda3db9/live-20011-small-final/metadata.json)
- [Final real crossings](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/duplicate-acda3db9/live-20011-small-final/events.jsonl)
- [Visual six-frame check](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/baseline-0f0d445e/duplicate-investigation.jpg)
