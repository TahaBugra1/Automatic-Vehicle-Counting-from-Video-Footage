# STATUS

Güncelleme: 2026-11-11. Bir sonraki ajan için kısa, olgusal durum. Kurallar: `AGENTS.md`.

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
- Son commit: `4c1a594` (görev başında okunan HEAD). Kullanıcı commit eder, ajanlar etmez.
- Commit edilmemiş: önceki API/paths/validation ve doğrulama belgeleri korunuyor;
  bu görev counter/crossing_identity, pipeline, suspicion, jobs, provenance,
  ilgili testler ve docs durum/plan/rapor dosyalarını değiştirdi.
- Roller: Claude = ana geliştirici, Codex = bağımsız değerlendirici (`AGENTS.md`). Son Codex değerlendirmesi: `docs/reports/REVIEW.md`; son görev raporu: `docs/reports/LATEST.md`.

## Tamamlanan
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
