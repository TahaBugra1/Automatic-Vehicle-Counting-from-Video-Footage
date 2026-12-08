# VisionFlow değerlendirme protokolü

Bu protokol yalnızca bağımsız insan referansları ve dondurulmuş test çizgileriyle beş sınıflı ürün kabulü üretir. Mevcut `eval.evaluate` UA-DETRAC CLI çıktısı tanısaldır; `car/bus/van/others` sınıfları beş hedef sınıfa otomatik çevrilmez. Eski metriklerin anlamı değiştirilmez. Yeni sınıf duyarlı rapor şeması `schema_version=3` kullanır.

## Veri ve olay eşleştirme

Her video manifestte kaynak, izin, kamera grubu, split, çizgi ve dosya SHA256 ile tanımlanır. Test referansı kesintisiz klipte ikinci kişi tarafından doğrulanmış fiziksel araç, sınıf, yön ve geçiş zamanı içerir. Referanslar sistem sayacından türetilmez. Test çizgileri ve eşleştirme eşiği model çıktısı görülmeden dondurulur.

Tahmin ve referans olayları aynı yön ve en çok 0,6 saniye fark içinde adaydır. Ortak karelerdeki kutuların ortalama IoU'su pilotta seçilip dondurulan eşiğe ulaşmalıdır. Ortak kare yoksa olay çözülmemiş kalır. Çok adaylı eşleştirme insan kararı gerektirir; kararın olay, koşu, video ve etiket hash'leriyle bağlanması gerekir. Çözülmemiş olay bulunduğunda kabul `INCOMPLETE` olur.

## Metrikler

- `count_error_i = |tahmin_i - gerçek_i| / gerçek_i`; gerçek sıfırsa oran tanımsız (`null`). Birleşik sayım hatası `sum_i |tahmin_i - gerçek_i| / sum_i gerçek_i` olarak hesaplanır; iki videodaki fazla/eksik birbirini götürmez.
- Genel olay precision `TP/(TP+FP)`, recall `TP/(TP+FN)`; payda sıfırsa `null`. Eşleşmiş aracın sınıfı yanlışsa genel olay eşleşmesi korunur, yanlış tahmin sınıfına FP ve gerçek sınıfa FN yazılır.
- Her sınıf için destek gerçek olay sayısıdır. Sınıf precision, recall ve F1 ayrı hesaplanır. Destek sıfırsa recall/F1 `null`; boş sınıf başarı sayılmaz. Confusion matrix gerçek sınıf satırı, tahmin sınıfı sütunu kullanır.
- Macro-F1 beş sınıfın F1 ortalamasıdır; hiçbir sınıf atılmaz. Eksik sınıf durumunda macro-F1 `null` ve kabul `INCOMPLETE` olur.
- Şüphe bayraklarının precision ve missed-flag oranları ayrı tanısal metriklerdir; güven aralığı veya beş sınıf kabul kanıtı değildir.

## Kabul kapısı

Önce eksik/başarısız sekans, çözülmemiş eşleştirme, sınıfsız referans ve veri desteği denetlenir. Her sınıfta en az 50 gerçek test geçişi, toplam üç kamera grubu ve sınıf başına iki grup yoksa sonuç `INCOMPLETE` olur. Veri yeterliyse birleşik count error ≤0,10; genel P/R ≥0,90; her sınıfta P/R ≥0,85; macro-F1 ≥0,90 gereklidir. Altında kalan ölçüt `FAIL`, hepsi geçen `PASS` üretir. UA-DETRAC kapsamı `DIAGNOSTIC` olarak raporlanır; ürün kabulü sayılmaz.

Model seçimi ve eşik ayarı val üzerinde yapılır. Bağımsız test bir kez açılır. Test sonucu geliştirmeye yön verirse yeni son test ayrılır. Başarısız sekanslar rapordan çıkarılarak başarı iddiası kurulmaz.

## Deney komutu ve kanıt dosyaları

`python -m eval.evaluate --manifest <manifest.json> --protocol <protocol.json> --out-dir <ayrı-deney-klasörü> --models <kayıt-id> --split val --repeats 3` beş sınıflı yolu çalıştırır. Çıktı klasörü video/etiket kaynak klasörleriyle çakışamaz. Her tekrar ayrı Python sürecinde koşar; `metadata.json`, `tracks.jsonl`, `events.jsonl`, `repeat.json` ve sekans düzeyinde `metrics.json`, `summary.csv` oluşur. `manifest-report.json` başarısız sekansları da içerir. Test split için protokolün `frozen=true` olması ve manifestteki `protocol_sha256` değerinin protokol dosyası SHA-256 karmasına eşit olması gerekir.

İnsan eşleştirmesi gerektiğinde ilgili model/sekans klasörüne `adjudication.json` konur. Şema sürümü 1; `run_id`, `video_sha256`, `prediction_sha256`, `reference_sha256`, `protocol_sha256`, `pairs` ve `confirmed_unmatched` gerekir. Karmalardan biri değişirse karar kullanılamaz. `protocol_sha256` bu dosyada protokol alanlarının kanonik JSON karmasıdır. Model başarısı, gerçek veri ve ikinci kişi kontrolü olmadan ilan edilmez.

Tam etiketli ayrılmış kareler için `eval.detection.evaluate_detection`, `dataset.yaml` içindeki etiket sınıf kimliklerinin modelin gerçek sınıf kimlikleri ve adlarıyla **çıkarımdan önce** aynı olmasını zorunlu kılar. Örneğin beş sınıfı 0/1/2/3/4 olarak etiketlenmiş veri, COCO kimlikleri 1/2/3/5/7 olan ağırlıkla doğrudan AP hesabına sokulmaz; kaynağı değiştirmeden ayrı, doğrulanmış bir etiket kopyası hazırlanmalıdır. Adaptör Ultralytics `val` sonucunu sonra hedef sınıflara çevirir; yok sınıf `null` kalır. Aynı hedef sınıfa birden fazla model kimliği eşlenmişse AP hesabı ayrı birleştirme gerektirdiği için bu adaptör isteği reddeder.

Yeni ürün kabulü scope=`five_class`, metrics schema_version=3 kullanır. Eski `four_class` manifestler okunur fakat beş sınıflı PASS üretemez. Macro-F1 beş sınıfın ortalamasıdır; bisiklet desteği eksikse INCOMPLETE. Pilot için her sınıfta train20/val10 benzersiz nesne, nihai test için en az50 geçiş gerekir.
