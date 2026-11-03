# B6 veri pilotu — bekliyor (2026-11-03)

Durum: **Gerçek veri kabulü yapılmadı.** Depoda dört sınıflı video/etiket manifesti veya UA-DETRAC sekansı bulunmadı; varsayılan yerel veri kökünde yalnızca uygulama `uploads/` ve `outputs/` klasörleri görüldü. Depodaki `yolo11n.pt` ağırlığı tek başına doğruluk ölçümü sağlamaz. Veri, izin ve ikinci kişi kontrolü bilgisi kullanıcıdan istendi.

## Başlamak için gereken ham materyal

- Erişilebilir yerel UA-DETRAC görüntü/XML klasörleri ve kullanım/raporlama izni.
- Dört sınıfı (`car`, `bus`, `truck`, `motorcycle`) bağımsız insan kararıyla içeren kesintisiz klipler; her geçişin yönü, zamanı, sınıfı ve yakın kare kutuları.
- İkinci gözden geçiren kişinin kimliği ve tüm pilotu kontrol ettiğine dair kayıt.
- Kamera grupları, kaynak kimlikleri, train/val/test ayrımı; test çizgisi ve eşleştirme eşiği sonuçlardan önce dondurulmalı.

## Pilot kontrol kaydı

| Kontrol | Durum | Kanıt |
|---|---|---|
| Kaynak/izin | Bekliyor | Yerel veri yolu ve izin kaydı verilmedi |
| UA XML gerçek şema örneği | Bekliyor | Gerçek sekans yok |
| Dört sınıf pilot etiket ve ikinci kontrol | Bekliyor | İnsan referansı yok |
| Van/pickup/minibüs kararı | Bekliyor | Pilot örnekleri yok |
| Grup sızıntısı ve 60/20/20 hedefi | Bekliyor | Manifest yok |
| Normalize çizgi/ignored bölge kontrolü | Bekliyor | Gerçek görüntü/etiket yok |
| Protokol dondurma ve hash | Bekliyor | Pilot eşleştirmesi yok |

Veri geldikten sonra `docs/data-labeling.md` kararları gerçek örneklerle güncellenecek; manifest validator hatasız çalıştırılacak. Resmi UA test etiketleri yoksa ayrılmış UA train kesiti yalnızca **özel holdout** olarak adlandırılacak.
