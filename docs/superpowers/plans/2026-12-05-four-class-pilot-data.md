> Tarihsel dört sınıflı plan. Bisiklet sayımı için güncel plan: 2026-12-07-five-class-counting.md.

# Four-class Fine-tuning Data Preparation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans inline. Track steps with checkboxes.

**Goal:** Produce a camera-separated, auditable pilot annotation batch and a strict YOLO export gate before GPU training.
**Architecture:** Keep product inference untouched. Build development-only data/annotation helpers under eval/ and a local offline annotation page. Export four-class YOLO data only when every included frame is reviewed, fully labelled, group-isolated and meets the approved support thresholds.
**Tech Stack:** Existing Python/OpenCV/PyYAML, standard JSON/CSV/path libraries, browser canvas/JavaScript; no new dependencies.
**Spec:** docs/superpowers/specs/2026-12-05-four-class-finetuning-pilot-design.md

## Global Constraints
- User explicitly approved class policy and requested execution of the described pilot plan; preserve inline execution and do not repeat design approval.
- car=0, bus=1, truck=2, motorcycle=3. UA van/others never map automatically.
- Source frames/XML read-only; data/weights/outputs outside repo; no automatic downloads or package changes.
- Exclude the old 24-object control sequences from training; preserve them as development regression material.
- Same group/source/hash/object cannot cross train and val. Unknown scene groups quarantined, not randomly assigned.
- All visible target objects must be labelled. Unreviewed or ambiguous frames cannot export; unresolved ignored regions cannot silently become background.
- At least 20 unique object IDs/class in training, 10/class in validation, >=2 training groups and a disjoint validation group. Each object appears in at most three selected frames.
- Annotation IDs describe source-sequence identity, not guaranteed globally unique physical vehicles.
- No training until data READY and CUDA available; no silent CPU fallback. No class-voting/product changes or deployment.
- User commits manually; no git branch/add/commit operations.

## Review Focus
1. Missing motorcycle labels or an incomplete frame blocks export (Task 1).
2. Camera, image-content, source and object leakage are detected (Task 1).
3. Negative/NaN/outside-image boxes and image-path traversal fail safely (Task 1).
4. Browser autosave never triggers a JSON download; only explicit export downloads (Task 2).
5. Unchanged draft labels are never marked reviewed or training-ready automatically (Tasks 2-3).

### Task 1: Manifest validator and guarded export
**Files:** create eval/finetune_data.py and tests/test_finetune_data.py.
**Interfaces:** validate_pilot(manifest: dict, base: Path) -> dict with ready/errors/support; export_yolo(manifest: dict, base: Path, output: Path) -> Path refuses unsafe/incomplete data. CLI validate/export reads a JSON manifest.
- [x] RED: fixtures with 20 train/10 val identities per class; missing motorcycle, complete=False, identity not verified and invalid boxes reject.
- [x] RED: same group/source/hash/object across splits, duplicate IDs, repeated object >3 frames and ../ image paths reject.
- [x] RED: export incomplete manifest creates no output; valid export produces normalized xywh and exact class order; existing/source-overlapping output rejected.
- [x] Implement validator and export; run targeted tests and record actual results.

### Task 2: Offline full-frame annotation tool
**Files:** create eval/pilot_annotation.html, eval/pilot_annotation.js; create tests/test_pilot_annotation.py.
**Interfaces:** local page reads manifest.js plus annotation script and relative images. Explicit frame completion sets reviewed/complete only after reviewer, classes, IDs and boxes validate. JSON export emits the manifest used by Task 1.
- [x] RED: Node tests verify class/box/identity checks and invalidation of completion after edits; static tests verify separate autosave/export actions.
- [x] Implement canvas boxes, selecting/editing labels and identity, adding missing objects, delete/exclude frame, reviewer name, local autosave, explicit JSON export.
- [x] Empty class for UA van/others remains unresolved. Repeated physical objects need stable IDs; new IDs require explicit identity confirmation.
- [x] Test and inspect real local page in browser; verify image/boxes load and no auto-download.

### Task 3: Camera split, annotation batch and readiness
**Files:** create eval/finetune_prepare.py, tests/test_finetune_prepare.py; create eval/pilot_camera_groups.json; update readiness/checkpoint documentation.
**Interfaces:** prepare_batch(dataset_root, groups_file, excluded_sequences, output, limit=32) -> manifest path. Uses only official train XML; deterministic sequence round-robin, up to 3 images per annotated object, includes all raw boxes (not only focal truck).
- [x] RED: test-only XML cannot enter batch; unknown groups quarantined; no silent van/others mapping; output draft incomplete and hash checked.
- [x] Review scene/contact evidence; record conservative site groups with review basis and explicit quarantines.
- [x] Prepare first 32 candidate frames using grouped train/val assignment. Preserve counts as raw candidates, never claim class balance before annotation.
- [x] Run validator: a draft must fail readiness and report actual missing supports. Export training remains blocked.
- [x] Full tests/ruff/JS checks and fresh code review; record readiness and concrete next annotation action.

### Task 4: Training after data readiness (conditional, remains pending if labels missing)
- [ ] Revalidate approved reviewed manifest; freeze source/model/data hashes.
- [ ] Verify official CUDA/PyTorch compatibility and 8GB GPU environment before environment changes; do not install or start CPU training while labels missing.
- [ ] Measure baseline on identical val data; run local yolo11s four-class training, max20 epochs, imgsz960, batch2, seed42, workers0, cacheFalse.
- [ ] Compare four-class metrics and counting clips; preserve original model and do not auto-deploy.
- [ ] If required labels/data are absent, leave this task pending with exact readiness report and request only the needed annotation information.

## Execution rulings
The execution request applies to the pilot already explained to the user. No redundant plan-approval pause.
The offline annotation page is a small local data-preparation aid, not a change to the production web application.
A camera split is a development proposal based on inspected source scenes, not proof of independence across real-world vehicle identities.
