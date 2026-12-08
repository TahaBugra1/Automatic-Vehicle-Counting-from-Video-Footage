# Reporting Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Add a self-contained downloadable HTML report, per-minute class distribution, and a clearly labelled track-count versus crossing-count comparison.
**Architecture:** Extend existing result metadata without changing counting or class selection. Generate HTML on request from completed job JSON and crossing CSV, keeping the four-file completion contract intact. Extend the current plain-JavaScript result card and TR/EN strings.
**Tech Stack:** Existing Python/FastAPI, standard-library HTML/CSV handling, inline SVG, plain JavaScript; no new dependencies.
**Spec:** docs/superpowers/specs/2026-12-04-reporting-integration-design.md

## Global Constraints

- Approved scope: reporting and presentation only. No model, tracking, crossing, confidence or class-vote behavior changes.
- Preserve existing four output files and completion hashes; generate report responses on demand.
- Missing legacy track counts mean unavailable, never zero. Legacy report tables use the existing UTF-8-BOM crossing CSV.
- Track count means distinct observed track IDs, not distinct physical vehicles. Count all observed IDs, including known alias IDs; explain this definition.
- TR/EN support, local/offline report assets, escaped dynamic HTML, validated job IDs and completed-job access.
- Keep user edits and existing reports; no external code/template copying and no dependency changes.
- User commits manually. No git add/commit/push, branch changes or worktree creation: AGENTS.md forbids agent-managed branches.
- Existing inline execution method remains selected. Planning is complete before production edits.
- After implementation, return to the classification checkpoint in docs/reports/2026-12-04-classification-checkpoint.json.

## Review Focus

1. Zero-event videos need a useful empty report and zero class bins (Tasks 1-2).
2. Time exactly 60 seconds belongs to minute 1; missed flags are excluded from counted-class totals (Tasks 1-2).
3. An old completed result lacks new fields: report works, track count shows unavailable (Tasks 2-3).
4. A filename or flag containing HTML must render as text; download must retain job validation and completion gates (Task 2).
5. A deleted/corrupt job and a language switch must not produce stale totals or bypass completion checks (Tasks 2-3).

### Task 1: Track-count and class-timeline metadata
**Files:** Modify src/visionflow/pipeline.py, src/visionflow/jobs.py; create src/visionflow/reporting.py; extend tests/test_pipeline.py and tests/test_jobs.py; create tests/test_reporting.py.
**Interfaces:** Add VideoResult.track_count: int | None = None as a trailing default. Add class_timeline(events, duration_s) -> list[dict] in reporting.py. Each bin is {"minute": int, "car": int, "bus": int, "truck": int, "motorcycle": int}. build_result adds track_count and class_timeline.
- [x] RED: test_distinct_observed_tracks_include_uncounted_ids: fake source sees IDs 1 and 2, only 1 crosses; track_count is 2 and total_count remains 1.
- [x] RED: test_class_timeline_minute_boundary_and_empty: events at 59.99 and 60.0 produce separate bins; empty 61-second result has two all-zero bins; all class-bin totals equal counted-event totals.
- [x] Run targeted tests with .venv/Scripts/python.exe -m pytest -q tests/test_reporting.py tests/test_pipeline.py tests/test_jobs.py -p no:cacheprovider --basetemp <unique TEMP path>; observe new assertions fail.
- [x] Implement the additive metrics: collect IDs during frame iteration; class bins use events after existing class aggregation. Mirror summary duration/bin conventions.
- [x] Run targeted tests; record exact results. No git commit; mark task complete in execution ledger.

### Task 2: Safe offline HTML report and download endpoint
**Files:** Modify src/visionflow/reporting.py and src/visionflow/api.py; extend tests/test_reporting.py and tests/test_api.py.
**Interfaces:** read_crossing_rows(path: Path) -> list[dict[str, str]] reads CSV_ENCODING and CSV_COLUMNS, retaining only CROSSING rows. render_html_report(result: dict, crossings: list[dict[str, str]], lang: str) -> str returns a complete offline HTML document. GET /api/jobs/{job_id}/report?lang=tr|en returns an attachment named with safe_stem(video_name) + "_report.html".
- [x] RED: test_report_escapes_dynamic_values: "<script>" in names/flag details cannot appear as executable markup; unknown legacy metrics display unavailable.
- [x] RED: test_report_empty_legacy_and_missed_rows: empty results render, legacy result reconstructs class bins from counted CSV rows, MISSED rows are not counted. Show metadata, normalized line, direction/class totals, time charts, suspicion notice, flag table and all crossing rows.
- [x] RED: API tests test_report_requires_completed_job and test_report_tr_en_download cover invalid ID, running/deleted job, missing/corrupt outputs, content type/disposition, local assets and both languages; mirror existing error semantics.
- [x] Run those tests and observe failures; implement through existing finished_job and result-loading gates. Generate inline SVG charts and print CSS with no scripts/CDNs or extra persistent output files.
- [x] Keep existing experimental reliability explanation; do not describe track IDs as physical-vehicle counts. Cross-check class/time totals against result JSON, surface inconsistent data rather than inventing results.
- [x] Run targeted tests plus tests/test_job_storage.py; record results and preserve four-file completion contract.

### Task 3: Results-card presentation and localization
**Files:** Modify web/app.js and web/i18n.js; extend tests/test_web.py; modify styling only if needed for existing layout conventions.
**Interfaces:** Existing appendResult receives optional result.track_count and result.class_timeline. Add a per-minute four-class SVG chart and report download action with current language; keep current direction chart and result.total_count semantics.
- [x] RED: test_web_report_link_and_track_metrics checks report action, both locale key sets, unavailable fallback and explicit track-ID wording.
- [x] RED: test_web_class_chart_handles_missing_bins checks compatibility with missing old-result fields and zero data; keep new rendering through textContent/DOM nodes.
- [x] Run web tests and observe failures; implement using current SVG/legend helpers, no remote libraries.
- [x] Verify TR/EN link changes, small-screen layout, empty/legacy/new results and that video playback and existing downloads still work.
- [x] Run tests/test_web.py and node --check on web/app.js and web/i18n.js; record exact results.

### Task 4: Integration verification and handoff
**Files:** Update README.md, docs/STATUS.md and docs/reports/LATEST.md only after implementation is verified; preserve unrelated content and user document changes.
**Interfaces:** No new production API. Report verification evidence and outstanding classification work.
- [x] Run full suite using project .venv, -p no:cacheprovider, unique TEMP basetemp, coverage gate >=90%; run ruff check src tests eval and git diff --check.
- [x] Download a real/synthetic completed-job HTML report and inspect it in a browser, including print layout, offline charts, TR/EN, escaping, new/legacy cases and total consistency. UI visual checks require the computer-use skill.
- [x] Review the feature against the approved spec; use requesting-code-review/executing-plans review workflow if applicable. Fix blocking findings with failing tests before changes.
- [x] Record verified results, limitations and resume point. Explicitly retain the current class-selection rule and the failed quality-vote experiment.
- [x] Provide changed files, actual verification results and a proposed commit message. User performs commits.

## Self-review and execution handoff

- All three approved additions and backward compatibility map to Tasks 1-3.
- Security, legacy, empty and boundary conditions are assigned explicit tests.
- Completion storage stays unchanged; no report file is added to OUTPUTS.
- Crossings remain the only source for count/class charts; raw tracks are displayed separately.
- Fine-tuning is neither started nor claimed necessary by this integration.
- Before implementation: user reviews this plan, per writing-plans execution handoff. Preserve inline execution; do not ask to select an approach again.

