# STATUS

Güncelleme: 2026-11-03. Bir sonraki ajan için kısa, olgusal durum. Kurallar: `AGENTS.md`.

## Özet
`visionflow` çalışan bir uygulama: video yükle, her video için yönlü çizgi çiz, YOLO11 + ByteTrack ile say, sonuç kartı (toplam, belirsizlik, güvenilirlik rozeti, dakikalık/sınıf dağılımı, şüpheli geçişler), işaretli H.264 video + CSV + özet CSV, UA-DETRAC değerlendirme betiği. Gerçek YOLO ile bir video çalıştı (yolo11n, CPU, 47,8 sn, 42 araç, 17,3 kare/sn, güvenilirlik YÜKSEK); **sayım doğruluğu henüz kullanıcı tarafından doğrulanmadı.** Bu videoda sayılmayan bir motosiklet bulundu (dedektör çizgiyi geçerken göremedi, takip çizginin altından başladı).

## Git
- Son commit: `626e1bf` (tüm uygulama). Kullanıcı commit eder, ajanlar etmez.
- Commit edilmemiş: tek örnek kilidi, güvenli silme, kesişim noktasıyla sayım, algılama çözünürlüğü (`imgsz`), geç tespit işareti, okunaklı video etiketleri, sınıf çoğunluk oyu (`src/`, `web/`, `eval/`, `tests/`, `README.md`) ve `AGENTS.md`, `CLAUDE.md`, `docs/PLAN.md`, `docs/STATUS.md`, `docs/reports/`.
- Roller: Claude = ana geliştirici, Codex = bağımsız değerlendirici (`AGENTS.md`). Son Codex değerlendirmesi: `docs/reports/REVIEW.md`; son görev raporu: `docs/reports/LATEST.md`.

## Tamamlanan
- Çekirdek: `counter`, `geometry`, `suspicion` (6 işaret türü), `summary` (fazla/eksik, rozet), `export` (CSV, özet CSV, H.264), `pipeline`.
- `tracking.py`: `TrackSource` + Ultralytics adaptörü (çalıştırma başına ByteTrack ayarı).
- `jobs.py`: sıralı kuyruk, kalıcı sonuç, aşamalar (loading/processing/encoding), süpürme, tek örnek kilidi.
- `api.py`: yükleme (gövde sınırı), işler, indirme, silme, `/api/system`, Host/Origin koruması, TR/EN hata iletileri.
- `web/`: tek sayfa arayüz, TR/EN, sayfa yenilenince işler geri yüklenir.
- `eval/`: UA-DETRAC değerlendirme (havuzlanmış metrikler, `frozen` çizgi koruması).
- Gerçek video bulgularından (2026-10-29): **algılama çözünürlüğü** seçeneği (`imgsz` 640/960/1280, API/arayüz/eval `--imgsz`); **geç tespit** işareti (çizgi ardında ilk kez görülen, uzaklaşan takip, MISSED türünde); işaretli videoda **büyük, arka planlı, sınıf renkli etiket + güven değeri**; sayılan geçişin sınıfı takibin **çoğunluk sınıfı**, "sınıf belirsiz" yalnızca ikinci sınıf ≥ %20 ise.
- `agnostic_nms=True` (tek video ölçümü: kimlik 126→96, çift kutu 301→107, sayım aynı 42). BoT-SORT denemesi: kimlik 77, ama ~%23 yavaş; gerçek sayıyla karşılaştırılmadı, uygulanmadı.
- Belgeler: `README.md`, `docs/requirements.md`, tasarım belgesi, uygulama planı, `start.ps1`.

## Test (2026-11-03, bu oturumda çalıştırıldı)
- `pytest -q --cov=visionflow --cov-fail-under=90 --basetemp <temp>`: **283 geçti**, 1 ortam nedeniyle atlandı, 1 yavaş test seçilmedi; kapsam **%94**.
- `ruff check src tests eval`: temiz. `node --check web/app.js` ve `web/i18n.js`: temiz. `git diff --check`: çıkış 0.

## Doğrulanmamış (UNVERIFIED)
- Gerçek YOLO + ByteTrack yolu **bir videoda** çalıştı ama sayım doğruluğu ölçülmedi. ByteTrack ayarı (güven eşiği takipçide) yalnızca sahte YOLO ile birim testlendi.
- `imgsz` 1280'in yavaşlama oranı (~4 kat) tahmin, ölçülmedi. Geç tespit işaretinin yanlış alarm oranı ölçülmedi (eval'deki `missed_flag_hit_rate` onu eksik gösterebilir: işaret kare no'su, tespit gecikmesi kadar gerçek geçişten sonradır).
- UA-DETRAC XML şeması (1 tabanlı kare no, piksel kutular, yok sayılan bölge testi) gerçek veriyle denenmedi; NFR-1/NFR-2 sayıları ölçülmedi.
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
2026-11-03: Codex, kullanıcının açık uygulama talebiyle `executing-plans` akışına geçti. A1–A4 ve B1–B5 kod/test düzeyinde tamamlandı; bağımsız inceleme sonrası dört önemli açık kapatıldı. Son kontrol: 283 test geçti, 1 ortam nedeniyle atlandı, 1 yavaş test seçilmedi, kapsam %94, Ruff/JS temiz. B5 gerçek modelle çalıştırılmadı. Yerel veri kökünde dört sınıflı manifest/etiket veya UA-DETRAC veri klasörü bulunmadı; yalnızca depodaki `yolo11n.pt` görüldü. B6 pilot kayıtları `docs/validation/data-pilot.md` ve `baseline.md` içinde bekliyor; kullanıcıya veri setini depo dışında indirmesi önerildi. İlerleme kaydı `.superpowers/sdd/2026-11-03-visionflow-implementation/progress.md`.
Sıralı yol haritası ve MVP çıkış koşulları: `docs/PLAN.md`. Hemen sıradaki: (1) kullanıcı veriyi depo dışına indirip yol/izin bilgisini paylaşır, (2) dört sınıflı pilot ikinci kişiyle doğrulanır, (3) dondurulmuş protokolde gerçek val koşusu yapılır. Commit ve push kullanıcıya aittir.

## Hızlı başvuru
- Veri klasörü: `%LOCALAPPDATA%\visionflow` (`VISIONFLOW_DATA_DIR`). Arayüz: `http://127.0.0.1:8000` (`start.ps1`).
- Mimari ve kurallar: `AGENTS.md`. Claude'a özel: `CLAUDE.md`.
