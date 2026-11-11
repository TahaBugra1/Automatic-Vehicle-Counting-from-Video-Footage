# B6 başlangıç ölçümü — bekliyor (2026-11-03)

## Tanısal UA-DETRAC pilotu (2026-11-04)

`MVI_20011` train sekansı, model çıktısı görülmeden dondurulan `[0.45, 0.60, 0.98, 0.60]` çizgisi, `yolo11n.pt`, güven `0.25`, `imgsz=640` ve ByteTrack ile üç kez çalıştırıldı. Kaynak görüntüler ve XML'ler değiştirilmedi.

| Ölçü | Gözlenen değer |
|---|---:|
| XML'den türetilen referans geçiş | 27 |
| Sistem geçişi | 28 |
| Mutlak sayım farkı | 1 |
| Göreli sayım farkı | %3,70 |
| Olay precision | %96,43 |
| Olay recall | %100,00 |
| Olay F1 | %98,18 |
| Medyan işlem hızı | 16,41 kare/sn |
| Çok fazla sayım için işaret | 1 (eşleşmiş olay üzerinde) |
| Olası kaçırılan işareti | 14; referansla eşleşen hit 0 |

Ham rapor: `output/ua-detrac-pilot-mvi20011-r3.csv`. Önceki tek tekrar raporu: `output/ua-detrac-pilot-mvi20011.csv`.

Bu koşu **yalnızca UA-DETRAC tanısal sayım pilotudur**. XML'deki `car/bus/van/others` verileri `car/bus/truck/motorcycle` sınıflarına dönüştürülmedi. Bu nedenle sınıf F1, motosiklet başarısı, şüphe bayrağı kalibrasyonu, ürün kabulü veya fine-tuning ihtiyacı hakkında karar vermez. Aynı sekans train olduğundan bağımsız test sonucu da değildir.

`baseline.json` ve `error-analysis.json` henüz üretilmedi; sayısal değerler tahmin edilmedi. Yerel UA-DETRAC kaynak yapısı 2026-11-04 tarihinde kabul edildi.

Başlangıç koşusu için B6 veri pilotu kabulü, dondurulmuş protokol, dört sınıflı insan referansı ve yerel ağırlıklar gerekir. İlk adaylar mevcut ağırlıklara göre `yolo11n.pt`/`yolo11s.pt`, `imgsz` 640/960 ve güven 0,25; her aday için aynı ayarlarda üç ayrı süreç tekrarıdır. Mevcut makinede yalnızca depodaki `yolo11n.pt` görüldü. Kayıtlı özel model veya diğer hazır ağırlıklar ayrıca hazırlanmalıdır.

Rapor üretildiğinde her aday için manifest/protokol/model/video/etiket karmaları, `metadata.json` ve olay/iz kanıtı yolları, sınıf başına P/R/F1, birleşik sayım hatası, başarısız sekanslar, medyan süre ve tepe RAM/VRAM buraya bağlanacak. Hata analizi algılama/sınıflandırma/takip/sayım ayrımını olay kimlikleri ve görüntü kanıtıyla yapacak. Şüphe bayraklarının kalibrasyonu ve uzun video sınırı ayrı ölçülecek. Test split, val seçimi tamamlanmadan açılmayacak.

Sonraki C karar kapısı ancak bu iki gerçek rapor ve test destek koşulları hazır olunca uygulanabilir. Veri yetersizliği eğitim kararı sayılmaz.
