# B6 başlangıç ölçümü — bekliyor (2026-11-03)

**Doğruluk, sınıf etiketleme başarısı, uçtan uca hız veya eğitim ihtiyacı henüz ölçülmedi.** `baseline.json` ve `error-analysis.json` üretilmedi; sayısal değerler tahmin edilmedi.

Başlangıç koşusu için B6 veri pilotu kabulü, dondurulmuş protokol, dört sınıflı insan referansı ve yerel ağırlıklar gerekir. İlk adaylar mevcut ağırlıklara göre `yolo11n.pt`/`yolo11s.pt`, `imgsz` 640/960 ve güven 0,25; her aday için aynı ayarlarda üç ayrı süreç tekrarıdır. Mevcut makinede yalnızca depodaki `yolo11n.pt` görüldü. Kayıtlı özel model veya diğer hazır ağırlıklar ayrıca hazırlanmalıdır.

Rapor üretildiğinde her aday için manifest/protokol/model/video/etiket karmaları, `metadata.json` ve olay/iz kanıtı yolları, sınıf başına P/R/F1, birleşik sayım hatası, başarısız sekanslar, medyan süre ve tepe RAM/VRAM buraya bağlanacak. Hata analizi algılama/sınıflandırma/takip/sayım ayrımını olay kimlikleri ve görüntü kanıtıyla yapacak. Şüphe bayraklarının kalibrasyonu ve uzun video sınırı ayrı ölçülecek. Test split, val seçimi tamamlanmadan açılmayacak.

Sonraki C karar kapısı ancak bu iki gerçek rapor ve test destek koşulları hazır olunca uygulanabilir. Veri yetersizliği eğitim kararı sayılmaz.
