# Task report: Kesintili motosiklet izinin çift sayımı (Codex, 2026-11-11)

Goal: MVI_39931'de aynı motosikletin iki kimlikle sayılmasını önle; yakın iki gerçek aracı koru.
Changed: `src/visionflow/crossing_identity.py`: v2 için kesintiden sonra aynı araca yeniden katılma kanıtı; genel eşikler değişmedi.
Changed: `tests/fixtures/mvi39931_motorcycle_overlap.json`, `tests/test_crossing_identity.py`: gerçek iz ve ayrışan iki araç için iki sırada RED→GREEN.
Changed: `tests/test_provenance.py`: algoritma sürümü v2 beklentisi, RED→GREEN.
Changed: `docs/superpowers/specs/2026-11-07-duplicate-crossings-design.md`, `docs/superpowers/plans/2026-11-10-motorcycle-duplicate.md`, `docs/STATUS.md`: karar ve kanıt.
Tests/lint: `.venv\Scripts\python -m pytest -q -p no:cacheprovider --cov=visionflow --cov-fail-under=90 --basetemp $testTemp --tb=short` → 348 passed, 1 skipped, 1 deselected; coverage %91,32.
Tests/lint: `.venv\Scripts\python -m ruff check src tests eval` → All checks passed. `git diff --check` → exit 0.
Real data: Son kodla MVI_39931/960 22→21 olay; 17 XML eşleşmesi korundu; yalnız ikinci motosiklet kimliği 611 çıkarıldı. `%TEMP%/visionflow-recovery-screen-q2ion3ir/MVI_39931-after-reviewed-20261110.json`.
Control: MVI_40243/960 ilk düzeltme kodunda 147→147 olay, 147 XML eşleşmesi korundu; son kod yalnız bastırma koşulunu daralttı.
Review: Bağımsız inceleme ayrışan iki aracın yanlış birleştiği bir örnek buldu; regresyon testi önce 2 failed, düzeltme sonrası 41 hedef test passed ve tam suite yeşil.
Not verified: Yeni kuralın bağımsız videolarda genel yanlış birleştirme oranı; dört sınıflı kabul; diğer motosikletlerin insan etiketi. Ham kutu kurtarma iki bağımsız kaçırmada 0/2, eval içinde kaldı.
Risks/follow-ups: Yeni koşul yalnız gözlenen kesintili çift izi çözdü; eski kaydedilmiş işler kendiliğinden güncellenmez. Yeni davranış için videoyu yeniden analiz et.
Proposed commit message: `fix(counter): suppress interrupted duplicate motorcycle crossing`
Next suggested task: Bağımsız yoğun videolarda yanlış birleştirmeyi ölç; ardından motosiklet sınıfı için ayrı etiketli kabul videosu hazırla.
