# Raw Recovery Evaluation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Build an offline `eval/` tool that proposes observed raw-box recoveries, records why each proposal passed or failed, and compares proposed events with UA-DETRAC references without changing product counts.

**Architecture:** `eval/recovery.py` owns pure candidate selection and raw-box association. `eval/recovery_probe.py` runs the existing pipeline on a local video, asks an eval-only `TrackSource` subclass for raw detections in short candidate windows, and writes a JSON report. Reference matching uses the existing `EvalEvent` and `match_crossings` path.

**Tech Stack:** Python 3.11+, OpenCV, local Ultralytics/YOLO11, pytest, Ruff.

**Spec:** `docs/superpowers/specs/2026-11-07-raw-crossing-recovery-design.md`.

## Global Constraints

- `src/`, `web/`, API and persisted product results remain unchanged. No downloads or network calls.
- User commits and pushes manually; no git staging, commit, branch, stash, or reset.
- Standard tests use fakes, no model weights or long videos; real model runs stay explicit diagnostics.
- A proposal needs two observed post-line raw boxes in distinct frames. Motion prediction alone never creates a proposal.

## Review Focus

- A partial high-score car box must lose to a geometrically matching low-score full box: Task 1 test.
- No proposal when all boxes remain inside the 2 px deadband or on the original side: Task 1 test.
- Multiple matching boxes in one frame are ambiguous: Task 1 test.
- A box already belonging to a counted track cannot add a duplicate proposal: Task 2 test.
- Empty candidate set must skip raw inference and still write baseline metrics: Task 2 test.

---

### Task 1: Pure candidate and raw-box decision

**Files:** Create `eval/recovery.py`; create `tests/test_recovery.py`.

**Interfaces:** `RawBox(frame:int, cls:VehicleClass, confidence:float, bbox:tuple[float,float,float,float])`; `Candidate(track_id:int, last:Detection, dx:float, dy:float, direction:Direction)`; `RecoveryDecision(candidate, status:str, matched:tuple[RawBox,...], rejected:tuple[dict,...])`; `select_candidates(tracks:dict[int,list[Detection]], flags:list[Flag], line:Line) -> list[Candidate]`; `assess_candidate(candidate:Candidate, raw:list[RawBox], line:Line, tracked:dict[int,list[Detection]], counted_ids:set[int]) -> RecoveryDecision`.

- [x] Write tests for real 145-like trajectory, partial box rejection, deadband, reversed side, class mismatch, ambiguous same-frame boxes, and counted-track overlap.
- [x] Run `pytest tests/test_recovery.py -q` and observe failure from missing interfaces.
- [x] Implement frozen thresholds from spec: 25 px candidate, 2-frame projection, 8-frame raw window, confidence >=0.05 provided by source, dimensions 0.75–1.5, x `max(12, 0.3*width)`, y `max(8, 0.2*height)`, 2 distinct post-line frames. Keep a reject reason per raw box and candidate.
- [x] Run focused tests and Ruff; expect green.

### Task 2: Repeatable runner and CLI

**Files:** Create `eval/recovery_probe.py`; extend `tests/test_recovery.py` with runner/CLI tests.

**Interfaces:** `RawBoxSource.raw_boxes(video_path:Path, frames:range, model_name:str, imgsz:int) -> list[RawBox]`; `run_probe(video_path:Path, xml_path:Path, line:Line, options:ProcessOptions, track_source:TrackSource, raw_source:RawBoxSource) -> dict`; CLI `python -m eval.recovery_probe --video ... --xml ... --line x1 y1 x2 y2 --out ... [--model yolo11n.pt] [--imgsz 960] [--confidence .25]`.

- [x] Write tests using a tiny fake video and fake track/raw sources: baseline unchanged, confirmed proposal matched to GT, duplicate/ambiguous proposal withheld, no-candidate skips raw source, invalid CLI line fails before inference.
- [x] Observe RED from missing runner/CLI.
- [x] Implement eval-only raw adapter as `UltralyticsTrackSource` subclass; resolve and validate local model weights/names, read only requested frames, run `predict` with same class map and `agnostic_nms=True` at conf 0.05. Runner captures tracks, uses `process_video`, `load_reference_events`, and `match_crossings`; JSON includes parameters, hashes, candidate audit, baseline/proposed match counts and unresolved IDs. Never send proposals to production `LineCounter`.
- [x] Run focused tests, CLI `--help`, Ruff; expect green.

### Task 3: Real diagnostic and completion

**Files:** Update `docs/STATUS.md`, overwrite `docs/reports/LATEST.md` once task completes.

- [x] Run the tool on cached MVI_40204/960 with its frozen line and local weights; observe candidate 1074/GT145, baseline 76 vs 77. Run one untouched sequence with frozen line; record exact output and limits.
- [x] Run full `.venv\Scripts\python -m pytest -q --cov=visionflow --cov-fail-under=90 --basetemp $testTemp --tb=short`, Ruff, `git diff --check`; record real results.
- [x] Update task report and STATUS with verified findings and unresolved independent-positive gate. No commit.
