> Çift sayım düzeltmesi tamamlandı: hedef small klip29→28; diğer15koşu ve199eski geçiş korundu. [Kanıt raporu](docs/reports/2026-12-08-returning-alias.md). Bağımsız son kontrol ve kalan sınıf hataları açık.

> 8 Aralık uygulama kaydı: 8 klip × 2 model / 11.716 kare tamamlandı. Kanıt: [ilk ölçüm raporu](docs/reports/2026-12-08-deadline-baseline.md). Nihai holdout, insan onaylı hata ayrımı ve beş sınıflı kabul bekliyor. İlk hazırlık/çıkarım çakıştığı için kontrollü tek uçtan uca süre ölçümü ayrıca açık kaldı. Oylamanın ilk düzeltmesi ve regresyonu tamamlandı: [kanıt](docs/reports/2026-12-08-class-voting.md). Çift kimlik/sayım ve diğer sınıf hataları açık.

# VisionFlow — 10 Aralık 2026 Teslim Planı

> Uygulama yöntemi: `superpowers:executing-plans`; işler aşağıdaki sırayla, mevcut çalışma dizininde yürütülür. Ajan commit/branch/push yapmaz. Bu dosya yeni teslim planıdır; [eski yol haritası](docs/PLAN.md) tarihsel bağlamdır.

**Amaç:** Beş sınıflı yerel araç sayım uygulamasını 10 Aralık'a kadar çalıştırılabilir, ölçüm kanıtları ve dürüst sınırlılık raporuyla teslim etmek.
**Mimari:** Mevcut YOLO11 + ByteTrack + çizgi geçişi akışı korunur. Önce başlangıç ölçümü yapılır; tespit, sınıflandırma, takip ve sayım hataları ayrı incelenir. Yalnız ölçümle gerekçelendirilen düzeltmeler uygulanır.
**Teknolojiler:** Mevcut Python .venv, Ultralytics, OpenCV, FastAPI, JavaScript ve eval araçları. Yeni altyapı/arayüz çerçevesi eklenmez.
**Bağlayıcı kapsam:** [Beş sınıf tasarımı](docs/superpowers/specs/2026-12-07-five-class-design.md), [gereksinimler](docs/requirements.md), [ölçüm protokolü](docs/evaluation-protocol.md), [ajan kuralları](AGENTS.md).
**Kesin teslim:** 10 Aralık 2026 Perşembe, **09.15 — Türkiye saati (UTC+3)**. Kullanıcı tarafından doğrulandı.
**Plan başlangıcı:** 8 Aralık 2026, yaklaşık 19.00. **Aday model/kod dondurma:** 9 Aralık 16.00. **Teslim paketini hazır etme hedefi:** 9 Aralık 21.00. Son kontrol: 10 Aralık 08.15–09.15. Başlangıç gecikirse teslim saati değişmez; aşağıdaki kesme sırası uygulanır.

## 1. Başlangıç durumu: yapılanlar ve eksikler

| Konu | Mevcut kanıt / durum |
|---|---|
| Ürün akışı | Video yükleme, yönlü çizgi, tespit/takip/sayım, işaretli video, CSV/özet CSV ve HTML rapor mevcut. Son sürümle gerçek uçtan uca kontrol tekrar gerekli. |
| Hedef sınıflar | Otomobil, otobüs, kamyon, motosiklet, bisiklet. Hareket etmesi etiketleme şartı değil; çizgiyi geçmesi sayım şartı. |
| Yazılım testleri | Son kayıt: 429 geçti, 1 atlandı, 1 kapsam dışı; kapsam %91,48. Bu sayı gerçek model doğruluğu değildir; teslim sürümünde yeniden çalıştırılacak. |
| Model | Yerelde yolo11n.pt ve yolo11s.pt var. Henüz fine-tuning yapılmadı. |
| Ortam | Son kontrol torch 2.15.0+cpu, CUDA kapalı. RTX 4060 mevcut; çalışan GPU ortamı henüz yok. |
| UA-DETRAC | Resmî 60 eğitim / 40 test dizisi. Eğitim bölümünde 83.791 görüntü envanteri var. Hazır car/bus/van/others etiketleri beş ürün sınıfıyla aynı değil. |
| Önceki ölçümler | Dar otobüs/kamyon kontrolü ve bazı sayım denemeleri var. Genel beş sınıflı bağımsız başarı henüz doğrulanmadı. |
| İnsan etiketleri | Kullanıcının mevcut kutu/sınıf seçimleri korunacak. Tarayıcı kaydı ve iletilmiş JSON dosyaları silinmeyecek. 32 karelik geniş etiketleme bu aşamada zorunlu iş değil. |
| Kullanılabilirlik | Etiketleme ekranındaki kalabalık yazılar nesneleri kapatıyor; elle inceleme gerektiğinde küçük düzeltme gerekli. |
| Açık riskler | Kamyon sınıflandırması, motosiklet/bisiklet ayrımı, örtüşme/geç tespit, fiziksel araca birden fazla kimlik, beş sınıflı referans eksikliği. |

**Gerçekçilik:** Yaklaşık 1,5 günde hem geniş veri etiketleme, hem GPU kurma, hem fine-tuning, hem tüm veri setinde bağımsız kabul garantisi verilemez. Hedef; çalışan sürüm, temsilî ölçüm, en etkili düzeltmeler ve teslim kanıtıdır. Ölçülmeyen başarının ilan edilmesi teslim koşulu değildir.

## 2. Değişmeyecek kurallar

- Beş sınıf sayılır; bisiklet kapsamdan çıkarılmaz. Eğitim ID'leri 0 car, 1 bus, 2 truck, 3 motorcycle, 4 bicycle; COCO ID'leri sırasıyla 2/5/7/3/1.
- Ham görüntü/XML, mevcut insan etiketleri, Word raporları ve önceki deney kanıtları korunur. Yeniden etiketleme yalnız gerçekten gerekli örneklerde istenir.
- Model/çizgi/çözünürlük/güven eşiği ve veri kimlikleri kaydedilir; modeller aynı klip ve aynı ayarlarla karşılaştırılır.
- Sayım testi ardışık bütün karelerde yapılır. Seyrek seçilmiş kareler yalnız tespit/sınıf incelemesinde kullanılabilir.
- XML'de etiketsiz iki tekerli veya ignored-region içindeki bir tahmin otomatik olarak yanlış tespit sayılmaz. Böyle durumlar etiket kapsamı belirsiz olarak ayrılır.
- UA tanısal sayımı beş sınıflı ürün kabulü yerine geçmez. Eski UA karşılaştırıcısındaki zaman/yön eşleşmesi uzamsal kimlik kanıtı değildir.
- Ayar seçimi için kullanılan videolar bağımsız son test diye sunulmaz. Resmî test dizilerinde toplu ayar araması yapılmaz.
- Tam etiketlenmemiş kareyle AP/precision hesabı veya eğitim yapılmaz. Seçilmiş birkaç nesnenin kontrolü bütün görüntünün doğruluk oranı değildir.
- Test eşikleri başarısız sonuçları geçirmek için düşürülmez. Sorunlu videolar rapordan çıkarılmaz.
- Varsayılan model korunur; aday model veya takip/oylama ayarı yalnız karşılaştırma sonrası seçilir. Görülen tek otobüsü düzeltip kamyonu bozan değişiklik kabul edilmez.
- Ortam değişikliği veya model indirme bu plan dosyası hazırlanırken yapılmaz. Çalışan .venv teslim öncesinde kontrolsüz biçimde değiştirilmez.

## 3. Teslim saatine bağlı takvim

Bütün saatler Türkiye saatidir. Kullanıcının yaklaşık 1,5 günlük bütçesi esas alınır. Yaklaşık 18 saat etkin çalışma hedeflenir; gece boyunca kesintisiz insan çalışması varsayılmaz. Başlangıç gecikirse ek denemeler azaltılır, teslim tamponu korunur.

| Tarih / saat | İş | Çıkış / durdurma kuralı |
|---|---|---|
| 8 Aralık 19.00–20.30 | Ortam, veri, çizgiler, sürüm ve yedek envanteri | İlk iki klip, yerel ağırlık eşlemeleri ve deney dosyası hazır |
| 8 Aralık 20.30–23.30 | Küçük hız ölçümü; ardından 8 geliştirme klibinde iki model | İlk karşılaştırma ve yeniden kullanılabilir iz/geçiş kayıtları |
| 8 Aralık 23.30–9 Aralık 08.00 | Dinlenme; başlatılmış otomatik koşuların tamamlanması | Yeni geliştirme yok; gerekiyorsa koşu kaldığı yerden sürdürülür |
| 9 Aralık 08.00–12.00 | Hata ayrıştırma ve sınırlı insan kontrolü | Hata listesi; gereken düzeltme belli |
| 9 Aralık 12.00–16.00 | En çok 1–2 etkili düzeltme ve regresyonlar | 16.00'da aday model/ayar/kod dondurulur |
| 9 Aralık 16.00–18.00 | Ayrı son kontrol ve gerçek uçtan uca kullanım | Sonuçlar, hatalar ve sınırlar kaydedilir |
| 9 Aralık 18.00–21.00 | Son testler, README/rapor ve teslim paketi | 21.00'de paket ve demo hazır |
| 9 Aralık 21.00–10 Aralık 08.15 | Dinlenme ve teslim tamponu | Yalnız teslimi engelleyen kritik hata; yeni özellik/eğitim yok |
| 10 Aralık 08.15–09.15 | Son açılış, dosya/link kontrolü ve teslim | **09.15 kesin son saat**; yükleme varsa son dakikaya bırakılmaz |

## 4. Görev 1 — Ölçülebilir başlangıç ve veri seçimi (P0)

**Sorumlu:** Uygulayıcı; Taha yalnız veri/çizgi anlamı için gerektiğinde kontrol eder.
**Dosyalar:** Mevcut eval/dataset.py, eval/experiments.py, eval/evaluate.py, eval/pilot_camera_groups.json ve model_registry.py okunur. Deney dosyaları repo dışında oluşturulur.
**Üretilen sözleşme:** `selection.json`: klip ID, kaynak dizi, frame_start/frame_end, kaynak FPS, kamera grubu, dev/holdout rolü, raw kaynak SHA256, çıktı klip SHA256, model SHA256, çizgi ve seçim gerekçesi.

- [x] Mevcut kullanıcı JSON'larını değiştirmeden deney klasörüne kopyala; tarayıcıdaki ilerlemeyi kayıp/bitmiş varsayma. Eski JSON yedeği yoksa kullanıcıdan yalnız o yedeği iste.
- [x] Yerel yolo11n/yolo11s ağırlıklarını SHA256 ile doğrula. Küçük ağırlığın sadece repo kökünde bulunması nedeniyle otomatik kayıt yolu eksikse yerel deney kayıt dosyasına açık eşleme yap; indirme tetikleme.
- [x] Başlangıç ayarlarını dondur: imgsz=640, confidence=0.25, aynı ByteTrack/sayım mantığı; ilk taramada her kombinasyon bir kez.
- [x] Kaynak görüntüden, model sonucu görülmeden 8 geliştirme klibi seç: her biri 20–40 saniye, en az 3 sahne grubu; yoğun/seyrek trafik, örtüşme, uzak nesneler, kamyon/otobüs ve iki tekerli örnekleri kapsasın. Aynı kameranın klipleri bağımsız örnek gibi sayılmasın.
- [ ] Önceki sorunlu MVI_39931/MVI_40243 ve otobüs/kamyon kontrolünü ayrıca regresyon grubu olarak işaretle; yeni kabul kanıtı diye sunma.
- [ ] Model seçimine sokulmayacak en az 2 ayrı sahneden kısa son kontrol klibi ayır. Grup bağımsızlığı doğrulanamıyorsa bunu yaz; iki klip tek başına resmî üç kamera kabul koşulunu karşılamaz.
- [x] Klip başlangıç/kaynak kare dönüşümünü açık tut: source_frame = frame_start + clip_frame. JSON zamanları clip_frame/FPS; karışık başlangıç ofsetleri kabul edilmez.
- [ ] Çizgileri temiz görüntüde seç; mümkünse XML ignored-region'larını kesmesin. Kesiyorsa beş sınıflı sayısal doğruluk iddiası kurmadan bu alanı elle doğrula.
- [x] Çıktılar için `%LOCALAPPDATA%/visionflow/experiments/deadline-20261208/` kullan. Kaynak ve deney klasörleri çakışmasın.

**Bitti sayılması:** Seçim tablosu, ayrılmış roller, geçerli kaynaklar ve iki gerçek modelin yerel yükleme kontrolü var.

## 5. Görev 2 — İlk gerçek model karşılaştırması (P0)

**Dosyalar:** Önce mevcut `process_video(..., on_frame=...)`, `UltralyticsTrackSource.frames(...)` ve eval/experiments.py kanıt kaydı yeniden kullanılır. Mevcut komutlar yetersizse yalnız `eval/deadline_baseline.py` ve `tests/test_deadline_baseline.py` eklenir; yeni uygulama mimarisi kurulmaz.
**Gerekirse yardımcı arayüzü:** `run_baseline(selection_path: Path, output_root: Path) -> Path`; selection.json tüketir ve summary.json yolu döndürür. Başarısız klipler sonuçta ayrı error satırı olarak kalır.
**Kanıt:** Her model/klip için metadata.json, tracks.jsonl, events.jsonl, raw inceleme kareleri, elapsed_s ve summary.json.

- [ ] Önce iki klipte yükleme + video hazırlama + çıkarım + çıktı dahil toplam süreyi ölç.
- [x] Bu ölçümden toplam çalışma süresini tahmin et. İşlem FPS'i ile kaynak videonun FPS'ini ayrı yaz.
- [x] CPU bütçesi uygunsa 8 klip × 2 model koşusunu tamamla. Değilse önce 6 klip × 2 model, sonra bilgi kazandıran 2 klip; eksik koşular raporda görünür.
- [ ] GPU denemesi ancak ayrı ortamda, mevcut .venv'yi bozmadan ve en fazla 45–60 dakikalık bütçeyle düşünülebilir. Uyumluluk resmî paket kaynaklarından doğrulanır; süre aşılırsa CPU planıyla devam edilir. GPU teslim önkoşulu değildir.
- [x] Büyük model/1280 çözünürlük/tam 60 dizi taramasını ilk koşuya ekleme. İki aday çok yakınsa yalnız zor örneklerde 960 çözünürlük dene.
- [x] Aynı iz/geçiş dosyalarından inceleme çıktıları üret; sadece grafik değişti diye modeli tekrar çalıştırma.
- [x] Ham YOLO predict kutuları ile takipli kutuları ayır: TrackSource kimliksiz kutuları filtreler. Takip çıktısındaki eksiklik tek başına dedektör hatası sayılamaz; şüpheli anlarda temiz karede predict kontrolü yap.
- [x] Otomatik raporda insan referansı olmayan sınıfa doğruluk yüzdesi yazma. İki tekerliler için aday sayısı, kararsızlık ve inceleme ihtiyacı raporlanabilir.

**Yardımcı kod yazılırsa RED→GREEN testleri:** Kaynak ofseti 100 olan klibin 10. karesi source_frame110 olmalı; iki model aynı seçim/çizgiyi tüketmeli; bozuk ikinci klip hata satırı üretirken birinci kaybolmamalı; aynı kaynak/model/ayar karmasıyla inceleme tekrarında çıkarım tekrarlanmamalı.

**Bitti sayılması:** Gerçek sayılarla model karşılaştırması, süre ölçümü ve incelenebilir hata adayları var. Henüz bu sonuçlar beş sınıflı kabul değildir.

## 6. Görev 3 — Hata ayrıştırma ve dar insan kontrolü (P0)

**Dosyalar:** eval/events.py, eval/matching.py, eval/metrics.py; gerekiyorsa anotasyon aracının küçük okunabilirlik düzeltmesi.
**Kanıt:** `error-review.json`: model/klip/kare/kimlik, insan referansı, hata türü, karar gerekçesi ve kanıt dosyası.

| Hata türü | Ayırma kuralı | Çözüm yönü |
|---|---|---|
| Tespit | Görünür hedef ham predict çıktısında yok | Eşik/çözünürlük, gerekirse ileride veri |
| Sınıflandırma | Doğru fiziksel nesneyle eşleşen kutunun sınıfı yanlış | Sınıf eşlemesi/oylama analizi; kalıcıysa hedefli eğitim |
| Takip | Ham kutu var; kimlik kayboluyor/değişiyor/birleşiyor | Takip ayarları/kimlik devamlılığı |
| Sayım | İz mevcut; gerçek geçiş atlanıyor/fazla olay üretiliyor | Çizgi geometrisi, geçiş ve çift sayım mantığı |
| Etiket kapsamı | XML'de karşılığı yok veya sınıf belirsiz | İnsan kontrolü; otomatik FP/başarı hükmü yok |

- [ ] En fazla 20–30 öncelikli fiziksel araç/olayı incele; bütün videodaki otomobilleri baştan elle çizdirme.
- [ ] Önce kamyon/otobüs, motosiklet/bisiklet, çift sayım ve geç tespit adaylarına bak; kolay otomobilleri küçük bir kontrol örneği olarak tut.
- [ ] Kullanıcıya tek seferde tek açık görev ver: belirli klip/araç için sınıf veya gerçek geçişi doğrulama. Görevi Taha'ya yönelt; Hasan'ın yardımı bağımsız denetim sayılmaz.
- [ ] Sınıfından emin olunmayan hedefi tahmin ederek doldurma. Yakın kaynak kareyi kontrol et; çözülemezse belirsiz olarak kaydet.
- [ ] Olay precision/recall hesaplanacak klipte bütün hedef çizgi geçişlerini referansa al; yalnız modelin bulduklarını doğrulamak yeterli değildir.
- [ ] Kare bazlı AP için tam etiketli bir alt küme yoksa AP hesaplama. Mevcut etiketli kareler kaybolmadan sonraki eğitime saklanır.
- [ ] Elle çalışma devam edecekse yazı karışıklığını küçük değişiklikle çöz: normalde yalnız numara, seçili kutuda sınıf; kutu/yazı görünürlüğü aç/kapat. Canvas çizimini değiştirmek etiket JSON'unu veya tamamlanma durumunu değiştirmesin. tests/test_pilot_annotation.py ile doğrula.

**Bitti sayılması:** Hangi sorunların modelden, takipten, sayaçtan ve referans eksikliğinden kaynaklandığı kanıtlarıyla ayrılmıştır.

## 7. Görev 4 — Yalnız etkili düzeltme ve karar kapısı (P0/P1)

**Dosyalar:** Hata kanıtına göre yalnız ilgili modül: tracking.py, counter.py/geometry.py, crossing_identity.py veya suspicion.py/pipeline.py. Etiketlenmeyen eğitim verisiyle müdahale yok.

- [x] Hata listesinde en etkili 1–2 sorunu seç. Önce hatayı tekrar eden regresyon testi, sonra en küçük düzeltme, ardından hedef test.
- [x] Model ağırlığını değiştirmeden çözülebilen eşik/çözünürlük/takip sorunlarını önce dene; aynı anda birden fazla etkiyi değiştirme.
- [x] Mevcut otobüs/kamyon ve motosiklet çift sayım örneklerini yeniden karşılaştır; birini düzeltip diğerini bozan değişikliği teslim adayına alma.
- [ ] Yeni aday için aynı geliştirme kliplerinde kaçırma/fazla sayım/sınıf hatası ve süreyi karşılaştır; genel toplamın eşit olmasını yeterli görme.
- [ ] 9 Aralık 16.00'da aday model/ayar kararı ver. Sonrasında yeni büyük özellik ve veri toplama başlatma.
- [ ] Fine-tuning yalnız beş sınıfın eksiksiz tam-kare etiketleri, train20/val10 benzersiz destek, sahne ayrımı, çalışan ortam ve son doğrulamayı yapacak zaman birlikte mevcutsa gündeme gelir. Bugünkü bilinen durumda bu şartlar sağlanmış değil; teslim için varsayılan yol **fine-tuning yapmadan mevcut modeli doğrulamaktır**.
- [ ] Eğitim şartları oluşursa bile kaynak ağırlığı koru; eğitim süresi kadar değerlendirme/geri dönüş zamanı ayır. Eğitimi başlatmış olmak teslim başarısı değildir.
- [ ] Koşullar oluşmazsa kamyon/iki-tekerli sınıflandırma sınırlarını sonuçlarıyla raporla; başarılıymış gibi etiket oylaması veya elle sonuç değiştirme yapma.

**Bitti sayılması:** Dondurulmuş aday, karşılaştırma tablosu ve geri dönüş seçeneği var.

## 8. Görev 5 — Ayrı son kontrol ve teslim kabulü (P0)

- [ ] Son kontrol referanslarını model çıktısını görmeden hazırla; kaynak ve referans karmalarını dondur.
- [ ] Dondurulmuş adayla ayrılan klipleri bir kez çalıştır. Sonuç geliştirme için kullanılırsa bunlara artık bağımsız son test deme.
- [ ] Kayıtlı ürün hedeflerini koru: birleşik sayım hatası ≤%10; genel precision/recall ≥%90; her sınıfta precision/recall ≥%85; beş sınıflı macro-F1 ≥%90.
- [ ] Kabul desteği her sınıfta en az50 gerçek geçiş, toplam3 kamera grubu ve sınıf başına2 gruptur. Eksikse sonuç INCOMPLETE; veri yeterli ama eşik başarısızsa FAIL. Başarılı demo bu koşulların yerine geçmez.
- [ ] Genel beş sınıflı kabul sağlanamazsa teslim durumunu açık yaz: **çalışan uygulama + sınırlı veri üzerinde ölçüm; genel beş sınıflı doğruluk henüz doğrulanmadı**. Eşiği değiştirmek gerekirse ayrı kullanıcı kararı gerekir.
- [ ] Şüphe rozeti kalibrasyonu yapılmadıysa deneysel ifadesini koru; kesin hata aralığı gibi sunma.
- [ ] Hız için aynı cihazda örnek süre/FPS raporla. Mevcut 30GPU/5CPU taslak hedefleri doğrulanmış sonuç diye kullanma; hedef değişikliği gerekiyorsa kullanıcıya açıkça bildir.

## 9. Görev 6 — Yazılımı dondurma ve teslim paketi (P0)

**Dosyalar:** README.md, docs/STATUS.md, docs/reports/LATEST.md; yalnız tekrarlanan kurulum hatası çıkarsa start.ps1/pyproject.toml.

- [ ] Gerçek uygulamada yükle → çizgi seç → işle → video oynat → CSV/özet CSV/HTML indir akışını dene.
- [ ] Beş sınıf adlarını TR/EN kontrol et; bisikletin toplam/yön/rapora ulaştığını doğrula. Eski sonuçlarda bilinmeyen bisiklet sayısını sıfır diye sunma.
- [ ] Sayfa yenileme, önceki sonuçları açma, bozuk video, sıradaki videoya devam ve silme akışlarını kontrol et.
- [ ] Aşağıdaki son kontrolleri tamamla; sonuçları gerçek çıktıdan kaydet:

```powershell
$testRun = Join-Path $env:TEMP ("visionflow-release-" + [guid]::NewGuid().ToString("N"))
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp $testRun --cov=visionflow --cov-report=term-missing:skip-covered --cov-fail-under=90 --tb=short
.\.venv\Scripts\python.exe -m ruff check --no-cache src tests eval
node --check web/app.js
node --check web/i18n.js
node --check eval/pilot_annotation.js
git diff --check
```

- [ ] Her komutun çıkış kodunu ayrı kontrol et; sonraki komutun başarısı önceki hatayı örtmesin.
- [ ] Projeyi yeni bir süreçte yeniden başlatıp yerel ağırlıklarla çalıştır. Temiz makine kurulumu denenmediyse bunu doğrulanmış yazma.
- [ ] Teslim README'sinde kurulum, başlatma, beş sınıf kuralı, model/ayarlar, ölçülen cihaz/süreler ve bilinen sınırlamalar yer alsın.
- [ ] 1–2 kısa demo video, örnek CSV/HTML rapor, model/ayar manifesti, karşılaştırma tablosu ve hata örnekleri hazır olsun. Büyük ham veri/.venv/cache git teslimine eklenmesin.
- [ ] Kullanıcı son değişiklikleri gözden geçirip manuel commit ve gerekiyorsa push yapar. Ajan yalnız commit mesajı önerir.
- [ ] 9 Aralık 21.00'de teslim adayını dondur; kalan sürede yalnız açılmama, veri kaybı veya çıktı üretmeme gibi teslimi engelleyen hatayı düzelt.

## 10. Bu teslimde yapılmayacaklar

- Bütün 83.791 kareyi elle etiketleme veya her kareyi insan gözüyle tek tek inceleme.
- İlk ölçüm olmadan tüm 60 dizi × çok model × çok eşik taraması.
- Hazır beş sınıflı etiketler yokken zorunlu fine-tuning veya büyük dış veri seti indirme.
- Yeni web tasarımı, canlı kamera, çoklu çizgi, kullanıcı hesabı, veritabanı ve mobil/masaüstü paketleme.
- Son test verisinde ayar arama, veri desteği eksikken kabul eşiğini düşürme.
- Yalnız geçişi etkileyen hatayı araştırmak yerine etiketleme aracını kapsamlı bir ürün hâline getirme.

## 11. Süre azalırsa uygulanacak kesme sırası

1. 12 klibe genişletmeyi kaldır; 8, zorunluysa açıkça raporlanan6 geliştirme klibiyle kal.
2. 960 çözünürlük ve ek eşik denemelerini kaldır; iki modeli aynı640 ayarında karşılaştırmayı koru.
3. GPU kurulumunu ve fine-tuning'i çıkar; çalışan CPU akışını koru.
4. Kozmetik arayüz değişikliklerini bırak; insan incelemesini engelleyen yazı sorununu yalnız gerekiyorsa küçük düzelt.
5. İkinci düzeltmeyi bırak; bir kanıtlı düzeltme veya mevcut kararlı sürümle teslim et.
6. **Asla kesilmez:** kaynak/etiket koruma, son yazılım kontrolleri, gerçek uçtan uca çıktı, ölçüm sınırlarının açık yazılması ve teslim tamponu.

## 12. Kullanıcıdan beklenen ve ilk somut adım

**Taha:** Mevcut etiketlerini koru; şimdilik yeni toplu kutu çizme. Gerekli olduğunda yalnız açıkça belirtilen kısa klipte sınıf/geçiş kontrolü yap. Kesin teslim saati 10 Aralık09.15; varsa Hasan'ın yardımıyla referans kontrolünü hızlandır, fakat yapılmamış bağımsız kontrolü yapılmış sayma.
**Uygulayıcı:** Önce Görev1'i yap, ardından iki klipte gerçek model ve süre ölçümünü çıkar. Kullanıcıya ilk rapor: **n/s farkı, baskın hata türü, toplam süre ve bir sonraki en etkili iş**.
**Teslim kararı:** İşler bu dosyada kanıtıyla işaretlenir. Plan hazırlanmış olması ölçüm veya eğitimin yapılmış olduğu anlamına gelmez.
