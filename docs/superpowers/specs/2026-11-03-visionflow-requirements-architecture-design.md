# VisionFlow gereksinimler ve mimari taslağı

Tarih: 2026-11-03  
Durum: Kullanıcı tarafından 2026-11-03 tarihinde onaylandı. Onay, gereksinim ve mimari tasarım içindir; kod uygulaması, veri indirme veya eğitim başlatma yetkisi değildir.

Onay notu: Kullanıcı belge önizlemesindeki kapsamı, başarı eşiklerini, test verisi miktarını ve gerçek zaman zorunluluğu olmamasını kabul etti. Aşağıdaki “öneri/taslak” ifadeleri kararların kaynağını korur; onaylanan tasarımın parçasıdır. Pilotla belirlenecek geometrik eşikler, donanım ölçümleri, video kaynakları ve eğitim bütçesi hâlâ ölçüm gerektirir.

## 1. Amaç ve belgenin kapsamı

VisionFlow, sabit kameralı trafik videolarındaki otomobil, otobüs, kamyon ve motosikletleri tespit edip takip ederek, kullanıcı tarafından belirlenen çizgiden geçişlerini yönlerine göre sayan yerel bir uygulamadır. Başarı, doğru sayım ve doğru sınıflandırmanın birlikte sağlanmasıyla ölçülür. İşlem süresi ve kaynak kullanımı da karşılaştırılır.

Bu belge ürün gereksinimlerini, veri ve değerlendirme yaklaşımını, mimari sorumlulukları ve kabul koşullarını bir araya getirir. Mevcut uygulamayı geliştirme temelidir; sıfırdan yeniden yazım öngörmez. Kod görevleri, kesin dosya değişiklikleri ve test adımları, bu tasarım onaylandıktan sonra ayrı uygulama planında yazılacaktır.

Önceki `docs/requirements.md`, 2026-10-28 tasarımı ve `docs/PLAN.md` bu çalışma sırasında değiştirilmemiştir. Bu taslak onaylanana kadar onların yerine geçmez. Onay sonrasında belgeler tek kapsam ve karar setine göre eşitlenmelidir.

## 2. Kararların kaynağı ve kesinliği

| Konu | Durum |
|---|---|
| Doğru sayım ve dört sınıfın doğru etiketlenmesi | Kullanıcının açık hedefi |
| Otomobil, otobüs, kamyon, motosiklet sınıflarının korunması | Kullanıcı tercihi |
| UA-DETRAC üzerinden ilerleme | Kullanıcı tercihi; sınıf uyumsuzluğu nedeniyle tek değerlendirme kaynağı olamaz |
| Ek görüntüleri gerektiğinde elle etiketleme | Kullanıcı kabul etti |
| Önce hazır modeli ölçme, yetersiz kalırsa hedefli fine-tuning | Alternatifler arasından kullanıcı kabul etti |
| Doğruluk önceliği, gerçek zaman zorunluluğu olmaması | Bu taslağın hazırlanmasında kullanılan öneri; belirli bir bekleme süresi kabul edilmiş değildir |
| Yerel web uygulaması, Python/FastAPI, YOLO11/ByteTrack, video ve CSV | Mevcut proje ve hafta 3 raporundan devralınan başlangıç mimarisi |
| Yeni sayısal eşikler, veri miktarı, etiketleme kuralları | Aşağıda açıkça belirtilen tasarım önerileri; henüz ölçülmüş başarı veya kullanıcı tarafından ayrı ayrı onaylanmış karar değildir |

Hafta 3 raporu hazır YOLO11 ve üç araç sınıfını anlatır; fine-tuning zorunluluğu belirtmez. Dört sınıflı hedef ve sınıf doğruluğunu ayrı ölçme, bu görüşmede netleşen genişlemedir. Hazır COCO modelinde motosiklet sınıfı zaten vardır; fine-tuning bu sınıfı görünür kılmanın ön koşulu değildir.

## 3. Yaklaşımlar ve seçilen yol

| Yaklaşım | Avantaj | Sınır / maliyet | Karar |
|---|---|---|---|
| Hazır modeli ölçüp yalnızca ayarlarını iyileştirme | En düşük eğitim ve etiketleme maliyeti | Sahneye özgü tespit/sınıf hataları kalabilir | Başlangıç ölçümü olarak kullanılacak |
| Başlangıç ölçümünden sonra hedefli fine-tuning | Eksiklikler kanıtlanır; etiketleme ihtiyaca göre yapılır | Ek veri, eğitim ve bağımsız karşılaştırma gerektirir | Kullanıcının seçtiği yaklaşım |
| Baştan kapsamlı dört sınıflı eğitim verisi hazırlama | Veri kapsamı baştan kontrol edilir | Başlangıç başarısı bilinmeden büyük etiketleme yükü oluşturur | İlk aşamada seçilmedi |

Fine-tuning yalnızca dedektörün tespit ve sınıf hataları için aday çözümdür. Kimlik değişmesi takip aşamasında, yanlış çizgi geçişi sayaç/geometri aşamasında incelenir. Eğitim sonucu otomatik olarak üretim modeli yapılmaz.

## 4. Kullanıcı ve ürün sınırları

İlk kullanıcı, kayıtlı trafik videosunu kendi bilgisayarında analiz eden tek kişidir. İlk sürüm sabit kamera, kayıttan işleme, video başına tek yönlü çizgi ve iki geçiş yönünü kapsar. Aynı anda en fazla beş video gönderilir, videolar sırayla işlenir.

Canlı kamera, hareketli kamera, plaka tanıma, bisiklet, kullanıcı hesabı, bulut servisi, çoklu sayım çizgisi ve arayüz yeniden tasarımı bu çalışmanın kapsamında değildir. Eğitim ve etiketleme web uygulamasının kullanıcı akışına eklenmez; geliştirme/değerlendirme araçları olarak ayrı tutulur.

Gündüz, gece, yağmur, yoğun trafik, küçük araçlar ve örtüşme değerlendirmede ayrı koşullar olarak raporlanır. Yalnızca gündüz ölçümüyle gece başarısı iddia edilmez. Verinin temsil etmediği koşullar açıkça doğrulanmamış sayılır.

Başarısızlık sayılan durumlar: doğru toplam arkasında kaçırma ve çift sayımın gizlenmesi; motosiklet başarısının ölçülmeden varsayılması; test verisine göre model ayarlanması; sonuçların kullanılan ayarlarla ilişkilendirilememesi; dosya hatasının başka işleri durdurması veya tamamlanan sonuçları erişilemez bırakması.

## 5. İşlevsel gereksinimler

Bu belgedeki G kimlikleri eski FR kimliklerinin yerine sessizce geçirilmez; uygulama planı onaylanan kapsamı eski gereksinimlerle eşleştirir.

| Kimlik | Gereksinim | Doğrulama |
|---|---|---|
| G01 | 1–5 MP4/MOV/AVI/MKV yükleme; dosya başına en fazla 500 MiB (500 × 1024² bayt); bozuk/uygunsuz dosyaya anlaşılır hata | API sınır ve bozuk dosya testleri |
| G02 | Her video için önizleme, ayrı çizgi, yönü tersine çevirme; sonlu 0–1 koordinatları ve farklı uçlar | API, geometri ve tarayıcı testleri |
| G03 | Dört hedef sınıfı tespit etme ve kareler boyunca takip etme | Etiketli video değerlendirmesi |
| G04 | Alt orta noktanın çizgi parçasını geçişinde kimlik başına en fazla bir olay; yön ve ölü bant kurallarının korunması | Sentetik karşıt örnekler ve elle kontrol |
| G05 | Model, güven eşiği ve algılama çözünürlüğü seçimi; kullanılan tüm ayarları sonuçla saklama | API ve sonuç şeması testleri |
| G06 | Sıralı işleme, aşama/ilerleme, videolar arasında hata yalıtımı, yeniden başlatma sonrası sonuç erişimi | Kuyruk, hata enjeksiyonu, yeniden yükleme testleri |
| G07 | Toplam, iki yön, sınıf ve dakikalık dağılım; Türkçe/İngilizce metinler | Özet testleri ve tarayıcı kontrolü |
| G08 | H.264 işaretli video, olay CSV'si, özet CSV ve makinece okunabilir sonuç | Çıktı testleri ve gerçek tarayıcı oynatımı |
| G09 | Şüpheli geçişleri zaman/neden ile listeleme, videoda ilgili zamana gitme | Kural testleri ve tarayıcı kontrolü |
| G10 | Olası kaçırılanları toplamdan ayrı tutma; mevcut fazla/eksik ifadesini sezgisel uyarı olarak sunma | Özet testi ve açıklama metni |
| G11 | Sayım, sınıf doğruluğu ve performansı ayrı değerlendirme; başarısız/eksik koşuları rapordan saklamama | Referans örneklerle metrik testleri |
| G12 | Yüklenen videoları ve sonuçları güvenli silme; veri klasörü dışındaki yollara dokunmama | Yol doğrulama, Windows kilit ve yeniden deneme testleri |

Sınıf etiketi için başlangıç davranışı, takip boyunca çoğunluk sınıfıdır; eşitlikte toplam güven, sonra kararlı sınıf sırası kullanılır. Videodaki anlık kutu etiketi ile sonuçtaki takip sınıfının farklı olabileceği belgelenir. Etiket doğruluğu hem karedeki tespit hem sayılmış aracın son sınıfı için değerlendirilir.

Sabit sözleşmeler: `Yön 1` negatif taraftan pozitif tarafa geçiştir; kare numarası 0 tabanlıdır, `time_s = frame / fps`; kullanıcı çizgisi normalize saklanır. İlk karşılaştırmada mevcut 2 px ölü bant ve %5 segment uzatma payı korunur ve kayıt altına alınır. Değişiklikler yalnızca geliştirme/doğrulama verisiyle seçilir. Fiziksel aracın kimliği değiştiğinde çift sayım mümkün olduğundan, kimlik başına tek sayım tek başına doğruluk kanıtı değildir.

## 6. Veri ve etiketleme tasarımı

### 6.1 UA-DETRAC ve sınıf uyuşmazlığı

UA-DETRAC'ın sınıfları `car`, `bus`, `van`, `others`; uygulamanın sınıfları `car`, `bus`, `truck`, `motorcycle`dır. `others` doğrudan `truck` değildir; ayrı motosiklet referansı yoktur. Yerel veri dosyaları ve kullanım koşulları bu görevde incelenmemiştir.

UA-DETRAC iki amaçla kullanılacaktır:

- Etiketli izlerden, önceden belirlenen çizgide sınıftan bağımsız geçişler türetmek ve mevcut dedektörün toplam araç yakalama/sayım davranışını teşhis etmek. Sonuç açıkça “UA-DETRAC araç kapsamı” diye adlandırılır; dört hedef sınıfın doğruluk sonucu sayılmaz.
- Sınıf bazlı sonuç veya dört sınıflı eğitim için yalnızca güvenilir eşlemeler ve elle yeniden incelenmiş etiketler kullanmak. `van`/`others` otomatik olarak otomobil/kamyon yapılmaz. Kapsam dışı veya belirsiz araçlar ayrıca kaydedilir.

Mevcut XML okuyucu tüm referans tespitlerine `car` atıyor; mevcut eşleştirme sınıfları yok sayıyor. Bu yol sınıf doğruluğu kanıtı üretmez. Sınıf değerlendirmesi için veri adaptörü ve metrikler genişletilecektir.

### 6.2 Dört sınıflı ek veri

Ek veri, kullanma hakkı bulunan sabit kamera kayıtlarından seçilir. Kaynak, lisans/izin, kamera, tarih/koşul, çözünürlük ve kare hızı bir veri manifestinde tutulur. Kullanıcı etiketleme için zaman ayırmayı kabul etmiştir; henüz belirli video veya etiketleme aracı seçilmemiştir.

Önerilen etiketleme sözleşmesi:

- Otomobil: binek otomobil/SUV; otobüs: yolcu taşımaya yönelik otobüs; kamyon: yük taşımaya yönelik kamyon/çekici; motosiklet: motorlu iki tekerli, scooter dahil. Minibüs, van, pickup ve belirsiz tipler pilot sırasında örneklerle kararlaştırılana kadar belirsiz olarak tutulur; zorla dört sınıftan birine atanmaz.
- Tespit eğitimi için seçilmiş karelerde tüm görünür hedef araçlar kutulanır; yalnızca hatalı aracın kutulanması yeterli değildir. Kutu görünür araç gövdesini kapsar. Ağır örtüşme ve belirsiz sınıf işaretlenir; bu bölgeler doğruluk hesabında nasıl dışlandığı belirtilerek saklanır.
- Sayım testi için kesintisiz klipte fiziksel araç kimliği, sınıf, çizgi geçiş karesi ve yön gerekir. Seyrek etiketlenmiş tekil eğitim kareleri sayım testi yerine kullanılamaz.
- Önce küçük bir pilot etiketlenir; ikinci ekip üyesi tüm pilotu ve sonraki etiketlerin en az %10'unu bağımsız kontrol eder. Uyuşmazlıklar etiket kılavuzuna örnek olarak eklenir. Testteki bütün çizgi geçişleri ikinci kişi tarafından kontrol edilir.
- Başlangıç veri yeterliliği önerisi: bağımsız testte her sınıf için en az 50 gerçek geçiş, en az üç kamera grubu; sınıf başına en az iki grupta örnek. Bu sayı güçlü genelleme garantisi değildir. Sağlanmayan sınıf için “veri yetersiz” yazılır; dört sınıf başarı kapısı kapatılmaz.

### 6.3 Eğitim ve test ayrımı

Öneri: kamera grupları temelinde yaklaşık %60 eğitim, %20 doğrulama, %20 test; kamera sayısı oranı karşılamıyorsa grup ayrımı oranlardan önceliklidir. Aynı kameranın/aynı kaynak videonun klipleri ve benzer ardışık kareler farklı kümelere dağıtılmaz. Grubun kimliği ve dosya özetleri manifestte bulunur.

UA-DETRAC'ın resmi ayrımı korunur. Test etiketlerinin erişilebilirliği veri kabulünde kontrol edilir. Erişilemiyorsa eğitim bölümünden ayrılmış bağımsız bir değerlendirme bölümü oluşturulur ve açıkça “resmi UA-DETRAC test sonucu değil” diye adlandırılır. Mevcut klasör adına güvenerek test iddiasında bulunulmaz.

Test çizgileri, model çıktısı ve hata oranı görülmeden sahne geometrisine göre belirlenir; koordinatlar ve sürüm özeti dondurulur. Çizgi yok sayılan bölgeyi kesiyorsa kabul koşusunda kullanılmaz. Parametre/rozet ayarı yalnızca eğitim/doğrulama tarafında yapılır. Test sonucu sonraki model geliştirmeye yön verirse o test artık geliştirme verisi sayılır ve yeni bağımsız son test gerekir.

## 7. Ölçüm ve kabul koşulları

Bu bölümdeki yeni eşikler tasarım önerisidir. Gerçek test sonucu veya önceden onaylanmış başarı iddiası değildir. Eşikler bağımsız test açılmadan kesinleştirilir; sonucu geçirmek için sonradan düşürülmez.

| Boyut | Ölçüm | Önerilen kabul |
|---|---|---|
| Sayım miktarı | Video başına mutlak/signed hata; havuzlanmış hata = toplam mutlak hata / toplam gerçek geçiş | Dört sınıflı ek kabul kümesinde ≤ %10; UA-DETRAC sonucu ayrı bir tanı raporudur, bu kapının yerine geçmez |
| Olay doğruluğu | Kaçırma ve fazla sayımı ayrı gösteren geçiş precision/recall/F1 | Dört sınıflı ek testte genel precision ve recall ayrı ayrı ≥ %90 |
| Sınıf doğruluğu | Sınıf duyarlı olay precision/recall/F1, dört sınıflı karışıklık matrisi | Her sınıfta precision ve recall ≥ %85; dört sınıflı macro-F1 ≥ %90 |
| Kare tespiti | Ayrılmış, tamamen etiketli karelerde sınıf bazlı AP ve mAP50–95 | Tanı ve model karşılaştırması; bu taslakta ayrı sayısal çıkış eşiği yok |
| Performans | Model yükleme, kare işleme, kodlama ve uçtan uca süre; tepe RAM/VRAM | Ölçüm ve donanım bilgisi zorunlu; ilk sürüm için gerçek zaman/FPS alt sınırı önerilmiyor |
| Yazılım | Hızlı testler, lint, JS sözdizimi, tarayıcı akışı | Hızlı testler ve lint geçmeli; visionflow kapsamı ≥ %90; gerçek uçtan uca örnek doğrulanmalı |

Olay eşleştirme önerisi: sistem ve referans kimlikleri aynı olmak zorunda değildir. Aynı yönde ve en fazla 0,6 saniye farkla gerçekleşen aday geçişler, geçiş çevresindeki kutu/iz örtüşmesi ve konumla fiziksel araç bazında eşleştirilir. Yoğun trafikte yalnızca zaman yakınlığı yeterli kabul edilmez. Otomatik eşleştirmenin belirsiz kaldığı test olayları bağımsız kişi tarafından kontrol edilir; aynı referans veya sistem olayı birden çok kez kullanılmaz. Eşleştirme algoritmasının kesin geometrik eşikleri pilotta doğrulanıp test açılmadan dondurulmalıdır; mevcut ±15 kare zaman eşleştirmesi tek başına kabul kanıtı değildir.

Sınıf duyarlı metrikte yanlış sınıf, tahmin edilen sınıf için FP ve gerçek sınıf için FN olur. Eşleşmeyen olaylar da dahil edilir; yalnızca başarıyla eşleşen araçların sınıf doğruluğu ikincil tanı metriğidir. Boş referans durumunda bölme sonucu başarılı diye sunulmaz: destek sayısı 0, oran N/A, fazla sayım adedi ayrıca yazılır. Eksik sınıf macro ortalamasından sessizce çıkarılmaz; dört sınıflı kabul hesaplanamaz. Başarısız sekanslar ve hariç tutma gerekçeleri raporda kalır; eksik koşulu rapor tam kabul sayılmaz.

İşleme FPS'si ile kullanıcı bekleme süresi ayrıdır. Aynı cihaz ve ayarlarla üç koşunun medyanı raporlanır; tekrarlar arasında sayım değişirse ayrıca belirtilir. 10 dakikalık videonun 20–30 dakikada bitmesi şu anda verilmiş bir garanti veya kullanıcı tarafından seçilmiş süre sınırı değildir.

Önerilen kapsam düzeltmesi: Eski NFR-1'in UA-DETRAC üzerinde otomobil/otobüs/kamyon için verdiği %10 hedef, güvenilir sınıf eşlemesi olmadan bu üç sınıfın doğruluğu diye yorumlanamaz. Bu tasarım ürünün dört sınıflı kabul kapısını ek etiketli veri üzerinde kurar; UA-DETRAC'ın bütün araçları içeren tanı sayımı için ayrı bir geçer/kalır eşiği koymaz. Bu değişiklik de tasarım onayının parçasıdır.

## 8. Mimari ve sorumluluklar

Mevcut tek uygulamalı yapı korunur: tarayıcı, FastAPI, tek sıralı worker ve yerel dosya depolama. Çok kullanıcılı sunucu, dağıtık kuyruk veya yeni veritabanı gerekmiyor. Bu seçim, mevcut kodu ve yerel tek kullanıcı kapsamını esas alan tasarım önerisidir.

```mermaid
flowchart TD
    UI[Tarayıcı arayüzü] --> API[FastAPI doğrulama ve dosya erişimi]
    API --> JOB[İş kuyruğu ve kalıcı durum]
    JOB --> PIPE[Video işleme hattı]
    PIPE --> TRACK[TrackSource ve YOLO11 ByteTrack]
    TRACK --> COUNT[Geometri ve çizgi sayacı]
    TRACK --> FLAGS[Şüphe ve sınıf özeti]
    COUNT --> OUT[Özet CSV ve işaretli video]
    FLAGS --> OUT
    JOB --> STORE[Yerel veri klasörü]
    OUT --> STORE
    EVAL[Bağımsız değerlendirme araçları] --> PIPE
    DATA[Referans etiketler ve veri manifesti] --> EVAL
    TRAIN[Koşullu eğitim araçları] --> MODEL[Onaylı model kaydı]
    MODEL --> TRACK
```

| Alan | Mevcut sorumlu | Tasarım sınırı |
|---|---|---|
| Kullanıcı etkileşimi | `web/` | Yalnızca API; sunucu metnini textContent ile gösterir; TR/EN anahtarları eşit |
| Girdi ve erişim | `api.py`, `paths.py` | Boyut/tür/kimlik/çizgi/model doğrulama; Host/Origin koruması; veri kökü sınırı |
| İş yaşam döngüsü | `jobs.py` | Sıralı yürütme, kalıcı durum, hata yalıtımı, sonuç erişimi, silme |
| Orkestrasyon | `pipeline.py` | Kaynaktan kare tüketme; sayaç, sınıf ve şüphe özetlerini birleştirme |
| Model ve takip | `tracking.py` / TrackSource | Ultralytics bağımlılığı burada; model sınıflarını uygulamanın dört sınıfına dönüştürme |
| Karar kuralları | `geometry.py`, `counter.py`, `suspicion.py`, `summary.py` | Model yüklemez; sahte tespitlerle test edilebilir |
| Çıktı | `export.py` | CSV, video işaretleme ve kodlama; model çalıştırmaz |
| Değerlendirme | `eval/` | Veri adaptörleri, referans olaylar, sınıf/sayım metrikleri, deney raporu |
| Eğitim | Yeni ve ayrı geliştirme araçları | Yalnızca ihtiyaç doğarsa; web worker'ından eğitim başlatılmaz |

Mevcut `Detection`, `CrossingEvent`, `FrameResult`, `ProcessOptions`, `VideoResult` kavramları korunur. Değerlendirmeye gerçek sınıf, fiziksel referans kimliği ve uzamsal eşleştirme verisi eklenmesi gerekir. Referans geçişler mevcut sayım kuralından türetilebilir; ancak aynı kod hatasının iki tarafta gizlenmesini önlemek için elle sayılmış örnekler ve bağımsız geometri testleri zorunludur.

### 8.1 Model kaydı ve fine-tuning uyumu

Hazır modellerde COCO kimlikleri 2/3/5/7 kullanılır. Dört sınıflı eğitilmiş modelin 0–3 kimlikleri aynı anlama gelmez. Her onaylı modelin yerel ağırlık yolu/özeti, sınıf adları ve açık kimlik eşlemesi saklanır; COCO eşlemesi özel modele körlemesine uygulanmaz. Eşleme eksik veya sınıflar uyumsuzsa çalışma başlamadan reddedilir.

Kullanıcı API'ye rastgele ağırlık yolu veremez; kayıtlı model kimliğini seçer. Eğitim çıktısı, doğrulama raporu ve ağırlık özetiyle bu kayda alınır. Modelin farklı olması sayaç kurallarını değiştirmez. Ağırlık ve veri setleri Git'e eklenmez.

### 8.2 İş tutarlılığı ve veri yaşam döngüsü

QUEUED → RUNNING → DONE/ERROR durumları korunur. Kuyruğa alınamayan videonun rezervasyonu serbest bırakılır. Kalıcı kayıt ile bellek/kuyruk tutarlı olmalıdır; boş kuyrukta sonsuz QUEUED işi oluşmamalıdır. Tamamlanmış çıktıların son durum yazımı başarısızsa yeniden başlatmada doğrulanabilir bir tamamlanma kaydı üzerinden kurtarma gerekir.

Geçici çıktılar başarılı tamamlanmadan indirilebilir sonuç sayılmaz. Silme başarısız olursa işin durumu ve kalan dosyaları tutarlı kalır; yeniden başlatmada sürdürülebilen silme işlemi tasarlanır. Kayıtlardan gelen kaynak yolları dahi izin verilen veri kökünde doğrulanır.

Mevcut uygulama yüklenmiş kaynak kopyasını başarı/hata sonrası temizler; kullanıcıya ait asıl dosyaya dokunmaz. Bu davranış korunur ve hata sonrası yeniden yükleme gerektiği açıklanır. Eğitim/değerlendirme veri kökü uygulamanın uploads temizliğinden ayrıdır; referans veri asla job temizliğinde silinmez.

Her sonuçta şema sürümü, video/etiket/çizgi özeti, model ve ağırlık özeti, sınıf eşlemesi, confidence, imgsz, takip/sayım/şüphe ayarları, yazılım sürümleri ve donanım bilgisi saklanır. Değerlendirme raporu ayrıca split, koşul, hariç tutulan veri, tekrar sayısı ve rastgelelik tohumunu içerir. Farklı donanımlarda bit düzeyinde eşitlik vaat edilmez; aynı sabit ortamda olay çıktısının kararlılığı sınanır.

## 9. Kalite ve işletim kısıtları

- Python 3.11+, proje `.venv` ortamı ve mevcut pinler korunur. Birincil platform Windows; Linux desteği mevcut hedef olarak sürer, ölçülmeden doğrulandı denmez.
- İşleme yereldir. Veri gönderimi eklenmez. İlk paket/ağırlık hazırlığı ile çevrimdışı çalışma ayrılır; model indirme ve eğitim ancak ayrıca yetkilendirilmiş çalışma kapsamında yapılır. Ultralytics telemetri ayarının kapalı olduğunun doğrulanması kurulum kontrolüne dahil edilir.
- Veri varsayılan `%LOCALAPPDATA%/visionflow` altında kalır; `VISIONFLOW_DATA_DIR` için mutlak çözümlenmiş kök kullanılır. OneDrive ve Windows dosya kilitleri hata testlerine dahil edilir.
- Uzun video için RAM riski ölçülür; geçmiş tespitleri tutan yapı sınırsız ölçeklenebilir varsayılmaz. Desteklenen azami süre/çözünürlük ilk profil ölçümünden sonra yayınlanır; 500 MiB sınırı tek başına bellek garantisi değildir.
- Sezgisel fazla/eksik değerleri istatistiksel güven aralığı değildir. Güvenilirlik eşikleri doğrulama verisiyle kalibre edilene kadar arayüzde deneysel olduğu açıkça belirtilir; HIGH rozeti doğruluk kanıtı olarak kullanılmaz.
- Kod değişiklikleri TDD, hızlı çevrimdışı testler, ruff ve ilgili JS/tarayıcı kontrolleriyle yapılır. Test kapsamı gerçek model başarısının yerine geçmez. Commit/push kullanıcıya aittir.

## 10. Aşamalar ve çıkış kanıtları

1. Tasarım onayı: kapsam, önerilen eşikler ve performans yaklaşımı kabul edilir. Sonra writing-plans ile mevcut kodu esas alan uygulama planı hazırlanır.
2. Değerlendirme temeli: veri erişimi/lisansı, sınıf kılavuzu, pilot etiketler ve split manifesti doğrulanır; gerçek veri şeması ve eşleştirme protokolü kesinleştirilir. Bunlar tamamlanmadan geniş etiketleme/eğitim başlatılmaz.
3. Başlangıç ölçümü: yolo11n/s/m ve 640/960/1280 seçenekleri geliştirme/doğrulama verisinde bütçeye göre kademeli karşılaştırılır. Önce n/s ve 640/960 denenmesi öneridir. Test üzerinde model seçilmez.
4. Hata analizi: tespit, sınıf, takip ve sayım hataları ayrılır. İş kalıcılığı, çizgi doğrulama ve deney ayarı kaydı gibi doğrulanmış yazılım sorunları giderilir.
5. Koşullu fine-tuning: veri yetersizliği ve hatalar uygunsa dört sınıfı temsil eden veriyle eğitim yapılır. Süre/epoch/augmentation bütçesi pilot sonuçlarına göre planlanır; bütün modelleri eğitmek zorunlu değildir.
6. Son karşılaştırma: seçilmiş hazır ve gerekiyorsa eğitilmiş aday, kilitli bağımsız testte aynı protokolle bir kez karşılaştırılır. Eşikler sağlanmıyorsa sonuç dürüstçe raporlanır; kapsam değişikliği yeni karardır.
7. Teslim doğrulaması: temiz Windows kurulumunda yükle → çizgi → sayım → oynatma → CSV → yeniden başlatma → silme akışı; ayrı Linux kontrolü veya doğrulanmamışlık notu; belgelerin eşitlenmesi.

Kabul eşiklerini doğrulamada sağlayan adaylar arasında en düşük uçtan uca süre tercih edilir; süre farkı küçükse daha düşük bellek ve daha basit dağıtım tercih edilir. Fine-tuned adayın hiçbir sınıfın F1 değerini başlangıca göre 2 yüzde puanından fazla düşürmemesi önerilir; tüm mutlak kabul eşikleri ayrıca sağlanmalıdır. Nihai testten sonra yeniden seçim/ayar yapılmaz; başarısızlık yeni geliştirme turu gerektirir.

## 11. Onay kapsamı ve uygulayıcıya bırakılanlar

Bu taslak proje ölçeğindedir; tek küçük özellik değildir. Onayda özellikle dört sınıflı ek veri kapsamı, §7'deki yeni başarı eşikleri, §6.2'deki asgari veri önerisi ve gerçek zaman zorunluluğu olmaması gözden geçirilmelidir. Hedef donanımın güncel CUDA kullanılabilirliği, etiketli video kaynakları ve teslim tarihi henüz belirlenmemiştir; performans/etiketleme takvimi bunlara bağlıdır.

Uygulayıcı mevcut modül sınırları içinde yardımcı dosya ayrımını, etiketleme aracını ve serileştirme ayrıntılarını seçebilir. Pilot veriye bağlı eşleştirme geometrisi ve eğitim bütçesi, ayrı doğrulama çıktısıyla dondurulacak teknik kararlardır. Sınıf kapsamını, test ayrımını ve kabul eşiklerini kendi başına değiştiremez. Yeni veritabanı, web framework'ü veya takip algoritması bu tasarımdan otomatik yetki almaz.

## 12. Kaynaklar ve doğrulanmamışlık sınırı

- `Hafta3_Proje_Raporu_.docx`: önceki görüşmede içerik olarak incelendi; hazır model, üç sınıf, web entegrasyonu ve kısa demo sonuçları. Bu taslaktaki dört sınıflı başarı iddiası için kanıt değildir.
- `docs/requirements.md`, `docs/STATUS.md`, `docs/reports/LATEST.md`, `docs/reports/REVIEW.md`, 2026-10-28 tasarımı: mevcut kapsam, uygulama durumu ve önceki inceleme bulguları.
- `src/visionflow/` ve `eval/`: mevcut uygulama sınırları, COCO eşlemesi ve değerlendirme eksikleri.
- [UA-DETRAC makalesi](https://arxiv.org/abs/1511.04136) ve [yazar kopyası](https://faculty.ucmerced.edu/mhyang/papers/cviu2020_detrac.pdf): veri seti ve sınıf kapsamı; önceki görüşmede kaynak kontrolü yapıldı.
- [Ultralytics COCO sınıf listesi](https://docs.ultralytics.com/datasets/detect/coco): hazır modelin hedef sınıfları; önceki görüşmede kaynak kontrolü yapıldı.

Bu belge hazırlanırken gerçek model, eğitim, UA-DETRAC veri yükleme veya donanım performans deneyi yapılmamıştır. Önerilen metrikler ve model kayıt/kurtarma davranışları mevcut kodun tamamlanmış özellikleri olarak sunulmamalıdır.
