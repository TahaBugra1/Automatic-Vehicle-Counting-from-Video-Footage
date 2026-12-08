# Teslim öncesi ilk model karşılaştırması — 8 Aralık 2026

Sekiz geliştirme klibinde yerel YOLO11n ve YOLO11s gerçekten çalıştırıldı. 16 koşunun tamamında beklenen bütün ardışık kareler kaydedildi. Bu rapor beş sınıflı bağımsız kabul raporu değildir.

## Koşullar ve kanıt

- Mevcut uygulamanın YOLO + ByteTrack + çizgi sayımı ve sınıf oylaması yeniden kullanıldı. Ürün davranışı/model ağırlığı değiştirilmedi; eğitim yapılmadı.
- 640 çözünürlük, iz başlatma/yüksek eşik 0,25; ByteTrack ikinci aşaması için dedektör alt eşiği 0,10; sınıftan bağımsız NMS. Kaynak 960×540, 25 kare/sn. Çizgi normalize [0.05,0.65,0.95,0.65].
- Resmî train kaynaklarından 8 klip, 5 mevcut sahne grubu; toplam 234,32 saniye / 5.858 farklı kaynak kare. İki modelle 11.716 ardışık kare işlendi. Aynı kameranın klipleri bağımsız kamera kabul edilmez.
- Önceden görülen MVI_20011/MVI_39931/MVI_40243 geliştirme/regresyon örnekleridir. Diğer klipler de bu çalışma sonrası model seçimi için geliştirme verisidir. İki ayrı sahneden nihai kontrol klipleri henüz ayrılmadı.
- FFV1 kayıpsız klipler oluşturuldu. Her ham JPEG'in SHA256/kare indeksi, kaynak XML ve model hash'leri kaydedildi. 8 klibin başlangıç/orta/son 24 karesinde kaynak görüntüyle piksel eşitliği ve ofset doğrulandı.
- Kullanıcının ilettiği pilot JSON yedeği kopyalandı; tarayıcıdaki daha yeni ilerleme okunmadı veya değiştirilmedi.

## Sonuçlar

**Sayılar model tahminleridir.** XML referansı car/bus/van/others içerir; motosiklet/bisiklet etiketleri ve beş sınıflı tam insan referansı yoktur. XML'de eşleşmeyen tahmin yanlış pozitif, eşleşmeyen referans kesin kaçırma değildir. Uzamsal eşleşme geliştirme amaçlı 0,6 sn ve ortalama IoU 0,5 ile yapıldı; protokol dondurulmuş kabul testi değildir.

| Klip (kaynak kare aralığı, son hariç) | Nano sayım | Small sayım | Ham XML | Nano/Small XML eşleşmesi | Nano/Small pipeline sn |
|---|---:|---:|---:|---:|---:|
| MVI_20011 [0,664) | 25 | 29 | 26 | 24/26 | 38.64/59.96 |
| MVI_39931 [500,1250) | 11 | 10 | 5 | 5/5 | 35.56/63.64 |
| MVI_20052 [0,694) | 27 | 27 | 27 | 27/27 | 35.88/61.14 |
| MVI_40243 [400,1150) | 76 | 77 | 76 | 59/57 | 38.88/66.24 |
| MVI_39781 [1100,1850) | 13 | 13 | 11 | 7/9 | 38.24/64.52 |
| MVI_40732 [500,1250) | 7 | 7 | 6 | 6/6 | 37.18/64.94 |
| MVI_40752 [500,1250) | 33 | 36 | 38 | 27/32 | 37.65/65.46 |
| MVI_40962 [500,1250) | 28 | 28 | 28 | 28/28 | 36.03/63.75 |

## Somut bulgular ve karar

1. **Otobüsün son oylamada otomobile dönüşmesi:** MVI_40962 klip karesi 99 / kaynak 599 / klip 3,96 sn. Nano track13 çizgi anında bus, sonuçta car. Aynı izde 50 car, 22 bus, 1 truck gözlemi var; çoğunluk yanlış sınıfı seçiyor. Kaynak XML bus ve görsel incelemede otobüs açıkça görülüyor. Small track7 aynı geçişi bus tutuyor (30 car / 53 bus / 25 truck). Bu, her sınıflandırma hatasının yalnız tek karedeki model tahmini olmadığını gösteriyor. Henüz oylama düzeltmesi uygulanmadı.
2. **Aynı fiziksel bölge için iki kimlik / çift sayım şüphesi:** MVI_20011 small, track28 kare45 ve track64 kare48; yalnız 0,12 sn aralık. Kare45'te iki iz aynı araç bölgesinde eşzamanlı mevcut. Takipsiz predict, aynı kare ve dedektör eşiği 0,10 ile bu bölgede 0,367 ve 0,155 güvenli iki motosiklet kutusu ve daha düşük güvenli ek kutular üretti. Sorun yalnız sayacın tek kimliği iki kez sayması biçiminde değil; çoklu tespit ve takip ilişkisinin incelenmesi gerekiyor. Tek tek NMS/iz ilişkilendirme veya sayım filtresi çözümünün etkisi henüz denenmedi; aracın alt türü de bağımsız insan referansı değildir.
3. **Toplam eşitliği yeterli değil:** MVI_40243 nano 76 ve XML 76 olmasına rağmen yalnız59 uzamsal eşleşme var. Small77/XML76 ve57 eşleşme. Bunları doğruluk yüzdesi veya kesin hata sayısına çevirmiyoruz; olay düzeyinde inceleme gerektiriyor.
4. **Bisiklet/motosiklet XML boşluğu:** MVI_39931 iki model de5 XML geçişiyle eşleşti; ek iki tekerli önerileri var. Bu önerilerin varlığı otomatik olarak fazla sayım hatası değildir.
5. **Varsayılan model korunuyor.** Small bazı örneklerde daha iyi, bazı örneklerde farklı hata/risk üretiyor; toplam sayısı yüksek diye otomatik seçilmedi. Fine-tuning/GPU kurulumu başlatılmadı.

## Süreyi nasıl okumalı?

Pipeline süresi model yükleme/işlem akışının mevcut worker ölçümüdür; tüm hazırlık ve süreç başlangıcı maliyetini kapsamaz. `worker_wall_s` alt süreç başlangıcı, çalışma ve dosya yazımını kapsar. `prepare_elapsed_s` klip hazırlığıdır. Bu bileşenler ayrı saklanır; ilk hazırlık ile ilk nano koşusu çakıştığından toplama gerçek uçtan uca duvar süresi denmez. İlk iki koşu için tam kontrollü ve yalıtılmış tek başlangıç-bitiş ölçümü eksiktir. CPU hızları gözlemseldir; bu tablo kesin performans sıralaması değildir.


Sekiz klibin hazırlık toplamı: 306.769 sn. 16 worker süresi toplamı: 896.124 sn. Bunlar işlem bileşenleridir; gerçek duvar süresi olarak toplanmaz. İkinci batch duvar süresi 684.959 sn; ilk4 sonucu önbellekten kullandığından16 çıkarımın tamamının duvar süresi değildir.

## Devam ve sınırlar

- Öncelik: gece otobüsünde çoğunluk oylaması ve MVI_20011 iki kimlik örneği. Hata ayrımı tamamlanınca en küçük regresyon testi, tek etkili değişiklik ve mevcut otobüs/kamyon/iki tekerli kontrolleriyle karşılaştırma yapılacak.
- 24 aday model olayı için kısa numaralı, okunabilir görüntü ve yerel HTML hazır. Aynı fiziksel araç iki modelde bulunabilir; 24 bağımsız insan etiketi değildir. Adaylar hâlâ insan onaysızdır; görsel asistan incelemesi bağımsız referansın yerine geçmez.
- Genel beş sınıf precision/recall/AP veya kabul PASS üretilmedi. Sayım ve sınıflandırma için eksiksiz bağımsız beş sınıflı geçiş referansı, ayrılmış son kontrol ve gerçek uygulama uçtan uca teslim kontrolü bekliyor.
- İlk yardımcı kod incelemesinin dört bulgusu regresyonla düzeltildi: tek bozuk klibin tüm koşuyu durdurması, eksik kare kanıtının kabul edilmesi, seçimin rapor tarafından ezilmesi ve pipeline/duvar süresi ayrımı. Düzeltmeler sonrası ikinci bağımsız inceleme yapılmadı.
- Son tam test: 438 passed, 1 skipped, 1 deselected; 35,49 sn; src kapsamı %91,4764. Ruff ve üç JS sözdizimi kontrolü geçti.
- İlk tam test denemesinde32 başarısız test gözlendi. Kök nedenler: yeni testte UTF-8 dosyanın yerel kodlamayla okunması, eski iki test hazırlığında cv2.imwrite'ın Türkçe geçici yola dosya yazamaması. JSON okumaları açık UTF-8, hazırlık JPEG yazımları imencode + pathlib.write_bytes yapıldı. Aynı varsayılan Türkçe geçici klasörde43 hedef test ve ardından438 tam test geçti; test atlanmadı/eşik değiştirilmedi.

## Yerel kanıt dosyaları

- [Seçim ve kaynak/model hashleri](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/baseline-0f0d445e/selection-main.json)
- [16 koşuluk ayrıntılı JSON](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/baseline-0f0d445e/runs/summary.json)
- [24 kare kaynak hizalama kontrolü](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/baseline-0f0d445e/source-alignment-audit.json)
- [Hedefli inceleme sayfası](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/baseline-0f0d445e/targeted-review/index.html)
- [İnceleme adayları (insan onaysız)](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/baseline-0f0d445e/targeted-review/candidates.json)
- [Takipsiz iki kare YOLO kontrolü](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/baseline-0f0d445e/raw-predict-duplicate-check.json)
