# Five-class counting scope
User explicitly chose counting bicycles in addition to car/bus/truck/motorcycle, authorizing required code and document changes on 2026-12-07.
Keep existing four class names/order; append bicycle (training id4, COCO id1).
Include bicycle in product totals, directions, summaries, TR/EN charts/reports, reference labels and acceptance.
Alternatives: auxiliary-only bicycle was rejected by user's explicit choice; five counted classes selected.
Preserve historical reports, fixtures and archived specs. Old four_class manifests remain readable but cannot PASS five-class acceptance. New scope five_class, metrics schema3/class list; old class support never inferred from absence.
Pilot quotas remain20train/10val unique objects EACH of5 classes. Full test needs50/class,3groups overall,2groups/class; same accuracy thresholds, five-class macro-F1.
Offline annotation migrates same dataset-id browser state without losing boxes/classes/IDs/exclusions. Four-class completion loses current validity, stores prior review; bicycle review required. Explicit JSON import/export for recovery. Raw manifest source preserved via exclusive backup before package assets/schema update. No source labels overwritten.
Existing product result schemas remain additive; old missing bicycle count is displayed as unavailable, not proven zero. New results enumerate all5 classes.
No training, package installs, weight downloads or model deployment in this change; accuracy remains unverified.
