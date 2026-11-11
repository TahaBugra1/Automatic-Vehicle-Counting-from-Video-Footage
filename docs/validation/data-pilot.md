# B6 veri pilotu — kısmi veri kabulü (2026-11-04)

Durum: Kullanıcı tarafından sağlanan yerel UA-DETRAC kopyası okundu. Gerçek dört sınıflı ürün kabulü henüz yapılamaz: UA XML sınıfları tanısal amaçla korunacak; insan referansı, motosiklet desteği, kullanım/raporlama izni ve ikinci kişi kontrolü hâlâ yok. İnsan referansı için her sınıfta en az 50 geçiş, iki kamera grubu, bağımsız ikinci göz ve çözümsüz uyuşmazlık olmaması gerekir; aksi durumda sonuç `INCOMPLETE` kalır.

## Bulunan kaynak

- Kök: `C:\Users\tahab\OneDrive\Masaüstü\Bilgisayar Müh.Tasarım\UA-DETRAC DATASET\archive`
- Görüntüler: `DETRAC-Images\DETRAC-Images\`; 100 sekans.
- XML: `DETRAC-Train-Annotations-XML\DETRAC-Train-Annotations-XML\` altında 60, eşdeğer test kökü altında 40 XML.
- Görsel kontrol: `MVI_20011`, 960×540, 664 JPEG kare. Model çıktısı görülmeden seçilen ve dondurulan tanısal çizgi: `[0.45, 0.60, 0.98, 0.60]` (`eval/lines-pilot-mvi20011.json`). Çizgi yalnızca ana yol akışını keser; XML'deki yok sayılan bölgeler üst görüntü alanındadır ve çizgiyle kesişmez.
- XML örneği gerçek şemayı doğruladı: bir tabanlı `frame num`, piksel `left/top/width/height`, `vehicle_type` ve `ignored_region` alanları mevcut.

Bu konum OneDrive’dadır. Gerçek deney çıktıları veri kaynağından ve depodan ayrı yerel bir klasöre yazılmalı; kaynak görüntü ve XML dosyaları değiştirilmemeli.

## Başlamak için gereken ham materyal

- Erişilebilir yerel UA-DETRAC görüntü/XML klasörleri ve kullanım/raporlama izni.
- Dört sınıfı (`car`, `bus`, `truck`, `motorcycle`) bağımsız insan kararıyla içeren kesintisiz klipler; her geçişin yönü, zamanı, sınıfı ve yakın kare kutuları.
- İkinci gözden geçiren kişinin kimliği ve tüm pilotu kontrol ettiğine dair kayıt.
- Kamera grupları, kaynak kimlikleri, train/val/test ayrımı; test çizgisi ve eşleştirme eşiği sonuçlardan önce dondurulmalı.

## Pilot kontrol kaydı

| Kontrol | Durum | Kanıt |
|---|---|---|
| Kaynak/izin | Kısmi | Yerel kopya mevcut; kullanım/raporlama izni UNVERIFIED |
| UA XML gerçek şema örneği | Geçti | `MVI_39031.xml` gerçek XML yapısı okundu |
| Dört sınıf pilot etiket ve ikinci kontrol | Bekliyor | İnsan referansı yok |
| Van/pickup/minibüs kararı | Bekliyor | Pilot örnekleri yok |
| Grup sızıntısı ve 60/20/20 hedefi | Bekliyor | Manifest yok |
| Normalize çizgi/ignored bölge kontrolü | Geçti | `MVI_20011` çizgisi donduruldu; XML ignored-region kutularıyla kesişmiyor |
| Tanısal gerçek koşu | Geçti | `yolo11n`, 0,25 güven, 640 çözünürlük, üç tekrar; sonuç `baseline.md` |
| Protokol dondurma ve hash | Bekliyor | Pilot eşleştirmesi yok |

Veri geldikten sonra `docs/data-labeling.md` kararları gerçek örneklerle güncellenecek; manifest validator hatasız çalıştırılacak. Resmi UA test etiketleri yoksa ayrılmış UA train kesiti yalnızca **özel holdout** olarak adlandırılacak.
