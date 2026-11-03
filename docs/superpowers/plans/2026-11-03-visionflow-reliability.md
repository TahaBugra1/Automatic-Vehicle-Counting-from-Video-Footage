# VisionFlow Reliability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. AGENTS.md roles and Git prohibitions prevail.

**Goal:** İş gönderimi, tamamlanma ve silme hatalarının yerel uygulamayı tutarsız bırakmasını önlemek.

**Architecture:** Mevcut tek worker korunur. Toplu kayıt öncesinde işler hazırlanır; tamamlanma işareti ve silme günlüğüyle kurtarma `job_storage.py` içinde toplanır.

**Tech Stack:** Python 3.11+, stdlib, mevcut FastAPI/pytest; yeni veritabanı ve bağımlılık yok.

**Spec:** [Onaylı tasarım](../specs/2026-11-03-visionflow-requirements-architecture-design.md), özellikle §5 G01–G12, §8.2 ve §9.

## Global Constraints

- [Ana planın](2026-11-03-visionflow-implementation.md) tüm kısıtları ve tam doğrulama komutları geçerlidir.
- “QUEUED → RUNNING → DONE/ERROR durumları korunur.”
- “Eğitim/değerlendirme veri kökü uygulamanın uploads temizliğinden ayrıdır; referans veri asla job temizliğinde silinmez.”
- “Sezgisel fazla/eksik değerleri istatistiksel güven aralığı değildir.”
- “Commit/push kullanıcıya aittir.” Görev sonlarında yalnızca önerilen commit mesajı verilir.

## Review Focus

1. Batch'in ikinci job.json yazımı kilitli: ilk iş de yürümemeli, iki kaynak tekrar kullanılmalı — A1.
2. Çıktılar hazırken DONE yazımı başarısız: yeniden yüklemede tamamlanma işareti doğrulanmalı — A2.
3. Tamamlanma işareti var fakat çıktı eksik/değişmiş: sahte DONE verilmemeli — A2.
4. Silme sırasında kilit veya uygulama çökmesi: yarım iş DONE gibi sunulmamalı, sonraki başlangıçta silme sürmeli — A3.
5. Kaynak kaydı veri kökü dışında veya dosya adı NUL/CON: dış dosya etkilenmemeli, güvenli ad üretilmeli — A3.

## Task A1 — Toplu iş gönderimini tutarlı yap

**Files:** Modify `src/visionflow/jobs.py` (`submit`, `_persist`), `src/visionflow/api.py` (`create_jobs`); Test `tests/test_jobs.py`, `tests/test_api.py`; gerekirse ortak fixture için `tests/fakes.py`.

**Interfaces:**
- Consumes mevcut `Line`, `ProcessOptions`, `VideoJob`, `FakeSource(gate)` ve `make_video`.
- Produces `JobRunner.submit_batch(items: list[tuple[Path, str, Line, ProcessOptions]]) -> list[str]`; mevcut `submit(...) -> str` tek elemanlı sarmalayıcı olur. Liste sırası korunur.
- API başarı cevabı mevcut `[{job_id, video_id}]` biçiminde kalır. Disk hatası yerelleştirilmiş 503; geçersiz/eksik kaynak 400; zaten gönderilmiş 409.
- Batch günlüğü `output_root/.batches/<batch_id>/transaction.json`, alanlar schema_version=1, state=preparing/committed/aborted, job_ids; yeni job.json kayıtlarında batch_id bulunur. Startup yalnızca committed batch işlerini normal kayıt olarak kabul eder; eski batch_id'siz işler geriye uyumlu kalır. preparing/aborted işleri tekrar kuyruğa alma ve kaynaklarını silme; yalnızca uygulamaya ait hazırlık/çıktı kalıntılarını temizle.

- [ ] **Başarısız testleri yaz.** `test_batch_persist_failure_rolls_back`: ikinci job.json yazımında PermissionError enjekte et, worker'ı gate ile tut; `assert runner.list_jobs() == []`, `assert runner._queue.empty()`, `assert all(p.exists() for p in sources)`. `test_failed_batch_can_be_resubmitted`: ilk POST 503, hatayı kaldırınca aynı iki id ile POST 200 ve iki job; ilk hata sonrası kaynak silme de “already submitted” hatasına düşmemeli. `test_failed_submit_has_no_queued_ghost`: tek kayıt hatasında da liste/kuyruk boş. Hazırlama cleanup'ı kilitli ise kalıntı bir kabul edilmiş job olarak yeniden yüklenmemeli.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_jobs.py tests/test_api.py -k 'batch or queued_ghost'` → yeni davranış testleri FAIL; import/fixture hatasını davranış kanıtı sayma.
- [ ] **Arayüzü uygula.** Girdilerin tamamını doğrula; kayıtları önce job olarak yüklenmeyen batch hazırlık klasöründe yaz, sonra kilit altında yayınla; transaction committed atomik yazılmadan hiçbirini worker kuyruğuna koyma. Yayın sırasında hata olursa bu batch'in bellek kayıtlarını ve görünür kayıtlarını geri al; kaynaklara dokunma. Geri alınamayan dizin preparing/aborted journal nedeniyle startup'ta iş kabul edilmez. API `submitted` kümesini yalnızca başarıdan sonra güncellesin. Çökme sonrası hazırlık/abort kalıntıları güvenli temizlensin; işlenmemiş kaynak kopyaları korunmalı. Commit edilmiş ama process çökmesi nedeniyle yürümemiş batch normal interrupted politikasıyla ele alınır; canlı process'te commit sonrası queue yayınlama shutdown ile aynı kilit altında tutarlı yapılır.
- [ ] **Yeşili doğrula.** Aynı iki test modülünü filtresiz çalıştır → PASS; iki eşzamanlı gönderimde aynı videonun yalnızca bir kez kabul edildiğini ve FIFO sırasını mevcut testlerle koru.
- [ ] **Görev kaydı.** Gözlenen sonuçları raporla. Önerilen commit: `fix: make batch job submission recoverable`.

## Task A2 — Tamamlanmış çıktıları kurtar

**Files:** Create `src/visionflow/job_storage.py`; Modify `src/visionflow/jobs.py` (`_run`, `_load_persisted`); Test Create `tests/test_job_storage.py`, Modify `tests/test_jobs.py`.

**Interfaces:**
- Produces `write_completion(folder: Path, job_id: str) -> None`, `valid_completion(folder: Path, job_id: str) -> bool` in job_storage.
- `complete.json`: `schema_version=1`, `job_id`, güvenli iş özeti (`video_name`, line, created), dört sonuç dosyasının (`annotated.mp4`, `crossings.csv`, `summary.csv`, `result.json`) boyut ve SHA256 değerleri. Sonuç içindeki job_id de eşleşmeli; dinamik dosya yolu kabul edilmez.
- `complete.json` geçici dosya + atomik replace ile en son yazılır; job.json bu imzanın parçası değildir.

- [ ] **Başarısız testleri yaz.** `test_final_status_write_failure_recovers_done`: gerçek FakeSource çıktısı üret, yalnızca DONE job.json yazımını boz, runner'ı kapat/aç; `assert reloaded.get(jid).status == JobStatus.DONE`, `assert reloaded.result(jid)['total_count'] == 1`. `test_completion_rejects_missing_or_modified_output`: marker sonrası her çıktıdan birini eksilt/değiştir → `assert not valid_completion(folder,jid)`. `test_completion_wrong_job_or_path_rejected`: başka id/traversal filename → False. `test_missing_job_json_recovers_from_completion`: tamamlanmış iş özeti marker'dan geri gelsin.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_job_storage.py tests/test_jobs.py -k 'completion or recovers'` → FAIL.
- [ ] **Tamamlanma sırasını uygula.** Tüm çıktıları kapat → marker yaz → DONE bildir. Marker yazılamazsa DONE yok. Startup'ta silme/abort işareti önceliklidir; ardından geçerli completion, sonra normal eski job.json okunur. Geçerli completion kalmış RUNNING kaydını kurtarır; eksik/bozuk completion yeni şemada ERROR yapar. Eski DONE kayıtları marker olmadan geriye uyumlu okunur, bu kurtarma yoluyla yeni eksik iş DONE sayılmaz.
- [ ] **Yeşili doğrula.** İki modülü filtresiz çalıştır → PASS; başarılı ve hatalı işlerden sonra sıradaki işin çalıştığı da geçmeli.
- [ ] **Görev kaydı.** Önerilen commit: `fix: recover completed jobs from verified output manifests`.

## Task A3 — Silme işlemini ve veri kökünü güvenli yap

**Files:** Modify `src/visionflow/job_storage.py`, `jobs.py`, `paths.py`, `api.py`; Test `tests/test_job_storage.py`, `tests/test_jobs.py`, `tests/test_paths.py`, `tests/test_api.py`.

**Interfaces:**
- Produces `resolve_within(root: Path, candidate: Path) -> Path` in paths; kök dışına çözümlenen yol için ValueError, mutlak resolve edilmiş yol döndürür.
- Extend `JobRunner(output_root: Path, source: TrackSource, *, source_root: Path | None = None)`; varsayılan kaynak kökü output_root.parent / 'uploads'. Varsayılan API açık uploads kökünü runner'a geçirir; testlerde dış kaynak fixture'ları açık source_root verir.
- Produces `mark_deleting(output_root: Path, job_id: str) -> None`, `resume_deletions(output_root: Path) -> set[str]` in job_storage. İş klasörü dışındaki `output_root/.deleting/<id>.json` dayanıklı journal'dır, yalnızca doğrulanmış job id içerir; dosya yolu içermez.

- [ ] **Başarısız testleri yaz.** `test_delete_failure_is_pending_after_restart`: bir dosyanın silinmesini kilitle; `assert pending_job.status == JobStatus.ERROR`, `assert pending_job.error == 'deletion_pending'`; sonuç/indirme 409; restart kilit kalkınca klasör ve journal yok. `test_source_outside_root_is_never_deleted`: persisted source dış dosyayı gösterir → içerik aynı. `test_symlink_escape_rejected`: desteklenen ortamda symlink dış köke → ValueError; Windows yetkisi yoksa açık skip. `test_windows_reserved_stems`: CON/NUL/AUX/COM1/LPT9, büyük-küçük harf dahil güvenli önek alır. `test_data_override_is_absolute`: göreli ve ~ override doğru çözülür.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_job_storage.py tests/test_jobs.py tests/test_paths.py tests/test_api.py -k 'delet or outside_root or escape or reserved or override'` → yeni vakalar FAIL.
- [ ] **Silme/yol arayüzlerini uygula.** Journal yazılmadan dosya silme; journal varsa DONE kurtarma yok. Silme tamamlanmadığında iş listede ERROR/deletion_pending kalır ve tekrar DELETE kabul eder; startup aynı silmeyi sürdürür. Tek kilit nedeniyle başarısız denemede kaynaklar/dosya izinleri gereksiz değiştirilmez. Yalnızca uygulamaya ait çözümlenmiş source_root içindeki kaynaklar temizlenir. Python 3.11'de os.path.isreserved olmadığı için platformdan bağımsız Windows ayrılmış ad kontrolü kullan.
- [ ] **Davranış değişikliği testini açıkla.** Eski “silme başarısızsa bütün çıktılar aynen kalır” beklentisi genel kısmi silmede mümkün değildir. Yerine onaylı tasarımın dayanıklı pending-delete davranışını test et; eski assertion'ı sadece testi geçirmek için silme. API TR/EN mesajı, UI hata kartında tekrar silme düğmesi korunsun.
- [ ] **Yeşili doğrula.** Dört modülü filtresiz çalıştır → PASS. Yeni root sınırı yüzünden FakeSource iş testlerinde kaynaklar test köküne taşınmış veya açık source_root verilmiş olmalı; üretim sınırını gevşetme.
- [ ] **Görev kaydı.** Önerilen commit: `fix: journal deletions and constrain source cleanup`.

## Task A4 — Kullanıcı akışı ve kurulum doğrulaması

**Files:** Modify `src/visionflow/config.py`, `jobs.py`, `web/app.js`, `web/i18n.js`, `start.ps1`, `README.md`; Test `tests/test_summary.py`, `tests/test_web.py`, Create `tests/test_start_script.py`; Create `docs/validation/application-checklist.md`.

**Interfaces:**
- `ReliabilityThresholds` mevcut alanları korur, `placeholder: bool = True` eklenir. `load_reliability` config değerini okur. `build_result` ek alan `reliability_calibrated: bool`; eski sonuçlarda alan yoksa UI deneysel sayar.
- Sabit TR metni: “Deneysel gösterge; doğruluk garantisi değildir.” EN: “Experimental indicator; not a guarantee of accuracy.” UI özetine eklenir; yeni skor/rozet hesabı icat edilmez.

- [ ] **Başarısız testleri yaz.** `test_placeholder_config_marks_result_experimental`: placeholder true → calibrated false. `test_calibrated_flag_does_not_change_counts`: aynı olaylarda toplam/fazla/eksik aynı. `test_start_accepts_empty_install_hash`: PowerShell child process'te betiğin yalnızca hash okuyan bölümü, boş geçici dosyada exception üretmez; pip/uvicorn başlatılmaz. TR/EN anahtar eşitliği ve yeni metnin varlığını mevcut web testlerine ekle.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_summary.py tests/test_web.py tests/test_start_script.py` → yeni davranış FAIL.
- [ ] **Açıklama ve başlangıç düzeltmesini uygula.** Placeholder'ı sonuca geçir; eski sonuçlarda da deneysel açıklamayı göster. Hash okuması null-safe olsun; başka paket kurulum davranışını değiştirme. README'de 500 MiB karşılığı, kaynak kopyası temizliği, pending-delete davranışı ve yerel çalışma belirtilsin.
- [ ] **Yeşili doğrula.** İlgili testler, iki JS syntax komutu ve ana plandaki tam kontrol → PASS. Windows dışındaki PowerShell testini açık skip et.
- [ ] **Elle akış kaydını hazırla.** Checklist: iki farklı videoda ayrı çizgi ve yön, TR/EN, yenilemede sonuçlar, bir bozuk dosyanın izolasyonu, video oynatma/seek, CSV indirme, tekrar gönderim, yeniden başlatma, kilitli dosyada silme. Gerçek test yapılmadıysa kutuları boş bırak; sunucu başlatma ve gerçek model koşusu ayrı yetki gerektirir. Kalibrasyon flag'ini yalnızca doğrulama raporu sonrası false/true değiştir.
- [ ] **Görev kaydı.** Önerilen commit: `fix: clarify experimental reliability and harden startup`.

## Teslim

A1–A4 sonrasında mevcut G01–G10 işlevleri korunmuş, G06/G12 hata yolları testlenmiş olmalıdır. Gerçek tarayıcı/temiz kurulum testleri checklist ile ayrı raporlanır. Bu alt plan yeni model eğitmez ve değerlendirme doğruluğu iddiasında bulunmaz.
