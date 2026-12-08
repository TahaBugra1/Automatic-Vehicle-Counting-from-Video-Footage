# STATUS

Güncelleme: 2026-12-08. Bir sonraki ajan için kısa, olgusal durum. Kurallar: `AGENTS.md`.



## Kesintiden dönen izde çift sayım — 2026-12-08
- Hedef MVI20011 small28/f45 ve64/f48 tek fiziksel nesne görsel kontrolü; alt tür bağımsız insan onaysız. v3kimlik kuralı ikinci64geçişini bastırır,28'i korur. Eski5ortak kare/eşikler gevşetilmedi; yeni yol doğum-ortak konum, her dönüş gözlemi eşleşmesi, yoğun ara iz ve güncel hareket/süre uyumu ister. Etkin iz ilkkaresi budamadan etkilenmez;iz yaşlanınca metadata temizlenir.
-19kayıt karşılaştırması:16koşu447→446,yalnız64/f48silindi;3eski video199→199. Korunan kimlik/kare/yönler aynı. Pipeline özet/alias/işaretleri tutarlı; önceki geceotobüsübus düzeltmesi korunur. Bu geliştirme kanıtı,bağımsız5sınıf doğruluğu değil.
- Son gerçekYOLO11s:664kare/28geçiş;28/f45var,64geçişi yok. Kanıt %LOCALAPPDATA%/visionflow/experiments/deadline-20261208/duplicate-acda3db9/live-20011-small-final. Rapor docs/reports/2026-12-08-returning-alias.md/.json.
-23yeni test;son474passed/1skipped/1deselected,42.77sn,kapsam%91.5147;Ruff/3JS/diff temiz. Tek bağımsız incelemede2Important yanlış birleştirme bulgusu8negatif RED→GREEN testiyle düzeltildi;son suite/replay/realYOLO geçti,ikinci inceleme yok.
- Ürün kimlik/sayım davranışı değişti;model varsayılanı/ağırlık/oylama/eğitim değişmedi. Sunucu yeniden başlatılmadı;eski işler yeniden hesaplanmadı.
- Sonraki: kalan sınıf hataları ve ayrı video/referans doğrulaması;iki nihai holdout ve beşsınıflı kabul/teslim kontrolü açık. Eskiotobüs344wrongtruck hâlâ açık. Fine-tuning için veri/ortam şartları sağlanmış değil.

## Sınıf oylaması düzeltmesi — 2026-12-08
- Ürün değişti: TrackRecorder.track_classes(frame_size=...) görüntü sınırına2px yakın kutuları dışlar; en az5iç gözlem ve salt çoğunluk varsa iç oy, yoksa tüm-iz fallback. Boyutlar ilk FrameResult'tan gelir; alan/güven/zaman filtresi yok. Model varsayılanı/ağırlığı/sayaç/takip/eğitim değişmedi.
- Hedef MVI40962 nano track13/kare99 artıkbus; ham bus→soncar hatası düzeldi.16koşu/447modelolayı replay'inde yalnız bu sınıf değişti;kimlik/kare/yön/sayılar korundu. Eski199karar değişmedi;çekici366truck kaldı. Bu kayıtlar geliştirme kanıtı,bağımsız doğruluk ölçümü değil.
- Son gerçek YOLO kontrolü:30sn hedefgeceklibi,750kare/28geçiş,track13kare99bus→bus. Önceki16koşu yeniden çıkarım yapılmadan kayıttan oynatıldı. Eskiotobüs344truckhatası hâlâ açık.
- Kanıt docs/reports/2026-12-08-class-voting.md ve.json; %LOCALAPPDATA%/visionflow/experiments/deadline-20261208/class-vote-4f85c049.2hashli gerçek izfixture'ı korundu;13yeni regresyon.451passed/1skipped/1deselected,38.08sn,kapsam%91.48695;Ruff/3JS/diff temiz.
- Tek bağımsız incelemede1Important koordinatbulgusu RED→GREEN düzeltildi;son tamtestgeçti,ikinciinceleme yok. Kural eşikleri geliştirme kararıdır,kalibre güven/kabul eşiği değil. Sınıfbelirsizliğiişaretleri korunur.
- Sunucu yeniden başlatılmadı;mevcutişler yeniden hesaplanmadı. Yeni kodla analiz gerekir.
- Sonraki: MVI20011 small28/64çoklu kutu/iki kimlik sayımı incelemesi. Diğer sınıfhataları,holdout ve bağımsız beşsınıf kabul/ürün teslim kontrolü açık.

## Teslim planı ve ilk gerçek ölçüm — 2026-12-08
- Kesin teslim 10 Aralık 2026 09.15 TR. Kök PLAN.md geçerli; aday dondurma 9 Aralık16.00, paket21.00.
- Başlangıç karşılaştırması tamam: 8 geliştirme klibi/5 sahne grubu,16 gerçek n/s koşusu,5.858 kaynak/11.716 model karesi.640,0.25; mevcut ByteTrack/sayaç/oylama.16/16 DIAGNOSTIC; beş sınıf kabul INCOMPLETE. Ürün kodu/model varsayılanı değişmedi; eğitim/GPU kurulumu yok.
- Kanıt: docs/reports/2026-12-08-deadline-baseline.md ve .json. Deney: %LOCALAPPDATA%/visionflow/experiments/deadline-20261208/baseline-0f0d445e. Seçimler/hashler,iz/geçişler,zamanlar,24kare piksel/ofset denetimi ve24 insan onaysız aday/HTML hazır. Aday sayısı bağımsız fiziksel araç sayısı değildir. Eski JSON yedeği korundu; tarayıcı ilerlemesi okunmadı.
- Bulgular: MVI40962 nano track13 kare99/source599: anlık bus→son car; iz oyları car50/bus22/truck1. Small aynı otobüsü bus tutuyor. MVI20011 small28/64 kare45/48 aynı bölgeyi0.12sn arayla sayıyor; takipsiz predict de üst üste kutular üretiyor. Fiziksel kimlik/alt tür insan onaysız. XML'deki etiketsiz iki tekerliler otomatik FP sayılmadı.
- eval/deadline_baseline.py: kaynak ofseti, aynı ayarlar/hash önbelleği, tek klip hata satırı, tam ardışık kare şartı, veri üstüne yazma koruması, ayrı pipeline/worker süreleri. İlk4 inceleme bulgusu regresyonla düzeltildi; ikinci bağımsız inceleme yok.
- Son doğrulama438passed,1skipped,1deselected;35.49sn;kapsam%91.4764;Ruff/3JS/diff temiz. İlk32 test hatasının UTF8/Unicode geçici yol nedenleri yalnız test JSON okuma/JPEG yazımında düzeltildi; aynı Türkçe yolda43hedef ve438tam test geçti.
- Eksikler: iki ayrı nihai holdout, doğrulanmış fiziksel olaylar, beş sınıflı bağımsız referans, ürün uçtan uca teslim kontrolü. İlk hazırlık ile koşu çakıştı; hızlar gözlemsel, tek kontrollü uçtan uca duvar ölçümü açık.
- Sonraki: önce iki somut oylama/çoklu kimlik sorununu hedefli incele; kanıtlanan hata için regresyon ve tek etkili düzeltme. Small'a kör geçiş/fine-tuning/geniş etiketleme yok.16koşu yeni grafik için tekrar çalıştırılmaz; aynı kanıt kullanılır.

## Beş sınıflı sayım — 2026-12-07
- Kullanıcı bisikleti de SAYMAYI açıkça onayladı. Güncel sınıflar car,bus,truck,motorcycle,bicycle. Canonical YOLO eğitim0/1/2/3/4; COCO eşlemesi2/5/7/3/1. AGENTS.md, CLAUDE.md, gereksinimler, README, etiketleme ve protokol güncellendi. Eski dört sınıflı tasarımlar tarihsel.
- Ürün: bisiklet takip/sayım, yönler, sonuç JSON, CSV/özet CSV, TR/EN sınıf tablosu/grafik/HTML rapor. counted_classes yeni sonuçlarda kapsamı gösterir; eski sonuçlarda bisiklet verisi yoksa sıfır diye sunulmaz. Eski4 sınıflı özel modeller seçime alınmaz; kayıtları uygulama açılışını engellemez.
- Değerlendirme: scope=five_class, metrics schema_version3, macro-F1 beş sınıftan hesaplanır. Eski four_class okunur fakat beş sınıflı PASS vermez. Desteği olan ama hiç bulunamayan sınıf F1=0/FAIL; GT desteği eksikse INCOMPLETE. AP ortalaması beş sınıfın tamamı ölçülmediyse null.
- Pilot/etiketleme: aynı %LOCALAPPDATA%/visionflow/experiments/four-class-pilot-20261205/annotation_batch_v1 yolu ve dataset_id korundu. Klasör adı tarihsel; içerik beş sınıflı. Dört kaynak dosyasının before-five-class-20261207 yedeği var.32kare/229ön kutu korundu; kaynak görüntüler/XML değişmedi.
- JS geçişi: dört sınıflı tarayıcı/JSON kutu-sınıf-kimlik/dışlama kayıtları korunur; eski tamamlanma önceki inceleme alanına alınır ve bisiklet kontrolü için yeniden onay gerekir. JSON yükleme paketin kaynak/grup/split/ölçü/hash bilgilerini doğrular; bozuk kutuları reddeder. Depolama kotası/yükleme hatası eski çalışmanın üzerine ilk paketi yazamaz.
- Diskteki orijinal manifest taslaktır, READY=False. Kullanıcının tarayıcıdaki manuel etiket ilerlemesi bağımsız olarak okunmadı; diskte0onay görmek kullanıcı çalışmasının silindiği anlamına gelmez. Beş sınıfın insan onaylı desteği hâlâ UNVERIFIED; pilot train20/val10 benzersiz nesne HER sınıf için gerekir.
- Doğrulama:429passed,1skipped,1deselected; kapsam%91,48;34,11sn. Ruff/3JS/diff temiz. Fresh review five_class_review bulguları RED→GREEN regresyonlarla düzeltildi; düzeltme sonrası ikinci bağımsız inceleme yapılmadı. Gerçek YOLO koşusu/eğitim yok. Sentetik bisiklet uçtan uca sayım+CSV+TR/EN rapor testi geçti.
- Görsel: Edge headless ile gerçek paket sayfası ve sentetik beş sınıflı rapor incelendi. Mevcut kalabalık kutu etiketlerinin üst üste binmesi küçük kullanılabilirlik sorunu olarak sürüyor.
- Sonraki: JSON yedeğini indir, aynı etiketleme sayfasını yenile; eski tamamlanan karelerde bisikletleri ekleyip yeniden onayla. Ürün sayımı için sunucuyu yeniden başlat ve videoyu yeniden analiz et. Veri/CUDA hazır olmadan fine-tuning yok; paket/ortam değişmedi.

## Fine-tuning hazırlığı — 2026-12-05

- Kullanıcı dört sınıf kuralını ve pilotun uygulanmasını onayladı. Kural: docs/data-labeling.md; plan: docs/superpowers/plans/2026-12-05-four-class-pilot-data.md. İlk üç hazırlık görevi tamamlandı; koşullu eğitim görevi etiket ve CUDA bekliyor.
- Envanter: 60 resmi train dizisi, 83.791 JPEG; ham car 5.192, van 611, bus 106, others 43 dizi içi nesne. XML'de motorcycle yok. 40 resmi test dizisi pilot veri üretimine alınmadı.
- eval/pilot_camera_groups.json: ilk/orta/son sahne incelemesine dayalı muhafazakâr kamera grupları. MVI_40871 karantinada; önceki kontrol dizileri eğitimden hariç. Bu geliştirme ayrımı insan/GPS ile bağımsız kamera doğrulaması veya nihai kabul testi değildir.
- İlk paket: %LOCALAPPDATA%/visionflow/experiments/four-class-pilot-20261205/annotation_batch_v1. 32 aday kare: 22 train, 10 val; 229 ham kutu (car168, bus27, van26, others8). Bunlar onaylı dört sınıflı etiket veya sınıf dengesi kanıtı değildir.
- Offline araç annotate.html: bütün görünür hedefleri inceleme, sınıf/kimlik düzeltme, eksik kutu ekleme, mor ignored-region kontrolü, dışlama, tarayıcı kaydı ve ayrı JSON indirme. Sarı geçiş çizgisi yok; eğitim karesi etiketleniyor. İlk kullanıcı adımı: Taha adıyla yalnız ilk kareyi incelemek.
- eval/finetune_data.py: eksiksiz inceleme/kimlik/kutu/hash, kaynak-dizi-grup-split tutarlılığı, sınıf başına benzersiz destek (train20/val10), nesne başına en fazla3 kare ve en az2 eğitim grubu zorunlu. Çakışan Windows adları reddedilir. Atomik YOLO çıktısında kopyalanmış baytların hash'i denetlenir; rapor girdileri ezemez.
- Gerçek paket: reviewed=0, destek bütün sınıflarda0, READY=False. Dışa aktarım denendi ve reddedildi; yolo_export_v1 oluşturulmadı. 29 karede etiketsiz kaynak bölgeleri var, bunlar ayrıca incelenmeli. Motosiklet örneği yeterliliği UNVERIFIED; gerekirse ek veri gerekir.
- Doğrulama: 418 passed, 1 skipped, 1 deselected, kapsam %91,47, 36,03sn; Ruff, üç JS sözdizimi kontrolü ve git diff --check temiz. Yeni hazırlık testleri37 adet. Bağımsız incelemedeki 8 Important bulgu ve küçük kayıt/yarım çıktı sorunları yeniden üretildi, regresyonlarla düzeltildi. Edge headless gerçek görüntü/kutular/mor alanları gösterdi; insan etiket doğruluğu henüz ölçülmedi.
- RTX4060 Laptop8188MiB mevcut; .venv torch2.15.0+cpu/cuda=False. Paket/ortam değişmedi, eğitim başlamadı. Etiketler hazır olduğunda resmi GPU paket uyumu doğrulanacak; sessiz CPU eğitimi veya otomatik model dağıtımı yok.
- Küçük kullanım sınırı: kalabalık karede kutu etiket yazıları üst üste gelebilir; alttaki seçim/sınıf tablosu kullanılabilir. Kaynak veri ve ürünün mevcut model/oylama akışı bu görevde değişmedi.

## Raporlama entegrasyonu — 2026-12-04

- Tamamlandı: yerel/TR-EN HTML rapor indirme, dakikalık sınıf grafiği, takip kimliği ve geçiş sayısı ayrımı. Sayım/takip/model/sınıf oylaması değişmedi; harici repo kodu kopyalanmadı.
- `GET /api/jobs/{id}/report?lang=tr|en`: tamamlanmış iş JSON+CSV dosyalarından, kaçış uygulanmış HTML ve inline SVG; tamamlanma dosyası sözleşmesi korunur. Eski sonuçlarda eksik takip sayısı “Veri mevcut değil”; eski rapor grafikleri CSV kare/FPS bilgisinden türetilir.
- Doğrulama: **381 passed, 1 skipped, 1 deselected; coverage %91,47 (36,49 sn)**. Ruff temiz; iki JS sözdizimi kontrolü ve git diff --check temiz. 60 saniye sınırı, dil/işaretler ve silme yarışı için RED→GREEN regresyonlar var.
- Bağımsız inceleme: engelleyici bulgu kalmadı. TR/EN masaüstü arayüz ve rapor, eski/yeni örnekler Edge headless ile incelendi; 420px kontrolde mevcut yatay taşma görüldü, bu görevde genel duyarlı düzen değişmedi.
- Küçük ertelenenler: rapor bilgi tablosunun “Video/Sayı” başlıkları daha açık olabilir; elle bozulup yeniden imzalanmış bazı yapısal veri tipleri genel 500 hatasına düşebilir. Mevcut dosya bozma/silme durumları yerelleştirilmiş hatalarla test edildi.
- Devam noktası: `docs/reports/2026-12-04-classification-checkpoint.json`. 12 otobüs+12 kamyon/68 karelik geliştirme grubunda yolo11s temsil kareleri 12/12 otobüs, 7/12 kamyon. Fine-tuning pilotunun veri/bölme planına dön; dört sınıf kabulü henüz doğrulanmadı.

## Özet
`visionflow`: yerel YOLO11 + ByteTrack araç sayımı; yönlü çizgi, şüphe işaretleri,
H.264 video ve CSV çıktıları. Son görev: ortak sayaçta örtüşen takip kimliklerinden
kaynaklanan çift geçiş düzeltildi. Sysvideo ham izlerinin aynı çizgiyle yeniden
oynatımı: 640 çözünürlükte 40->39 (yalnız 171 kopyası), 960'ta 41->40 (yalnız
391 kopyası); gerçek SUV 307 korundu. Bunlar genel doğruluk/kabul sonucu değildir.
Motosiklet kaçırma, örtülme, geç tespit, sınıf oylaması ve 640'taki 295 referansı açık.

2026-11-07: UA-DETRAC XML referansındaki her araç kimliği için ayrı LineCounter kullanılıyor; yakın gerçek araçların kopya filtreyle birleşmesi önlendi. MVI_39761 ve MVI_40204 referansları sırasıyla 29 ve 77, iki eval yolu aynı olayları üretiyor. MVI_40204 örtülen otomobilin ham YOLO kutusu geçiş karesinde var, ByteTrack izi kopuyor; 0,81 eşleşme eşiği denemesi toplamı 76’dan yükseltmedi. Üretim takip ayarı değişmedi.
Takip tanısı: MVI_40204/960'ta otomobil 145'in izi 1122'de çizgiye 10 px kala bitti ve MISSED bayrağı üretildi. Ham YOLO 1123'te 0,256, 1125–1127'de 0,101/0,118/0,168 güvenle kutu verdi; 1124'te kutu yok. Düşük eşikli ByteTrack denemesi de toplamı 76'dan yükseltmedi. İki UA sekansında son noktadan iki karelik hareket tahminiyle ek geçiş adayı yalnız bu izdi; bu, genellenebilir doğruluk kanıtı değildir. Üretim kodu/ayarları bu tanıda değişmedi. MVI_20011 XML referansı yeni kodla yine 27.
Depo dışı iz kurtarma prototipi: MISSED izler arasından çizgiye yaklaşan, iki karelik hareketi çizgiyi geçen aday seçildi; iki UA videosunun 640/960 kayıtlarında tek aday MVI_40204/960 iz 1074. Sonraki 8 karede konum/boyut/hareket kapısından geçen ham YOLO kutuları 1123, 1125, 1126, 1127'de bulundu; çizginin ötesinde üç gözlem var. Kutuların XML otomobil 145 ile IoU değerleri 0,924/0,889/0,940/0,920. 1125'teki kısmi kutu elendi. Bağımsız videoda yanlış eşleşme ölçülmedi; üretim sayacı değişmedi.
Ek kontrol: MVI_20011/960 ve model sonucundan önce çizgisi dondurulan MVI_20032, MVI_39771, MVI_40201/960 üzerinde aynı aday kuralı ek geçiş önermedi. Son üç videonun sistem/XML toplamları 5/5, 18/18, 61/61; olay bazlı doğruluk ve bağımsız olumlu kurtarma hâlâ UNVERIFIED. Protokol, sonuçlar ve karmalar `%TEMP%/visionflow-recovery-blind-3q3nukg4` altında. Taslak tasarım: `docs/superpowers/specs/2026-11-07-raw-crossing-recovery-design.md`; üretim kodu değişmedi.
2026-11-09: `eval/recovery.py` ve `eval/recovery_probe.py` deney aracı eklendi; `src/`, web ve kesin sayım değişmedi. Gerçek MVI_40204/960 raporunda temel 76/77 (76 olay eşleşmesi), önerili 77/77 (77 eşleşme), yanlış ekleme 0; öneri iz 1074 → XML 145. MVI_20011/960 kontrolünde aday 0, temel/önerili 28 sayım ve 27 eşleşme. Raporlar `%TEMP%/visionflow-recovery-reviewed-uj058y63` ve `%TEMP%/visionflow-recovery-control-w8cmc5rp` altında. Bağımsız olumlu kurtarma ve dört sınıf kabulü UNVERIFIED.
2026-11-11: MVI_39931/960'da aynı beyaz motosikletin 623/818 ve 611/821 çift geçişi, gerçek iz fixture'ıyla RED→GREEN düzeltildi. `CrossingIdentity` v2, kesilen iz yeniden belirdiğinde eski son konum uyumu, devam eden diğer izin kesintisizliği/hareketi ve zaman hizalı kutu uyumu istiyor. Bağımsız incelemenin bulduğu ayrışan araç yanlış bastırması negatif RED→GREEN testle kapatıldı. Son gerçek video: MVI_39931 22→21, XML eşleşmesi 17→17, yalnız 611 çıktı; MVI_40243 ilk düzeltmede 147→147 ve 147 eşleşme değişmedi. Bu, genel yanlış birleştirme oranını kanıtlamaz. Kurtarma MVI_40243'teki iki otomobili 0/2 kurtardı; eval dışında kullanılmıyor.

## Git
- Son commit: `232aa67 feat: improve vehicle counting and evaluation tools` (2026-11-12 okunan HEAD). Kullanıcı commit eder, ajanlar etmez.
- Commit edilmemiş: kullanıcıya ait `Hafta5_Proje_Raporu.docx` ve yeni `Hafta6_Proje_Raporu.docx`; bu görev kod değiştirmedi.
- Roller: Claude = ana geliştirici, Codex = bağımsız değerlendirici (`AGENTS.md`). Son Codex değerlendirmesi: `docs/reports/REVIEW.md`; son görev raporu: `docs/reports/LATEST.md`.

## Tamamlanan
- 2026-11-12: `Hafta6_Proje_Raporu.docx`, Hafta 5 şablonuyla hazırlandı; dış kaynaklar doğrulandı ve ölçüm iddiaları Git commit `232aa67` içindeki proje kayıtlarına [5] bağlandı. FastAPI [4] ve UA-DETRAC sınıf sınırı [5] metinde açıkça atıflandı. Kullanıcının beyanıyla ekip içi çalışma sürecindeki altı kriterin tamamı √ olarak işaretlendi; ekip üyelerinin katkıları bağımsız doğrulanmadı. ONLYOFFICE'te 5 sayfa ve işaretlerin görünümü kontrol edildi. Son test: 348 passed, 1 skipped, 1 deselected; kapsam %91,32; Ruff temiz. Dört sınıflı bağımsız kabul UNVERIFIED.
- 2026-11-07: çift geçiş filtresi; sınırlı geçmiş, güncel ve simetrik hareket kanıtı,
  `result.json/duplicate_tracks` audit, ayarları içeren deney kimliği. Bağımsız
  incelemenin eski kanıt ve örnek tahliye sırası bulguları regresyon testleriyle
  giderildi. Ayrıntı: `docs/superpowers/specs/2026-11-07-duplicate-crossings-design.md`.
- 2026-11-09: yalnız `eval/` için ham kutu kurtarma değerlendirmesi ve olay/GT eşleşme denetimi; test ve plan `tests/test_recovery.py`, `docs/superpowers/plans/2026-11-09-raw-recovery-evaluation.md`.
- 2026-11-11: kesintili aynı motosiklet izinin çift sayım düzeltmesi; test `tests/test_crossing_identity.py`, fixture `tests/fixtures/mvi39931_motorcycle_overlap.json`, plan `docs/superpowers/plans/2026-11-10-motorcycle-duplicate.md`.
- Çekirdek: `counter`, `geometry`, `suspicion` (6 işaret türü), `summary` (fazla/eksik, rozet), `export` (CSV, özet CSV, H.264), `pipeline`.
- `tracking.py`: `TrackSource` + Ultralytics adaptörü (çalıştırma başına ByteTrack ayarı).
- `jobs.py`: sıralı kuyruk, kalıcı sonuç, aşamalar (loading/processing/encoding), süpürme, tek örnek kilidi.
- `api.py`: yükleme (gövde sınırı), işler, indirme, silme, `/api/system`, Host/Origin koruması, TR/EN hata iletileri.
- `web/`: tek sayfa arayüz, TR/EN, sayfa yenilenince işler geri yüklenir.
- `eval/`: UA-DETRAC değerlendirme (havuzlanmış metrikler, `frozen` çizgi koruması).
- Gerçek video bulgularından (2026-10-29): **algılama çözünürlüğü** seçeneği (`imgsz` 640/960/1280, API/arayüz/eval `--imgsz`); **geç tespit** işareti (çizgi ardında ilk kez görülen, uzaklaşan takip, MISSED türünde); işaretli videoda **büyük, arka planlı, sınıf renkli etiket + güven değeri**; sayılan geçişin sınıfı takibin **çoğunluk sınıfı**, "sınıf belirsiz" yalnızca ikinci sınıf ≥ %20 ise.
- `agnostic_nms=True` (tek video ölçümü: kimlik 126→96, çift kutu 301→107, sayım aynı 42). BoT-SORT denemesi: kimlik 77, ama ~%23 yavaş; gerçek sayıyla karşılaştırılmadı, uygulanmadı.
- Belgeler: `README.md`, `docs/requirements.md`, tasarım belgesi, uygulama planı, `start.ps1`.

## Test (2026-11-11, son görevde çalıştırıldı)
- `.venv\Scripts\python -m pytest -q -p no:cacheprovider --cov=visionflow --cov-fail-under=90 --basetemp $testTemp --tb=short`: **348 passed, 1 skipped, 1 deselected**, kapsam **%91,32**, son koşu 29,57 sn.
- `$testTemp`: her koşuda `%TEMP%/visionflow-tests-<GUID>`; varsayılan pytest kökü erişilemiyor.
- `.venv\Scripts\python -m ruff check src tests eval`: All checks passed. `git diff --check`: exit 0.
- MVI_39931/960 son kodla yeniden işlendi: yalnız kopya motosiklet 611 bastırıldı,
  17 XML eşleşmesi korundu. MVI_40243/960 ilk düzeltme koşusunda 147 eşleşme korundu.

## Doğrulanmamış (UNVERIFIED)
- Dört sınıflı bağımsız doğruluk ve çift geçiş filtresinin yanlış birleştirme oranı UNVERIFIED. Sysvideo düzeltme geliştirme verisidir; sonuç test başarısı veya kalibre edilmiş güvenilirlik sayılmaz.
- `imgsz` 1280'in yavaşlama oranı (~4 kat) tahmin, ölçülmedi. Geç tespit işaretinin yanlış alarm oranı ölçülmedi (eval'deki `missed_flag_hit_rate` onu eksik gösterebilir: işaret kare no'su, tespit gecikmesi kadar gerçek geçişten sonradır).
- UA-DETRAC MVI_20011 train pilotu çalıştı (docs/validation/baseline.md); bağımsız dört sınıf/motosiklet kabulü ve NFR-1/NFR-2 doğrulanmadı.
- Son dalganın arayüz değişiklikleri tarayıcıda yeniden denenmedi (önceki sürüm Playwright ile doğrulanmıştı).
- `start.ps1` hiç çalıştırılmadı (yalnızca sözdizimi). POSIX kilit dalı yalnızca sahte modülle test edildi.
- Geliştirme makinesinde PyTorch `2.15.0+cpu`, `cuda.is_available()` False (RTX 4060 Laptop var): GPU kullanılmıyor. README'de CUDA kurulum yönergesi var.
- Rozet eşikleri (`config/reliability.json`) ve şüpheli geçiş eşikleri (`FlagConfig`) yer tutucu; UA-DETRAC ölçümüyle ayarlanacak.

## Bilinen sorunlar (küçük, ertelendi)
- Arayüz: dil değişince oynayan video duruyor; başarılı yeniden denemeden sonra eski hata uyarısı kalıyor; yeniden yüklenen "interrupted" iş TR'de ham metin; şüpheli geçiş `detail` metni yalnızca Türkçe; dar ekranda grafik yazısı küçük; favicon yok; her DONE iş açılışta hemen sonuç çekiyor.
- Sunucu: kalıcı silme günlüğü ve yeniden başlatma onarımı eklendi; gerçek OneDrive kilidi/süreç çökmesi doğrulanmadı. Yükleme süpürmesi yalnızca başlangıçta; uzun videolarda `TrackRecorder` RAM'i büyür; model yükleme/kodlama aşaması kontrollü iptal edilemiyor.
- `.gitignore`: eski `reports/` satırı `docs/reports/`'u da yok sayıyordu, `/reports/` yapıldı (raporlar artık commit'e girer).
- `start.ps1` boş kurulum özeti ve göreli veri kökü için düzeltildi; kaynak yol kapsama denetimi eklendi. Gerçek kurulum çalıştırılmadı.
- Düşük skorlu kutular artık sayaca ulaşabildiği için "zayıf tespit" işareti artabilir (gerçek ölçümde izle).
- Tam ertelenen madde listesi: yerel `.superpowers/sdd/2026-10-28-vehicle-counting/progress.md` (git dışında).

## Sonraki görevler
- Ham kutu kurtarma MVI_40243'teki iki bağımsız kaçırmayı kurtarmadı (0/2). Yeni tespit/takip kayıp yaklaşımını ayrı geliştir; önceden seçilmiş olumlu ve yoğun olumsuz videolarda olay bazlı recall, yanlış ekleme ve ek maliyeti ölçmeden üretim sayacına alma.
- Yeni kesintili iz bastırmasının yanlış birleştirme oranını bağımsız yoğun videolarda ölç; motosiklet sınıfını elle etiketlenmiş videolarla ayrıca doğrula.
- Önce ayrı bir videoda yakın gerçek araçların yanlış birleşmediğini ölç; ardından
  motosiklet tespiti ve sınıf oylaması sorununa dön. Örtülme, geç tespit ve 295'in
  belirsiz referansı da açık kalır; bu görev bunları çözmedi.
- Önceki UA-DETRAC train pilotu: `docs/validation/baseline.md`; dört sınıflı
  bağımsız kabul ve eğitim kararı hâlâ UNVERIFIED. Veri yeniden indirilmez.
- Yeni davranış için uygulamayı yeniden başlatıp yeni analiz çalıştır; eski
  kaydedilmiş işler değişmez. Ham kutu/kimlikler değişmez, kopya geçiş bastırılır.
- Kullanıcının `DEVAM` talebiyle bu görevde Codex geliştirici rolündeydi. Son kayıt:
  `docs/reports/LATEST.md`; commit/push kullanıcıya aittir.

## Hızlı başvuru
- Veri klasörü: `%LOCALAPPDATA%\visionflow` (`VISIONFLOW_DATA_DIR`). Arayüz: `http://127.0.0.1:8000` (`start.ps1`).
- Mimari ve kurallar: `AGENTS.md`. Claude'a özel: `CLAUDE.md`.
