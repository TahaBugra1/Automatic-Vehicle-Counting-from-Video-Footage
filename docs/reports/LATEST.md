# Task report: Deney kaydı ve inceleme düzeltmeleri (Codex, 2026-11-03)
Goal: Dört sınıflı deneyleri izlenebilir, tekrarlanabilir ve güvenli bir veri yoluyla çalıştırılabilir kıl.
Changed: `provenance.py`, `eval/experiments.py`, `eval/detection.py`, `eval/evaluate.py` deney kimliği, ayrı tekrar, olay/iz kanıtı, AP ve manifest CLI; `pipeline.py`, `jobs.py`, `export.py` süre/ayar kaydı; `api.py`, `model_registry.py` eksik ağırlığı işten önce reddetme; `README.md`, `docs/evaluation-protocol.md`, ilgili testler. Bağımsız incelemedeki yol taşması, yanlış AP sınıf kimliği ve geçiş sonrası kutu eksikleri giderildi.
Tests/lint: `pytest -q --cov=visionflow --cov-fail-under=90 --basetemp <temp>` → 283 passed, 1 skipped, 1 deselected, coverage 94%; `ruff check src tests eval` → All checks passed; iki `node --check` ve `git diff --check` exit 0; Windows tepe RAM çağrısı 42594304 bayt döndürdü.
Not verified: gerçek Ultralytics/UA-DETRAC koşusu, ikinci kişi etiket kontrolü, tarayıcı ve temiz Windows kurulum akışı.
Risks/follow-ups: Deney video kodlamaz (`encoding_s=null`); uygulama işi kodlama süresini ayrı tutar. B6 için UA-DETRAC'ı proje dizinine değil yerel depo dışı klasöre indirip yolunu/izin bilgisini paylaşın; motosikletli bağımsız dört sınıf referansı da gerekir. Gerçek baseline yok.
Proposed commit message: feat: persist verified local-model experiments and evidence
Next suggested task: Veri depo dışında hazır olunca B6 pilotunu ve başlangıç ölçümünü çalıştır.
