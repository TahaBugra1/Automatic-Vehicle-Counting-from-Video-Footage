# VisionFlow insan doğrulama arayüzü tasarımı

Tarih: 2026-11-04  
Durum: Tasarım kararları onaylandı; uygulama onayı bekleniyor

## Amaç

VisionFlow'a, sayım doğruluğunu ve `car`/`bus`/`truck`/`motorcycle` sınıflarını bağımsız insan referansıyla doğrulamak için yerel bir web arayüzü eklenir. İlk etiketleyici videoda fiziksel araç geçişlerini sınıfı ve yönüyle kaydeder. İkinci kişi aynı videoyu ilk kararları görmeden tekrar etiketler. Uyuşmazlıklar daha sonra açıkça çözülür; sonuç, mevcut `eval.events.load_reference_events` şemasının okuyabileceği referans JSON olur.

Bu, projenin kalıcı fakat normal sayım ekranından ayrı bir **Doğrulama** çalışma alanıdır. Normal akış video yükleme, çizgi çizme, sayım ve sonuç inceleme olarak kalır. Doğrulama alanı, model ve sayım başarısını ölçmek için insan referansı üretir.

Bu arayüz model çıktısını ya da modelin önerdiği olayları ilk etiketleme sırasında göstermez. Böylece modelin kendi çıktısı insan referansını yönlendirmez.

## Seçilen yaklaşım

Kullanıcı, iki taslak arasından **olay odaklı doğrulama** yaklaşımını seçti. Ana ekranda video/kare, dondurulmuş sayım çizgisi, geçiş kaydı ve olay listesi birlikte bulunur. Alttaki dar zaman çizelgesi yalnızca gezinme, kaydedilmiş olaylara atlama ve işaretsiz aralıkları bulma işini yapar.

Zaman çizelgesi odaklı yaklaşım ilk turda bütün geçişleri hızlı işaretlemeye yarar, fakat sınıf ve yön kararını olaydan kopardığı için doğru sayım hedefinde daha zayıf kalır. Harici etiketleme aracı da seçilmedi: mevcut FastAPI + düz JavaScript yerel uygulamasının içinde kalmak daha az veri dönüştürme ve daha tutarlı değerlendirme üretir.

## Kapsam

- Yerel videodan doğrulama projesi oluşturma; kaynak video yalnızca uygulama veri köküne kopyalanır.
- Video oynatma/durdurma, kare ileri-geri, zaman/kare göstergesi ve dondurulmuş normalize çizgi.
- Her fiziksel geçiş için: kare, otomatik hesaplanan zaman, sınıf, yön, isteğe bağlı takip notu, `ambiguous` veya `ignored` dışlama gerekçesi.
- Birincil etiketleyici ve ikinci gözden geçiren için ayrı, değiştirilemez taslaklar.
- İkinci kişi etiketlemesini bitirene kadar diğer kişinin olaylarını görmez.
- Uyuşmazlıkların olay bazında çözümü, çözüm notu ve çözümü yapan yerel kişi adı.
- Şemalı referans JSON dışa aktarma; birincil/inceleme/çözüm kayıtları ve SHA-256 bağlarıyla birlikte saklanır.
- Türkçe ve İngilizce arayüz; klavye ile video/kare gezintisi ve sınıf seçimi.

## Kapsam dışı

Kullanıcı hesabı, ağ üzerinden çoklu kullanıcı, model tahminiyle otomatik ön-etiketleme, kare başına tam kutu çizimi, eğitim başlatma ve UA-DETRAC XML'ini dört sınıfa otomatik dönüştürme eklenmez. Kare tespit AP'si için gerekli tüm-kutu etiketi daha sonra ayrı bir iş akışıdır.

## Akış

```mermaid
flowchart LR
  A[Video yükle] --> B[Çizgiyi çiz ve dondur]
  B --> C[Birincil kişi: olay kaydı]
  B --> D[İkinci kişi: bağımsız olay kaydı]
  C --> E{İki tur tamam mı?}
  D --> E
  E --> F[Uyuşmazlık çözümü]
  F --> G[Referans JSON ve hash]
  G --> H[Mevcut dört sınıflı değerlendirme]
```

Bir proje `draft` durumunda başlar. Çizgi ilk olay kaydından sonra değiştirilemez. Her etiketleyici kendi turunu göndermeden önce olaylarını düzenleyebilir veya silebilir; silinen olaylar zaman damgası ve önceki içeriğiyle denetim geçmişinde kalır. Her etiketleyici kendi turunu `submitted` yapınca o turun olayları salt okunur olur. İki tur tamamlanınca proje `adjudication` durumuna gelir. Çözüm bittiğinde `finalized` olur ve yalnızca indirilebilir referans sağlar. Yeni bir karar gerektiğinde eski kayıt silinmez; yeni sürüm/revision oluşturulur.

## Veri ve API

Kalıcı veri `%LOCALAPPDATA%\visionflow\validation\<32-hex-id>\` altında tutulur. `project.json` meta veri, çizgi, kaynak video SHA-256, durum ve revision içerir. Her tur `annotations/<role>.json`, çözüm `adjudication.json`, dışa aktarılmış referans `reference-events.json` olur. Dosyalar atomik yazılır; kimlikler ve yollar mevcut 32-hex/yol kapsama denetiminden geçer.

Yeni API grubu `/api/validation` olur:

- proje oluştur/listeler; kaynak video ve önizleme karesini getirir;
- çizgiyi yalnızca `draft` durumunda kaydeder;
- tur olaylarını sadece o tur sahibine yazdırır ve tur bitince dondurur;
- iki dondurulmuş turu karşılaştırma ve çözüm için getirir;
- final referans JSON'unu indirir.

Kullanıcı hesabı olmadığı için tur sahibi bir serbest metin isim yerine, projeyi başlatırken girilen yerel `annotator_id` ve `reviewer_id` takma adlarıdır. Aynı takma ad ikinci turu başlatamaz. İkinci kişi birinci tur bitmeden başlayabilir; iki tur da gönderilene kadar karşı tarafın olaylarını göremez. Bu kimlikler güvenlik kimliği değildir; bağımsızlığı ve rapor izini taşır.

## Doğruluk ve kararlar

Zaman/kare 0 tabanlı `frame / fps` ile saklanır. Yön mevcut kuralı izler: Yön 1 negatiften pozitife geçiştir. Sınıf dışındaki/kararsız araç zorla dört sınıfa atanmaz; `ambiguous` veya `ignored` olarak sayılır ve neden saklanır. Aynı turun yinelenen olayı, aynı çizgi yönünde yakın kare aralığında kullanıcıya uyarı verir; otomatik silmez. Etiketleyici geçiş karesinde araç gövdesini kapsayan tek bir piksel `xyxy` kutusu çizer; karmaşık olaylarda yakın karelere ek kutu ekleyebilir.

İki tur arasında zaman farkı en çok 0,6 saniye ve yön aynıysa aday eşleşme oluşur. Belirsiz adaylar otomatik kabul edilmez. Bir turda olup diğerinde olmayan olaylar da her zaman çözüm ekranına gider. Proje sahibi çözüm yapar; birincil kararı seçme, ikinci kararı seçme, yeni ortak olay oluşturma veya olayı dışlama seçeneklerinden birini seçer ve neden yazar. Çözüm ekranı her iki tarafın video zamanı, sınıfı, yönü ve notunu gösterir. Final JSON, mevcut `EvalEvent` referans şemasındaki `reviewer`, `reviewed_at`, olay kimliği, kare, zaman, sınıf, yön ve yakın kare kutu alanlarını üretir. Bu ilk sürümde insan kutusu yoksa olay, değerlendirmede uzamsal kanıt eksikliği olarak `INCOMPLETE` kalır; bu yüzden çözüm ekranı ilgili karelerde araç kutusunu elle kaydetmeyi zorunlu tutar.

## Arayüz

Sol: video, dondurulmuş çizgi, kare/zaman ve oynatma kontrolleri. Sağ: sınıf dörtlemesi, yön, kutu koordinatları, not ve “geçişi kaydet”. Alt: olay listesi, durum rozeti ve dar zaman çizelgesi. İnceleme turunda olay listesi boş başlar; çözüm turunda iki sütunlu karşılaştırma görünür. Sunucu verisi yalnızca `textContent` ile yazılır; mevcut TR/EN anahtar setleri eşit kalır.

## Test ve doğrulama

TDD ile proje yaşam döngüsü, çizgi dondurma, rol körlüğü, olay şeması, zaman yön eşleşmesi, 32-hex kimlik doğrulaması, atomik yazma ve referans JSON uyumluluğu test edilir. Tarayıcı akışı video yükleme → çizgi → iki bağımsız tur → uyuşmazlık çözümü → JSON indirme zincirini kapsar. Gerçek pilotta ikinci kişi bütün test geçişlerini doğrular; destek her sınıfta 50 geçiş ve iki kamera grubu seviyesine ulaşana kadar kabul sonucu `INCOMPLETE` kalır.

## Uygulayıcı kararları

Videodan kare alma için OpenCV; arayüz için yeni kütüphane eklemeden mevcut düz JavaScript; depolama için SQLite yerine atomik JSON dosyaları kullanılacak. Aynı makinede eşzamanlı iki tarayıcı sekmesi yerine tur sırası korunur. Bu, yerel tek kullanıcı mimarisine uyum için benim kararımdır.
