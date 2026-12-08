"""Sequential job queue: one worker thread processes videos in submit (FIFO) order.

Per job, everything lives in `output_root/<job_id>/`:
- `job.json`      small status record (status, error, video_name, line, created), written at
                  every status change so a new runner can list old jobs;
- `result.json`   the fixed result schema read by the API and UI;
- `annotated.mp4`, `crossings.csv` and `summary.csv`.
The source video is deleted after processing, on success and on error (and, best effort, when a
job interrupted by a crash or shutdown is found on start-up), together with its upload folder
once that is empty.
"""

import dataclasses
import json
import os
import queue
import re
import shutil
import stat
import threading
import time
import unicodedata
import uuid
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from .export import AnnotatedWriter, write_csv, write_summary_csv
from .geometry import Line
from .job_storage import mark_deleting, resume_deletions, valid_completion, write_completion
from .models import CrossingEvent, Direction, VehicleClass
from .paths import remove_empty_upload_folder, resolve_within
from .pipeline import ProcessOptions, VideoResult, process_video
from .provenance import build_metadata
from .reporting import class_timeline
from .summary import format_total
from .tracking import FrameResult, TrackSource, probe_video

MAX_STEM = 80
MAX_ERROR = 200
PROGRESS_INTERVAL_S = 0.5
PROGRESS_STEP = 0.01
SHUTDOWN_TIMEOUT_S = 10.0
DELETE_ATTEMPTS = 4
DELETE_DELAY_S = 0.2
JOB_FILE = "job.json"
RESULT_FILE = "result.json"
VIDEO_FILE = "annotated.mp4"
CSV_FILE = "crossings.csv"
SUMMARY_FILE = "summary.csv"
INTERRUPTED = "interrupted"
# Phases of a RUNNING job, shown next to the progress bar.
PHASE_LOADING = "loading"  # local model start-up
PHASE_PROCESSING = "processing"  # frames are being tracked and counted
PHASE_ENCODING = "encoding"  # the annotated video is being transcoded

_JOB_ID = re.compile(r"[0-9a-f]{32}")
_UNSAFE = re.compile(r"[^A-Za-z0-9_-]+")
# Letters that NFKD does not reduce to ASCII; the rest (ç, ğ, ö, ş, ü, İ) decompose.
_TRANSLIT = str.maketrans({"ı": "i", "İ": "I"})


def safe_stem(name: str) -> str:
    """File-system-safe stem: only [A-Za-z0-9_-], at most 80 chars, `video` if nothing is left.

    Directory parts (`/`, `\\`) and the extension are dropped; Turkish letters are
    transliterated to ASCII (ç→c, ğ→g, ı→i, İ→I, ö→o, ş→s, ü→u), other non-ASCII letters
    are dropped, and runs of other characters become a single `_`.
    """
    base = re.split(r"[\\/]", name)[-1].strip()
    stem, dot, _ext = base.rpartition(".")
    if not dot or not stem.strip("."):
        stem = base
    ascii_stem = (
        unicodedata.normalize("NFKD", stem.translate(_TRANSLIT))
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    cleaned = _UNSAFE.sub("_", ascii_stem).strip("_-")
    result = cleaned[:MAX_STEM].strip("_-") or "video"
    if result.upper() in {"CON", "PRN", "AUX", "NUL"} or re.fullmatch(
        r"(?:COM|LPT)[1-9]", result, re.IGNORECASE
    ):
        result = "video_" + result
    return result


class JobStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    DONE = "DONE"
    ERROR = "ERROR"


@dataclass(slots=True)
class VideoJob:
    job_id: str
    video_name: str
    line: Line
    status: JobStatus
    progress: float
    error: str | None
    phase: str | None = None  # one of the PHASE_* values while RUNNING, else None


@dataclass(slots=True)
class _Entry:
    job: VideoJob
    created: float
    video_path: Path | None = None
    options: ProcessOptions | None = None
    last_progress_at: float = 0.0
    batch_id: str | None = None


class _Interrupted(Exception):
    pass


def _line_list(line: Line) -> list[float]:
    return [line.start[0], line.start[1], line.end[0], line.end[1]]


def _write_json(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # e.g. still locked on Windows; never let cleanup kill the worker


def _remove_source(path: Path) -> None:
    """Delete a source video and its `uploads/<video_id>/` folder if that is now empty."""
    _remove_quietly(path)
    remove_empty_upload_folder(path)


def _delete_path(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
        return
    try:
        path.unlink(missing_ok=True)
    except PermissionError:
        # On Windows a read-only file can be renamed but not deleted; clear the attribute and
        # retry once (a file another program holds open still fails and is retried by the caller).
        # If the delete still fails, the original mode is restored: a file we could not delete
        # must not silently lose its read-only protection.
        try:
            original = path.stat().st_mode
            os.chmod(path, stat.S_IWRITE)
        except OSError:
            original = None
        try:
            path.unlink(missing_ok=True)
        except OSError:
            if original is not None:
                try:
                    os.chmod(path, original)
                except OSError:
                    pass
            raise


def _with_retries(action, *args) -> None:
    """Run `action(*args)`; on OSError retry (Windows locks are often brief), then re-raise."""
    for attempt in range(DELETE_ATTEMPTS):
        try:
            action(*args)
            return
        except OSError:
            if attempt == DELETE_ATTEMPTS - 1:
                raise
            time.sleep(DELETE_DELAY_S)


def _rename(src: Path, dst: Path) -> None:
    os.replace(src, dst)


# Files a listed job needs to stay consistent, in removal order (job.json last).
_ESSENTIAL = (VIDEO_FILE, RESULT_FILE, JOB_FILE)
_STAGED = ".deleting"


def _remove_job_folder(folder: Path) -> None:
    """Remove a job folder so that a locked file never leaves a half-deleted job.

    1. Non-essential files (the CSVs, leftovers) are deleted first; a lock stops here and the
       job keeps its video, result and job.json.
    2. The essential files are renamed aside (`*.deleting`); on Windows a file another program
       holds open cannot be renamed, so a lock is found here, the files already renamed are
       renamed back and the job is fully intact again.
    3. The renamed files are deleted, then the (now empty) folder, best effort.
    Raises OSError (after retries) when a file stays locked.
    """
    if not folder.is_dir():
        return
    for path in sorted(folder.iterdir()):
        if path.name not in _ESSENTIAL:
            _with_retries(_delete_path, path)
    staged: list[tuple[Path, Path]] = []
    try:
        for name in _ESSENTIAL:
            original = folder / name
            if original.exists():
                aside = original.with_name(name + _STAGED)
                _with_retries(_rename, original, aside)
                staged.append((original, aside))
        while staged:  # video, result, then job.json last
            _with_retries(_delete_path, staged[0][1])
            staged.pop(0)
    except OSError:
        for original, aside in staged:  # put back what was not deleted yet
            try:
                _rename(aside, original)
            except OSError:
                pass
        raise
    try:
        folder.rmdir()
    except OSError:
        pass  # nothing of the job is left (no job.json): it is not listed again


def _short_error(exc: BaseException) -> str:
    text = f"{type(exc).__name__}: {exc}".strip()
    return text if len(text) <= MAX_ERROR else text[: MAX_ERROR - 3] + "..."


def build_result(
    job: VideoJob, options: ProcessOptions, result: VideoResult,
    metadata: dict[str, Any] | None = None, timings: dict[str, float] | None = None,
) -> dict[str, Any]:
    s = result.summary
    return {
        "job_id": job.job_id,
        "video_name": job.video_name,
        "line": _line_list(job.line),
        "model_name": options.model_name,
        "imgsz": options.imgsz,
        "fps": result.fps,
        "duration_s": result.duration_s,
        "processing_fps": result.processing_fps,
        "metadata": metadata if metadata is not None else {"status": "unavailable"},
        "timings": timings if timings is not None else {},
        "totals": {d.value: s.total.get(d, 0) for d in Direction},
        "total_count": s.total_count,
        "track_count": result.track_count,
        "class_timeline": class_timeline(result.events, result.duration_s),
        "duplicate_tracks": {str(tid): kept for tid, kept in result.duplicate_tracks.items()},
        "counted_classes": [cls.value for cls in VehicleClass],
        "by_class": {cls.value: s.by_class.get(cls, 0) for cls in VehicleClass},
        "timeline": [{"minute": b.minute, "one": b.one, "two": b.two} for b in s.timeline],
        "too_many": s.too_many,
        "too_few": s.too_few,
        "reliability": s.reliability.value,
        "reliability_calibrated": result.reliability_calibrated,
        "total_text": {"tr": format_total(s, "tr"), "en": format_total(s, "en")},
        "flags": [
            {
                "kind": f.kind.value,
                "track_id": f.track_id,
                "time_s": f.time_s,
                "counted": f.counted,
                "detail": f.detail,
            }
            for f in s.flags
        ],
    }


class JobRunner:
    """Thread-safe job registry with a single FIFO worker thread.

    `get`/`delete`/`result` raise KeyError for unknown or malformed ids (ids are validated as
    uuid4 hex before any file-system access); `result` raises ValueError if the job has no
    result (not DONE); `delete` raises ValueError for a RUNNING job.
    """

    def __init__(
        self, output_root: Path, source: TrackSource, *, source_root: Path | None = None
    ):
        self.output_root = Path(output_root)
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.source_root = Path(source_root or self.output_root.parent / "uploads").resolve()
        self.source = source
        self._lock = threading.Lock()
        self._jobs: dict[str, _Entry] = {}
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._stop = threading.Event()
        self._load_persisted()
        self._worker = threading.Thread(target=self._work, name="visionflow-jobs", daemon=True)
        self._worker.start()

    # --- public API -------------------------------------------------------------------------

    def submit(
        self, video_path: Path, display_name: str, line: Line, options: ProcessOptions
    ) -> str:
        return self.submit_batch([(video_path, display_name, line, options)])[0]

    def submit_batch(self, items: list[tuple[Path, str, Line, ProcessOptions]]) -> list[str]:
        """Publish a complete batch before allowing its first job to run."""
        if not items:
            raise ValueError("batch is empty")
        prepared = [(Path(path), name, line, options) for path, name, line, options in items]
        for path, _, _, _ in prepared:
            if not path.is_file():
                raise FileNotFoundError(f"video not found: {path.name}")
        batch_id = uuid.uuid4().hex
        batch_folder = self.output_root / ".batches" / batch_id
        entries: list[_Entry] = []
        with self._lock:
            if self._stop.is_set():
                raise RuntimeError("job runner is shut down")
            batch_folder.mkdir(parents=True)
            published: list[Path] = []
            try:
                for path, name, line, options in prepared:
                    job_id = uuid.uuid4().hex
                    job = VideoJob(job_id, safe_stem(name), line, JobStatus.QUEUED, 0.0, None)
                    entry = _Entry(job, time.time(), path, options, batch_id=batch_id)
                    entries.append(entry)
                transaction = {"schema_version": 1, "state": "preparing",
                               "job_ids": [e.job.job_id for e in entries]}
                _write_json(batch_folder / "transaction.json", transaction)
                for entry in entries:
                    staged = batch_folder / entry.job.job_id
                    staged.mkdir()
                    _write_json(staged / JOB_FILE, self._record(entry))
                for entry in entries:
                    target = self.output_root / entry.job.job_id
                    os.replace(batch_folder / entry.job.job_id, target)
                    published.append(target)
                transaction["state"] = "committed"
                _write_json(batch_folder / "transaction.json", transaction)
                for entry in entries:
                    self._jobs[entry.job.job_id] = entry
                    self._queue.put(entry.job.job_id)
            except Exception:
                # A journal that is not committed makes any locked leftovers invisible on restart.
                try:
                    _write_json(batch_folder / "transaction.json", {
                        "schema_version": 1, "state": "aborted",
                        "job_ids": [e.job.job_id for e in entries],
                    })
                except OSError:
                    pass
                for entry in entries:
                    self._jobs.pop(entry.job.job_id, None)
                for folder in published:
                    try:
                        shutil.rmtree(folder)
                    except OSError:
                        pass
                for entry in entries:
                    try:
                        shutil.rmtree(batch_folder / entry.job.job_id)
                    except OSError:
                        pass
                raise
        return [entry.job.job_id for entry in entries]

    def get(self, job_id: str) -> VideoJob:
        with self._lock:
            return dataclasses.replace(self._entry(job_id).job)

    def list_jobs(self) -> list[VideoJob]:
        with self._lock:
            entries = sorted(self._jobs.values(), key=lambda e: e.created)
            return [dataclasses.replace(e.job) for e in entries]

    def result(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            entry = self._entry(job_id)
            if entry.job.status != JobStatus.DONE:
                raise ValueError(f"job {job_id} has no result (status {entry.job.status})")
            path = self.output_root / job_id / RESULT_FILE
            return json.loads(path.read_text(encoding="utf-8"))

    def delete(self, job_id: str) -> None:
        """Remove a job and its folder. Raises OSError (the job stays listed and can be
        deleted later) if a file is still locked, e.g. the video is open in a player."""
        with self._lock:
            entry = self._entry(job_id)
            if entry.job.status == JobStatus.RUNNING:
                raise ValueError(f"job {job_id} is running and cannot be deleted")
            # Under the lock, so a QUEUED job cannot start while its folder is removed.
            mark_deleting(self.output_root, job_id)
            try:
                _remove_job_folder(self.output_root / job_id)
            except OSError:
                entry.job.status, entry.job.error = JobStatus.ERROR, "deletion_pending"
                self._persist_quietly(entry)
                raise
            resume_deletions(self.output_root)
            del self._jobs[job_id]
            # A QUEUED job is skipped by the worker; drop its source video here.
            if entry.video_path is not None:
                self._remove_source(entry.video_path)

    def sweep_temp_files(self) -> list[Path]:
        """Delete `*.tmp*` leftovers (e.g. from a crash) in the folders of jobs that are not
        RUNNING. Best effort; returns the removed paths."""
        removed: list[Path] = []
        with self._lock:  # a job cannot become RUNNING (and start writing) meanwhile
            for job_id, entry in self._jobs.items():
                if entry.job.status == JobStatus.RUNNING:
                    continue
                folder = self.output_root / job_id
                if not folder.is_dir():
                    continue
                for path in folder.glob("*.tmp*"):
                    try:
                        _delete_path(path)
                        removed.append(path)
                    except OSError:
                        continue
        return removed

    def worker_alive(self) -> bool:
        """True while the worker thread still runs (e.g. after a shutdown that timed out)."""
        return self._worker.is_alive()

    def wait_for_worker(self, timeout: float | None = None) -> bool:
        """Block until the worker thread ends; True if it has ended."""
        self._worker.join(timeout)
        return not self._worker.is_alive()

    def shutdown(self, timeout: float = SHUTDOWN_TIMEOUT_S) -> None:
        """Stop the worker: the running job and all queued jobs end as ERROR "interrupted"."""
        self._stop.set()
        self._queue.put(None)
        self._worker.join(timeout)

    # --- internals --------------------------------------------------------------------------

    def _entry(self, job_id: str) -> _Entry:
        if not isinstance(job_id, str) or not _JOB_ID.fullmatch(job_id):
            raise KeyError(job_id)
        entry = self._jobs.get(job_id)
        if entry is None:
            raise KeyError(job_id)
        return entry

    def _remove_source(self, path: Path) -> None:
        try:
            safe = resolve_within(self.source_root, path)
        except ValueError:
            return
        _remove_source(safe)

    def _record(self, entry: _Entry) -> dict[str, Any]:
        job = entry.job
        record: dict[str, Any] = {
            "job_id": job.job_id,
            "video_name": job.video_name,
            "line": _line_list(job.line),
            "status": job.status.value,
            "error": job.error,
            "created": entry.created,
        }
        if entry.video_path is not None and job.status in (JobStatus.QUEUED, JobStatus.RUNNING):
            # Lets a later start-up delete the source if this process dies before it does.
            record["source"] = str(entry.video_path)
        if entry.batch_id is not None:
            record["batch_id"] = entry.batch_id
        return record

    def _persist(self, entry: _Entry) -> None:
        """Write job.json; caller holds the lock. Skipped if the job folder was deleted."""
        folder = self.output_root / entry.job.job_id
        if entry.job.job_id not in self._jobs or not folder.is_dir():
            return
        record = self._record(entry)
        _write_json(folder / JOB_FILE, record)

    def _persist_quietly(self, entry: _Entry) -> None:
        """Like `_persist`, but a failed write (e.g. job.json locked by OneDrive or an
        antivirus scanner on Windows) never raises; the in-memory state stays authoritative."""
        try:
            self._persist(entry)
        except OSError:
            pass

    def _load_persisted(self) -> None:
        pending_deletions = resume_deletions(self.output_root)
        committed: set[str] = set()
        unfinished: set[str] = set()
        batches = self.output_root / ".batches"
        if batches.is_dir():
            for batch in batches.iterdir():
                if not (batch.is_dir() and _JOB_ID.fullmatch(batch.name)):
                    continue
                try:
                    transaction = json.loads(
                        (batch / "transaction.json").read_text(encoding="utf-8")
                    )
                    if transaction.get("state") == "committed":
                        committed.add(batch.name)
                    else:
                        unfinished.add(batch.name)
                except (OSError, ValueError, TypeError):
                    unfinished.add(batch.name)
        for folder in self.output_root.iterdir():
            if not (folder.is_dir() and _JOB_ID.fullmatch(folder.name)):
                continue
            try:
                try:
                    data = json.loads((folder / JOB_FILE).read_text(encoding="utf-8"))
                except (OSError, ValueError, TypeError):
                    data = json.loads((folder / "complete.json").read_text(encoding="utf-8"))
                batch_id = data.get("batch_id")
                if batch_id is not None and batch_id not in committed:
                    if batch_id in unfinished:
                        try:
                            shutil.rmtree(folder)
                        except OSError:
                            pass
                    continue
                x1, y1, x2, y2 = (float(v) for v in data["line"])
                job = VideoJob(
                    folder.name,
                    safe_stem(str(data["video_name"])),
                    Line((x1, y1), (x2, y2)),
                    JobStatus(data.get("status", "DONE")),
                    0.0,
                    data.get("error"),
                )
                created = float(data.get("created", 0.0))
                source = data.get("source")
            except (OSError, ValueError, KeyError, TypeError):
                if folder.name in pending_deletions:
                    self._jobs[folder.name] = _Entry(
                        VideoJob(folder.name, "video", Line((0, 0), (1, 1)),
                                 JobStatus.ERROR, 0.0, "deletion_pending"), 0.0
                    )
                continue  # not a readable job folder; leave it alone
            if folder.name in pending_deletions:
                job.status, job.error = JobStatus.ERROR, "deletion_pending"
                self._jobs[job.job_id] = _Entry(job, created, batch_id=batch_id)
                continue
            marker_exists = (folder / "complete.json").exists()
            if marker_exists and valid_completion(folder, folder.name):
                job.status, job.error = JobStatus.DONE, None
            elif marker_exists or (batch_id is not None and job.status == JobStatus.DONE):
                job.status, job.error = JobStatus.ERROR, "completion_invalid"
            stale = job.status in (JobStatus.QUEUED, JobStatus.RUNNING)
            if stale:
                job.status, job.error = JobStatus.ERROR, INTERRUPTED
                if isinstance(source, str) and source:
                    orphan = Path(source)
                    if orphan.is_file():  # best effort: the old process never got to it
                        self._remove_source(orphan)
                    else:
                        try:
                            remove_empty_upload_folder(resolve_within(self.source_root, orphan))
                        except ValueError:
                            pass
            job.progress = 1.0 if job.status == JobStatus.DONE else 0.0
            entry = _Entry(job, created, batch_id=batch_id)
            self._jobs[job.job_id] = entry
            if stale:  # only rewrite records that changed; never let a write stop startup
                self._persist_quietly(entry)
        for batch_id in unfinished:
            try:
                shutil.rmtree(batches / batch_id)
            except OSError:
                pass

    def _set_status(self, job_id: str, status: JobStatus, error: str | None = None) -> None:
        with self._lock:
            entry = self._jobs.get(job_id)
            if entry is None:
                return
            entry.job.status = status
            entry.job.error = error
            entry.job.phase = None
            if status == JobStatus.DONE:
                entry.job.progress = 1.0
            self._persist_quietly(entry)

    def _set_phase(self, job_id: str, phase: str) -> None:
        with self._lock:
            entry = self._jobs.get(job_id)
            if entry is not None and entry.job.status == JobStatus.RUNNING:
                entry.job.phase = phase

    def _on_progress(self, job_id: str, value: float) -> None:
        now = time.monotonic()
        with self._lock:
            entry = self._jobs.get(job_id)
            if entry is None:
                return
            job = entry.job
            due = now - entry.last_progress_at >= PROGRESS_INTERVAL_S
            if due or value - job.progress >= PROGRESS_STEP or value >= 1.0:
                job.progress = value
                entry.last_progress_at = now

    def _work(self) -> None:
        while True:
            job_id = self._queue.get()
            if job_id is None:
                return
            with self._lock:
                entry = self._jobs.get(job_id)
            if entry is None:
                continue  # deleted while queued
            # Everything per job is guarded, including the RUNNING persist: a failure ends
            # this job as ERROR (source deleted) and the worker moves on to the next job.
            try:
                if self._stop.is_set():
                    self._finish(entry, None, _Interrupted(INTERRUPTED))
                elif self._mark_running(entry):
                    self._run(entry)
            except Exception as exc:
                try:
                    self._finish(entry, self.output_root / job_id, exc)
                except Exception:
                    with self._lock:
                        entry.job.status, entry.job.error = JobStatus.ERROR, _short_error(exc)

    def _mark_running(self, entry: _Entry) -> bool:
        """QUEUED -> RUNNING, persisted (may raise). False if the job was deleted meanwhile."""
        with self._lock:
            if entry.job.job_id not in self._jobs:
                return False
            entry.job.status = JobStatus.RUNNING
            entry.job.phase = PHASE_LOADING
            self._persist(entry)
            return True

    def _run(self, entry: _Entry) -> None:
        job = entry.job
        folder = self.output_root / job.job_id
        assert entry.video_path is not None and entry.options is not None
        try:
            job_started = time.perf_counter()
            registry = getattr(self.source, "registry", {})
            spec = registry.get(entry.options.model_name) if isinstance(registry, dict) else None
            metadata = (dataclasses.asdict(build_metadata(
                entry.video_path, job.line, entry.options, spec,
            )) if spec is not None else {"status": "unavailable", "reason": "no model registry"})
            info = probe_video(entry.video_path)
            with AnnotatedWriter(
                folder / VIDEO_FILE, info.width, info.height, info.fps, job.line
            ) as writer:
                processing = False

                def on_frame(frame: FrameResult, events: list[CrossingEvent]) -> None:
                    nonlocal processing
                    if self._stop.is_set():
                        raise _Interrupted(INTERRUPTED)
                    if not processing:  # first frame: the model is loaded
                        processing = True
                        self._set_phase(job.job_id, PHASE_PROCESSING)
                    writer.write(frame, events)

                result = process_video(
                    entry.video_path,
                    job.line,
                    entry.options,
                    self.source,
                    on_frame=on_frame,
                    on_progress=lambda p: self._on_progress(job.job_id, p),
                )
                # Leaving the `with` transcodes the annotated video (can take a while).
                self._set_phase(job.job_id, PHASE_ENCODING)
                encoding_started = time.perf_counter()
            encoding_s = time.perf_counter() - encoding_started
            write_csv(result, job.video_name, folder / CSV_FILE)
            write_summary_csv(
                result, job.video_name, entry.options.model_name, folder / SUMMARY_FILE,
                confidence=entry.options.confidence, imgsz=entry.options.imgsz,
            )
            timings = {"model_load_s": result.model_load_s,
                       "frame_processing_s": result.frame_processing_s,
                       "encoding_s": encoding_s,
                       "end_to_end_s": time.perf_counter() - job_started}
            _write_json(folder / RESULT_FILE,
                        build_result(job, entry.options, result, metadata, timings))
            write_completion(folder, job.job_id)
        except Exception as exc:  # any failure ends this job only; the worker keeps going
            self._finish(entry, folder, exc)
            return
        finally:
            self._remove_source(entry.video_path)
        self._set_status(job.job_id, JobStatus.DONE)

    def _finish(self, entry: _Entry, folder: Path | None, exc: Exception) -> None:
        """Mark a job as ERROR, remove partial outputs and its source video."""
        if folder is not None:
            for name in (VIDEO_FILE, CSV_FILE, SUMMARY_FILE, RESULT_FILE):
                _remove_quietly(folder / name)
        if entry.video_path is not None:
            self._remove_source(entry.video_path)
        error = INTERRUPTED if isinstance(exc, _Interrupted) else _short_error(exc)
        self._set_status(entry.job.job_id, JobStatus.ERROR, error)
