# VisionFlow Evaluation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. AGENTS.md roles and Git prohibitions prevail.

**Goal:** Dört sınıfın sayım ve etiketleme başarısını veri sızıntısı olmadan ölçmek, hazır model için kanıtlı başlangıç raporu üretmek.

**Architecture:** Veri adaptörü, olay eşleştirme, metrik hesabı ve deney çalıştırma ayrı modüllerdir. Uygulamanın TrackSource ve sayacı kullanılır; elle doğrulanmış referanslar aynı sayaçtaki hataların ölçümde gizlenmesini engeller.

**Tech Stack:** Python 3.11+, stdlib/dataclasses, mevcut numpy/OpenCV/Ultralytics; pytest fakes. Yeni bağımlılık gerekmiyor.

**Spec:** [Onaylı tasarım](../specs/2026-11-03-visionflow-requirements-architecture-design.md), özellikle §6–§8.1 ve §10.

## Global Constraints

- [Ana planın](2026-11-03-visionflow-implementation.md) tüm kısıtları ve komutları geçerlidir.
- “Aynı kameranın/aynı kaynak videonun klipleri ve benzer ardışık kareler farklı kümelere dağıtılmaz.”
- “Test sonucu sonraki model geliştirmeye yön verirse o test artık geliştirme verisi sayılır ve yeni bağımsız son test gerekir.”
- Sayım hatası ≤0.10, genel P/R ≥0.90, her sınıf P/R ≥0.85, macro-F1 ≥0.90; her sınıfta ≥50 test geçişi, toplam ≥3 kamera grubu, sınıf başına ≥2 grup.
- “UA-DETRAC'ın bütün araçları içeren tanı sayımı için ayrı bir geçer/kalır eşiği koymaz.”
- Gerçek deneyler için dosya erişimi, izinli veriler ve yerel ağırlıklar gerekir; bunların henüz mevcut olduğu varsayılmaz. Hiçbir hızlı test model/veri indirmez.

## Review Focus

1. Aynı kamera veya aynı içerik hash'i iki split'te: manifest reddedilir — B1.
2. NaN/sonsuz/görüntü dışı çizgi veya yok sayılan bölgeyi kesen çizgi: kabul koşusu başlamaz — B1.
3. Yakın zamanda farklı araçlar veya yanlış sınıf: yanlış eşleştirme ve eksik sınıf sahte yüksek skor üretemez — B2–B3.
4. Özel modelin sınıf eşlemesi değişik veya yol kötü niyetli: çıkarım başlamadan reddedilir — B4.
5. Eksik sekans, belirsiz eşleştirme, yetersiz destek veya deney hatası: rapor incomplete, PASS yok — B3/B5.

## Task B1 — Veri manifesti, etiket sözleşmesi ve doğrulama

**Files:** Create `eval/dataset.py`, `docs/data-labeling.md`; Modify `eval/ground_truth.py`, `eval/evaluate.py` (`load_lines`); Create `tests/test_dataset.py`; Modify `tests/test_eval.py`.

**Interfaces:**
- `load_manifest(path: Path) -> DatasetManifest`, `validate_manifest(manifest: DatasetManifest) -> list[str]` in dataset. Loader yapısal hatada ValueError; validator veri/split sorunlarını döndürür.
- `DatasetManifest(schema_version: int, sequences: tuple[SequenceSpec,...], protocol_sha256: str | None)`.
- `SequenceSpec(sequence_id: str, camera_group: str, source_id: str, split: str, scope: str, video_path: Path, annotation_path: Path, video_sha256: str, annotation_sha256: str, fps: float, width: int, height: int, line: Line, conditions: tuple[str,...], permission: str)`; split train/val/test, scope four_class/ua_detrac_diagnostic. Yollar manifestin yanına göre çözümlenir, çıktı/temizlik yolları olarak kullanılmaz.
- `validate_normalized_line(values: list[float]) -> Line` in dataset; tüm değerler finite ve [0,1], dört eleman ve farklı uçlar. API ile aynı kurallar, mevcut eval load_lines bu fonksiyonu kullanır.

- [ ] **Başarısız testleri yaz.** `test_camera_group_cannot_cross_splits`, `test_duplicate_hash_cannot_cross_splits`: iki çakışmalı SequenceSpec → `assert validate_manifest(manifest)`. `test_invalid_lines_rejected`: [0,2,1,2], NaN, inf, aynı uç → `pytest.raises(ValueError)`. `test_diagnostic_classes_not_coerced`: car/bus/van/others gerçek raw_class olarak korunur; van/others otomatik truck/car değildir. `test_ignored_region_blocks_acceptance`: four_class çizgisi ignored region ile kesişir → doğrulama hatası.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_dataset.py tests/test_eval.py` → yeni davranış FAIL.
- [ ] **Manifest/adaptörleri uygula.** Video/etiket hash'lerini ve FPS/dimensions sonluluğunu doğrula. Referansların piksel xyxy, frame 0-based, time=frame/fps sözleşmesini kılavuza yaz; UA XML dönüşümünde num−1 bir kere yapılır. `others`/`van` için ham tip korunur; dört sınıflı kabul için insan tarafından belirlenmiş canonical_class gerekir. Eski class-agnostic CLI tanısal modda çalışmaya devam eder; onun GtCrossing API'si sınıf doğruluğu sanılmaz.
- [ ] **Etiket kılavuzunu yaz.** Tasarım §6.2 sınıfları, ambiguous/ignored durumları, tüm görünür hedefleri kutulama, pilotun %100 ve devamının ≥%10 kontrolü, bütün test geçişlerinin ikinci kişi onayı. Minibüs/van/pickup sınırları örneklerle pilotta sonuçlanmadan geniş etiketleme yok. Onaylı asgari destek ve yaklaşık 60/20/20 grup ayrımı yazılsın; otomatik rastgele kare bölme yapılmasın.
- [ ] **Yeşili doğrula.** İki modül → PASS; mevcut UA-DETRAC sentetik testleri korunur. Gerekçeli yeni invalid-input testleri eski gevşek davranışı değiştirebilir.
- [ ] **Görev kaydı.** Önerilen commit: `feat: validate dataset provenance splits and annotation scope`.

## Task B2 — Uzamsal kanıtlı geçiş eşleştirme

**Files:** Create `eval/events.py`, `eval/matching.py`, `tests/test_event_matching.py`; Modify `eval/ground_truth.py`; Modify `tests/test_eval.py` yalnızca yeni adaptör testleri.

**Interfaces:**
- events: `BoxSample(frame: int, bbox: tuple[float,float,float,float])`; `EvalEvent(event_id: str, track_id: str, frame: int, time_s: float, direction: Direction, cls: VehicleClass | None, raw_class: str, samples: tuple[BoxSample,...])`.
- `load_reference_events(sequence: SequenceSpec) -> list[EvalEvent]`: ek veri JSON `{schema_version:1, events:[...], reviewer, reviewed_at}`; kabul verisinde reviewer zorunlu. UA tanısal olayları kendi adaptöründen gelir, cls bilinmiyorsa None; car uydurulmaz.
- matching: `MatchProtocol(max_time_s: float, min_mean_iou: float, frozen: bool)`; max_time_s=0.6, IoU eşiği (0,1] pilot kararıdır, testte zorunlu frozen.
- `MatchResult(pairs: dict[str,str], unresolved: tuple[str,...])`; `match_crossings(pred: list[EvalEvent], gt: list[EvalEvent], protocol: MatchProtocol, adjudicated: dict[str,str] | None = None, *, confirmed_unmatched: tuple[str,...] = ()) -> MatchResult`. Olay id'leri `pred:`/`gt:` önekiyle iki tarafta benzersizdir; çelişkili matched/unmatched kararı ValueError üretir.
- `adjudicated`: çalışma/video hash'leriyle ilişkilendirilmiş insan kararı; aynı gt iki tahmine atanamaz. Eşleştirme sınıf bilgisine göre seçilmez.

- [ ] **Başarısız testleri yaz.** `test_same_time_different_positions_not_matched`: aynı yön/zaman ama ortak karelerde IoU=0 → `assert result.pairs == {}`. `test_wrong_class_still_matches_same_vehicle`: aynı iz car/truck → bir eşleşme; sınıf hatası B3'e gider. `test_ambiguous_pair_requires_adjudication`: iki adaylı grafik → `assert result.unresolved`; rastgele bağlama yok. `test_one_gt_cannot_match_twice`: duplicate adjudication → ValueError. `test_time_boundary_is_seconds`: 10 ve 25 FPS'de 0.6 saniye dahil, 0.6001 hariç; kare sayısı sabitlenmez.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_event_matching.py` → FAIL.
- [ ] **Eşleştirmeyi uygula.** Aynı yönde, zaman toleransı içinde adayları kur. ±0.6 saniyelik geçiş çevresindeki ortak frame kutularında ortalama IoU kullan; ortak örnek yoksa geometrik kanıt yoktur. İki tarafta da tek adayı olan kenarları deterministik çöz; kalan çok adaylı/kanıtsız olayları unresolved olarak çıkar, otomatik TP yapma. İnsan incelemesiyle çözülen eşleşme/nonmatch kararları protokol ve koşu hash'ine bağlanır. Son kararda çözülemeyen olay varken kabul incomplete olur. Açık nonmatch kararını adjudication dosyasında ayrı `confirmed_unmatched` id listesiyle kaydet; böylece unresolved temizlenebilir.
- [ ] **Referans bağımsızlığını doğrula.** `test_manual_reference_disagrees_with_bad_counter`: bilerek hatalı fake olay üreten sayaçtan bağımsız elle tanımlanmış referansta eksik/fazla olay yakalanır. Gerçek referansları sistem çıktılarından üretme.
- [ ] **Yeşili doğrula.** matching + eval testleri → PASS. Pilot gerçek video yalnızca yetki ve veri hazırken; min_mean_iou'nun somut değeri insan eşleştirmesine karşı pilot raporunda seçilir ve protokol hash'i dondurulur.
- [ ] **Görev kaydı.** Önerilen commit: `feat: evaluate crossings with spatial evidence and adjudication`.

## Task B3 — Sınıf metrikleri ve açık kabul kararı

**Files:** Create `eval/metrics.py`, `tests/test_eval_metrics.py`; Modify `eval/evaluate.py`; Create `docs/evaluation-protocol.md`.

**Interfaces:**
- `score_events(pred: list[EvalEvent], gt: list[EvalEvent], matches: MatchResult) -> dict[str, object]` in metrics. Çıktı: support, system_count, tp/fp/fn, precision/recall/f1, by_class (dört sabit sınıf), confusion (4×4), missed_by_class, extra_by_class, unresolved_count. Oranlar tanımsızsa None/JSON null.
- `acceptance_report(sequence_scores: list[dict[str,object]], manifest: DatasetManifest, *, failed_sequences: list[str], expected_sequences: list[str]) -> dict[str,object]`: `status` PASS/FAIL/INCOMPLETE/DIAGNOSTIC ve gerekçe listesi; macro_f1, pooled_count_error, group/class supports.
- four_class için sınıfsız referans reddedilir; ua_detrac_diagnostic asla PASS/FAIL ürün kabulü döndürmez. Eski CLI metriklerinin anlamı değiştirilirse rapor schema_version=2 ile açıkça ayrılır.

- [ ] **Başarısız testleri yaz.** `test_wrong_class_counts_fp_and_fn`: doğru eşleşmiş gerçek motorcycle/tahmin car → `assert by_class['car']['fp']==1`, `assert by_class['motorcycle']['fn']==1`, confusion[motorcycle][car]=1. `test_miss_and_extra_do_not_cancel`: toplamlar eşit ama bir FP/bir FN → count_error=0, precision/recall<1. `test_abs_errors_are_pooled`: GT 10/10, tahmin 12/8 → pooled_count_error=0.2. `test_empty_class_is_not_perfect`: support=0 → recall=None ve kabul INCOMPLETE. `test_failed_or_missing_sequence_blocks_pass`: başarısız/raporda olmayan beklenen id → INCOMPLETE.
- [ ] **Eşik testlerini yaz.** `test_acceptance_boundaries`: yeterli dört sınıf ve gruplarda error=.10, genel P/R=.90, sınıf P/R=.85, macro-F1=.90 → PASS; tek eşiğin 0.0001 yanlış tarafı → FAIL. `test_support_gate`: bir sınıfta 49 olay veya tek kamera grubu → INCOMPLETE; her sınıf 50, toplam3grup ve sınıfbaşına2grup sağlandığında metrik hesabına geç. `test_ua_scope_is_diagnostic`: mükemmel metrik olsa da status DIAGNOSTIC.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_eval_metrics.py` → FAIL.
- [ ] **Metrikleri uygula.** B2 eşleştirmesinde yanlış sınıfı iki hata olarak say; eşleşmeyenler FP/FN. Dört sınıfı macro'dan çıkarma. Kabul eksikliği gerçek metrik FAIL'den ayrılır. Küme count_error = sum(abs(pred_i−gt_i))/sum(gt_i); tüm GT sıfırsa None, fazla adet ayrıca yazılır. Kalabalık örnekte unresolved kabulü engeller. Sınıflandırma accuracy on matches yalnızca ikincil tanı olabilir. Mevcut missed-flag hit rate ve flag precision sürüm etiketiyle tanısal tutulur; bunlar güven aralığı kalibrasyonu veya dört sınıf kabul kanıtı sayılmaz.
- [ ] **Protokolü belgele ve yeşili doğrula.** Görevdeki denklemler, boş durumlar, UA ayrımı, insan kararının izlenebilirliği ve başarısız sekanslar docs/evaluation-protocol.md içinde; metrics/matching/eval testleri → PASS.
- [ ] **Görev kaydı.** Önerilen commit: `feat: report class-aware crossing metrics and acceptance gates`.

## Task B4 — Yerel model kaydı ve sınıf eşlemesi

**Files:** Create `src/visionflow/model_registry.py`, `tests/test_model_registry.py`; Modify `tracking.py`, `api.py`, `web/app.js`, `tests/test_tracking.py`, `tests/test_api.py`; Add i18n keys if needed in `web/i18n.js`.

**Interfaces:**
- `ModelSpec(model_id: str, weights: Path, sha256: str, class_map: dict[int,VehicleClass], names: dict[int,str])`; `load_registry(path: Path) -> dict[str,ModelSpec]`; `resolve_model(model_id: str, registry: dict[str,ModelSpec]) -> ModelSpec`; `validate_names(spec: ModelSpec, actual: dict[int,str]) -> None`.
- Registry yolu veri kökü/models/registry.json; yalnızca yerel yönetici/CLI hazırlığıyla yazılır. API GET `/api/models` yalnızca id/görünen isim/sınıflar döndürür, dosya yolu döndürmez. POST mevcut model_name alanı registry id'sidir; yolo11n.pt/s.pt/m.pt eski id'leri korunur.
- TrackSource.frames mevcut imzası korunur. `UltralyticsTrackSource` kendi registry'si üzerinden model_name çözer, gerçek result class id'lerini ModelSpec.class_map ile dönüştürür. Kayıt/missing ağırlık net hata verir; otomatik indirme yok.

- [ ] **Başarısız testleri yaz.** `test_custom_four_class_mapping`: custom map {0:car,1:bus,2:truck,3:motorcycle} fake YOLO sonuçlarında 2 → truck, 3 → motorcycle; COCO 2 → car ayrı testte korunur. `test_hash_or_names_mismatch_rejected`: yanlış checksum/actual names → ValueError, model.track çağrısı yok. `test_api_rejects_unknown_model_or_path`: dosya yolu veya bilinmeyen id → 400. `test_api_lists_only_registered_models`: izinli liste; path/sha gibi özel bilgi UI için gerekmedikçe döndürülmez.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_model_registry.py tests/test_tracking.py tests/test_api.py` → yeni testler FAIL.
- [ ] **Kaydı entegre et.** Registry'de dört hedef sınıfın her biri eşlenmeli; COCO'nun diğer sınıfları filtrelenir. Aynı hedefe çok id eşleme gerekiyorsa açık kayıt gerekir, örtülü eşleme yok. Model names/weights hash çıkarımdan önce doğrulanır. FakeSource registry'ye bağımlı yapılmaz; unit testler küçük sahte dosyaları kullanır. UI model seçeneklerini API'den alır; kullanıcı seçimini sistem varsayılanı ezmez. Ağırlık hazırlığı ayrıca izinli adım olarak README'ye yazılır.
- [ ] **Yeşili doğrula.** İlgili testler + node syntax → PASS; API çözünürlük/güven/model izin kontrolleri korunur.
- [ ] **Görev kaydı.** Önerilen commit: `feat: resolve approved local models with explicit class maps`.

## Task B5 — Deney kaydı, kaynak ölçümü ve CLI entegrasyonu

**Files:** Create `src/visionflow/provenance.py`, `eval/experiments.py`, `eval/detection.py`, `tests/test_provenance.py`, `tests/test_experiments.py`; Modify `pipeline.py`, `jobs.py`, `export.py`, `eval/evaluate.py`, `tests/test_pipeline.py`, `tests/test_jobs.py`, `tests/test_export.py`.

**Interfaces:**
- `RunMetadata` typed dataclass in provenance: schema_version=2, run_id, video_sha256, annotation_sha256 nullable, line_sha256, model_id, weights_sha256, class_map, confidence, imgsz, tracker_config, counter_config, flag_config, reliability_config, versions, device, seed nullable. Config/version/device alanları JSON-serializable dict. `build_metadata(video_path: Path, line: Line, options: ProcessOptions, model: ModelSpec, *, annotation_path: Path | None = None, seed: int | None = None) -> RunMetadata`.
- experiments: `run_experiment(sequence: SequenceSpec, options: ProcessOptions, model: ModelSpec, protocol: MatchProtocol, output_root: Path, *, repeats: int = 3) -> dict[str,object]`; alt süreç başına bir tekrar, iz/olay JSONL, metadata JSON, metrics JSON ve summary CSV üretir. Runner API işleriyle aynı anda benchmark yapılmaz.
- detection: `evaluate_detection(model: ModelSpec, dataset_yaml: Path, output_dir: Path, *, imgsz: int) -> dict[str,object]`; sadece tamamen etiketli ayrılmış kareler. YOLO.val wrapper, class mapping doğrulanır; çıktı dört hedef sınıfın AP50/AP50–95 ve macro mAP değerleri, yok sınıfta None. NMS/tracking sonrasındaki kutulardan dedektör AP'si hesaplanmaz.
- CLI `python -m eval.evaluate --manifest PATH --protocol PATH --out-dir DIR --models ID... --imgsz 640 --repeats 3 --split val`; eski --images/--annotations yolu diagnostic olarak korunur. Test split protokol/manifest frozen olmadan reddedilir; output_dir kaynak veriyi örtemez.

- [ ] **Başarısız testleri yaz.** `test_confidence_and_mapping_change_metadata`: confidence .1/.9 ve class_map değişimi JSON'da fark yaratır. `test_config_hashes_are_stable`: sıralama farkı aynı canonical JSON hash'i. `test_batch_failure_is_visible`: bir sekans hata, diğeri başarılı → iki kayıt ve incomplete. `test_three_repeats_report_median`: süreler 3/1/2 → medyan2; olayları farklıysa nondeterministic=true. `test_source_outputs_cannot_overlap`: out_dir kaynak verinin içinde/aynı → ValueError. `test_detection_eval_uses_model_class_ids`: COCO/custom fake val çıktıları dört canonical sınıfa doğru çevrilir.
- [ ] **Kırmızıyı doğrula.** `.venv\Scripts\python -m pytest -q tests/test_provenance.py tests/test_experiments.py` → FAIL.
- [ ] **Kayıt ve ölçümü uygula.** Hash'leri kaynak silinmeden al. result.json'a metadata ekle, eski üst düzey alanları koru; CSV özetine confidence/imgsz/model özeti ekle, uzun config için JSON sidecar kullan. Değerlendirme tüm ayarları saklar. Model yükleme/kare işleme/kodlama/uçtan uca süreleri ayrı ölç; mevcut processing_fps'yi toplam süre diye sunma. Windows process peak RAM için stdlib ctypes GetProcessMemoryInfo, POSIX için resource; CUDA VRAM için lazy torch ölçümü, CPU için null. Bir tekrar ayrı process olduğu için önceki koşunun peak değeri bulaşmaz. Platform desteklemiyorsa kaynak ölçümü unavailable ve nedeni; uydurma sıfır yok. RAM/VRAM unit testinde reader fonksiyonunu fake et.
- [ ] **İz kanıtını bağla.** process_video on_frame callback'iyle geçiş yakınındaki kutu örneklerini B2 EvalEvent'e aktar; uzun videoda tam kare görüntülerini biriktirme. JSONL akışı modele bağlı ham takip kanıtını disk üzerinde tutar. Olay/etiket/iz dosyası hash'leri adjudication'a bağlanır; farklı model koşusunun eşleştirmesi tekrar kullanılmaz.
- [ ] **Yeşili doğrula.** İlgili yeni ve mevcut pipeline/jobs/export testleri → PASS. `--help` yeni/legacy seçenekleri gösterir; fake deneyde üç tekrar ve bir başarısız sekans raporu beklenen şemayı üretir. Ultralytics gerçek import/model/val yolu slow/manuel doğrulamaya bırakılır.
- [ ] **Görev kaydı.** Önerilen commit: `feat: persist reproducible experiments and end-to-end performance`.

## Task B6 — Pilot, başlangıç ölçümü ve kanıtlı karar

**Files:** Create `docs/validation/data-pilot.md`, `docs/validation/baseline.md`; Update `docs/data-labeling.md`, `docs/evaluation-protocol.md`, `README.md`; gerçek manifest/etiket/iz/rapor dosyaları seçilmiş repo dışı veri ve deney köklerinde.

**Interfaces:** Consumes B1–B5. Produces dış deney kökünde `baseline.json` (aday bazında val skorları, performans, metadata yolları) ve `error-analysis.json` (detection/classification/tracking/counting kategorileri, örnek run/event id'leri); ana plan C bu çıktıları okur.

- [ ] **Veri kabulünü gerçekleştir.** Kullanıcıdan erişilebilir yerel veri kökünü, kullanım izinlerini ve etiketleme yapılacak videoları al. İzinli veri hazır değilse bu görevi bekliyor bırak; önceki yazılım görevleri tamamlanabilir. Otomatik veri/model indirme yok. Kamera gruplarını ayır, 60/20/20 hedefini grup sızıntısından sonra gözet. Resmi test etiketi yoksa ayrılmış UA train bölümünü açıkça özel holdout diye adlandır.
- [ ] **Pilotu etiketle ve doğrula.** Kılavuza göre küçük kesintisiz klipler; ikinci kişi tüm pilotu kontrol eder. Ambiguous van/pickup/minibüs örneklerinin canonical/ignored kararını kılavuza ekle. Gerçek XML kutu/num/ignored şemasını bir sekansla doğrula. İnsan olay eşleştirmesine göre min_mean_iou seç, 0.6 saniye sınırını koru; sonuçları protocol.json'a yaz, freeze ve hash al. Test çizgisini model sonuçlarına bakmadan belirle.
- [ ] **Veri kabul komutunu çalıştır.** B1 validator listesinin boş olması, dosya hash'leri ve izinler beklenen kontrol. Testte ≥50 geçiş/sınıf, toplam≥3grup, sınıfbaşına≥2grup yoksa veri toplama sürer; destek kapısı bypass edilmez. Test etiketleri model ayarlayan kişiye açılmaz.
- [ ] **Başlangıç koşularını çalıştır.** Önce hazır n/s, imgsz640/960, confidence=.25, aynı ByteTrack ve sayaç ayarları; üç tekrar. Gerekirse m/1280 yalnızca val kararına göre eklenir. Aynı deneyde tek faktör değiştir; config/protokol/cihaz sabit tutulur. Gerçek inference yalnızca açık çalışma yetkisi ve yerel ağırlıkla yapılır.
- [ ] **Kare ve olay sonuçlarını ayrı incele.** Tam etiketli ayrılmış karelerde B5 detection AP; kesintisiz klipte B2/B3 sınıf duyarlı geçiş metrikleri. Kimlik kopması ve görünmez araç gibi örnekleri video/olay kanıtıyla hata kategorisine ayır. Baseline burada val sonucudur; son test C'de açılır.
- [ ] **Şüphe göstergesini kontrol et.** Flag precision ve missed-flag davranışını val üzerinde insan incelemesiyle karşılaştır; support sayısını yaz. Üç rozeti anlamlı ayıracak veri yoksa placeholder/deneysel durumu korunur. Varsa seçilen eşikler ve kalibrasyon örnekleri rapora alınır; testte eşik ayarı yok.
- [ ] **Uzun video profilini çıkar.** Desteklenecek en uzun/büyük örneği kademeli çalıştır, tepe bellek ve başarısızlıkları raporla. Desteklenen süre/çözünürlük aralığını yalnızca ölçülen koşullarla README'ye yaz; 500 MiB limitinden süre/RAM tahmin etme.
- [ ] **Son kontrol ve görev kaydı.** Ana plan tam test/lint komutları geçsin; gerçek deneyin ham raporları ve hash'leri baseline.md'den izlenebilsin. Sonraki adım C: hazır model yeterli mi, fine-tuning mi, önce takip/sayım düzeltmesi mi? Eğitim başarısını şimdiden iddia etme. Önerilen commit: `docs: record validated baseline and error analysis`.

## Teslim

B1–B5 çevrimdışı sahte veriyle tamamlanabilir. B6 kullanıcı verisi/etiketleme ve donanım ölçümü gerektirir; bu bağımlılık kodun hazır olmasıyla kapanmaz. Test kümesi B6'da model seçimine açılmaz. Eğitim planı ancak ana plan C'nin karar kapısında yazılır; uygulama arayüzüne eğitim eklenmez.
