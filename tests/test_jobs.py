import json
import os
import stat
import threading
import time
import uuid
from pathlib import Path

import pytest
from fakes import (
    LINE,
    OPTIONS,
    TIMEOUT_S,
    FakeSource,
    make_bad_video,
    make_video,
    wait_finished,
)

from visionflow import jobs
from visionflow.jobs import JobRunner, JobStatus, safe_stem


@pytest.fixture
def runners():
    created: list[JobRunner] = []

    def make(root: Path, source, *, source_root: Path | None = None) -> JobRunner:
        runner = JobRunner(root, source, source_root=source_root)
        created.append(runner)
        return runner

    yield make
    for runner in created:
        runner.shutdown()


def test_batch_persist_failure_rolls_back(tmp_path, runners, monkeypatch):
    runner = runners(tmp_path / "out", FakeSource())
    sources = [make_video(tmp_path / f"source{i}.avi") for i in range(2)]
    real_write = jobs._write_json
    written = 0

    def fail_second_job(path, data):
        nonlocal written
        if path.name == "job.json":
            written += 1
            if written == 2:
                raise PermissionError("simulated OneDrive lock")
        real_write(path, data)

    monkeypatch.setattr(jobs, "_write_json", fail_second_job)
    with pytest.raises(PermissionError):
        runner.submit_batch([(p, p.name, LINE, OPTIONS) for p in sources])
    assert runner.list_jobs() == []
    assert runner._queue.empty()
    assert all(p.exists() for p in sources)


def test_failed_submit_has_no_queued_ghost(tmp_path, runners, monkeypatch):
    runner = runners(tmp_path / "out", FakeSource())
    source = make_video(tmp_path / "source.avi")

    def fail_job(path, data):
        raise PermissionError("simulated OneDrive lock")

    monkeypatch.setattr(jobs, "_write_json", fail_job)
    with pytest.raises(PermissionError):
        runner.submit(source, source.name, LINE, OPTIONS)
    assert runner.list_jobs() == []
    assert runner._queue.empty()
    assert source.exists()


def test_preparing_batch_is_not_loaded_and_is_cleaned_on_restart(tmp_path, runners):
    root = tmp_path / "out"
    root.mkdir()
    source = make_video(tmp_path / "source.avi")
    batch_id = uuid.uuid4().hex
    job_id = uuid.uuid4().hex
    batch = root / ".batches" / batch_id
    batch.mkdir(parents=True)
    (batch / "transaction.json").write_text(
        json.dumps({"schema_version": 1, "state": "preparing", "job_ids": [job_id]}),
        encoding="utf-8",
    )
    job_folder = root / job_id
    job_folder.mkdir()
    (job_folder / "job.json").write_text(
        json.dumps({
            "job_id": job_id,
            "video_name": "source",
            "line": [0.0, 0.5, 1.0, 0.5],
            "status": "QUEUED",
            "created": 1.0,
            "source": str(source),
            "batch_id": batch_id,
        }),
        encoding="utf-8",
    )
    runner = runners(root, FakeSource())
    assert runner.list_jobs() == []
    assert not job_folder.exists()
    assert source.exists()


def test_jobs_run_sequentially_in_submit_order(tmp_path, runners):
    gate = threading.Event()
    source = FakeSource(gate)
    runner = runners(tmp_path / "out", source)
    ids = [
        runner.submit(make_video(tmp_path / f"in{i}.avi"), f"video {i}.mp4", LINE, OPTIONS)
        for i in range(3)
    ]
    assert source.started.wait(TIMEOUT_S)
    assert runner.get(ids[0]).status == JobStatus.RUNNING
    assert runner.get(ids[1]).status == JobStatus.QUEUED
    assert runner.get(ids[2]).status == JobStatus.QUEUED
    with pytest.raises(ValueError):
        runner.delete(ids[0])
    gate.set()

    jobs = wait_finished(runner, ids)
    assert [j.status for j in jobs] == [JobStatus.DONE] * 3
    assert all(j.progress == 1.0 and j.error is None for j in jobs)
    assert source.calls == ["in0.avi", "in1.avi", "in2.avi"]
    assert source.max_active == 1
    assert [j.job_id for j in runner.list_jobs()] == ids
    assert [j.video_name for j in jobs] == ["video_0", "video_1", "video_2"]

    for job_id in ids:
        folder = tmp_path / "out" / job_id
        assert (folder / "annotated.mp4").stat().st_size > 0
        assert (folder / "crossings.csv").exists()
        result = runner.result(job_id)
        assert result["job_id"] == job_id
        assert result["totals"] == {"Yön 1": 1, "Yön 2": 0}
        assert result["total_count"] == 1
        assert result["line"] == [0.0, 0.5, 1.0, 0.5]
        assert result["model_name"] == OPTIONS.model_name
        assert result["total_text"]["tr"].startswith("1 araç")


def test_bad_video_marks_error_and_next_job_still_completes(tmp_path, runners):
    runner = runners(tmp_path / "out", FakeSource())
    bad = runner.submit(make_bad_video(tmp_path / "bad.mp4"), "bad.mp4", LINE, OPTIONS)
    good = runner.submit(make_video(tmp_path / "good.avi"), "good.avi", LINE, OPTIONS)
    bad_job, good_job = wait_finished(runner, [bad, good])
    assert bad_job.status == JobStatus.ERROR
    assert bad_job.error and len(bad_job.error) <= 200
    assert good_job.status == JobStatus.DONE
    assert runner.result(good)["total_count"] == 1
    assert not (tmp_path / "out" / bad / "result.json").exists()


def test_source_video_deleted_after_processing(tmp_path, runners):
    runner = runners(tmp_path / "out", FakeSource(), source_root=tmp_path)
    good_path = make_video(tmp_path / "good.avi")
    bad_path = make_bad_video(tmp_path / "bad.mp4")
    ids = [
        runner.submit(good_path, "good.avi", LINE, OPTIONS),
        runner.submit(bad_path, "bad.mp4", LINE, OPTIONS),
    ]
    wait_finished(runner, ids)
    assert not good_path.exists()
    assert not bad_path.exists()


def test_final_status_write_failure_recovers_done(tmp_path, runners, monkeypatch):
    root = tmp_path / "out"
    first = runners(root, FakeSource())
    real_write = jobs._write_json

    def fail_done(path, data):
        if path.name == "job.json" and data["status"] == "DONE":
            raise PermissionError("simulated final status lock")
        real_write(path, data)

    monkeypatch.setattr(jobs, "_write_json", fail_done)
    jid = first.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    assert wait_finished(first, [jid])[0].status == JobStatus.DONE
    first.shutdown()
    second = runners(root, FakeSource())
    assert second.get(jid).status == JobStatus.DONE
    assert second.result(jid)["total_count"] == 1


def test_missing_job_json_recovers_from_completion(tmp_path, runners):
    root = tmp_path / "out"
    first = runners(root, FakeSource())
    jid = first.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    assert wait_finished(first, [jid])[0].status == JobStatus.DONE
    first.shutdown()
    (root / jid / "job.json").unlink()
    second = runners(root, FakeSource())
    assert second.get(jid).status == JobStatus.DONE
    assert second.result(jid)["total_count"] == 1


def test_modified_completed_output_is_not_reloaded_as_done(tmp_path, runners):
    root = tmp_path / "out"
    first = runners(root, FakeSource())
    jid = first.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    assert wait_finished(first, [jid])[0].status == JobStatus.DONE
    first.shutdown()
    target = root / jid / "crossings.csv"
    target.write_bytes(target.read_bytes() + b"tampered")
    second = runners(root, FakeSource())
    assert second.get(jid).status == JobStatus.ERROR
    with pytest.raises(ValueError):
        second.result(jid)


def test_result_survives_new_runner_instance(tmp_path, runners):
    root = tmp_path / "out"
    first = runners(root, FakeSource())
    job_id = first.submit(make_video(tmp_path / "in.avi"), "Kavşak 1.mp4", LINE, OPTIONS)
    wait_finished(first, [job_id])
    expected = first.result(job_id)
    first.shutdown()
    # A job that was RUNNING when the old process died.
    stale = "0" * 32
    (root / stale).mkdir()
    stale_record = {
        "job_id": stale,
        "video_name": "x",
        "line": [0, 0.5, 1, 0.5],
        "status": "RUNNING",
        "error": None,
        "created": time.time() + 1,
    }
    (root / stale / "job.json").write_text(json.dumps(stale_record), encoding="utf-8")

    second = runners(root, FakeSource())
    stale_job = second.get(stale)
    assert (stale_job.status, stale_job.error) == (JobStatus.ERROR, "interrupted")
    with pytest.raises(ValueError):
        second.result(stale)
    second.delete(stale)
    assert second.result(job_id) == expected
    assert expected["video_name"] == "Kavsak_1"
    raw = json.loads((root / job_id / "result.json").read_text(encoding="utf-8"))
    assert raw == expected
    jobs = second.list_jobs()
    assert [(j.job_id, j.status, j.video_name) for j in jobs] == [
        (job_id, JobStatus.DONE, "Kavsak_1")
    ]
    assert jobs[0].line == LINE


def test_delete_removes_result_folder(tmp_path, runners):
    runner = runners(tmp_path / "out", FakeSource())
    job_id = runner.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    wait_finished(runner, [job_id])
    runner.delete(job_id)
    assert not (tmp_path / "out" / job_id).exists()
    assert runner.list_jobs() == []
    with pytest.raises(KeyError):
        runner.get(job_id)
    with pytest.raises(KeyError):
        runner.delete(job_id)
    with pytest.raises(KeyError):
        runner.delete("../" + job_id)


def test_safe_stem_blocks_path_traversal(tmp_path):
    for name in ["../../etc/x y.mp4", "..\\..\\windows\\x y.mp4", "..", "/etc/passwd"]:
        stem = safe_stem(name)
        assert "/" not in stem and "\\" not in stem and ".." not in stem
        assert all(c.isascii() and (c.isalnum() or c in "_-") for c in stem)
        target = (tmp_path / stem).resolve()
        assert target.parent == tmp_path.resolve()
    assert safe_stem("../../etc/x y.mp4") == "x_y"


def test_safe_stem_handles_turkish_and_empty_names():
    assert safe_stem("Çağrı Şehir İçi ığdır öğün.mp4") == "Cagri_Sehir_Ici_igdir_ogun"
    assert safe_stem("") == "video"
    assert safe_stem("   ") == "video"
    assert safe_stem("...") == "video"
    assert safe_stem("日本.mp4") == "video"
    assert len(safe_stem("a" * 300 + ".mp4")) == 80


@pytest.mark.parametrize("name", ("CON", "nul.mp4", "Aux.avi", "COM1.mp4", "LPT9.mp4"))
def test_windows_reserved_stems(name):
    assert safe_stem(name).lower().startswith("video_")


def test_source_outside_root_is_never_deleted(tmp_path, runners):
    root = tmp_path / "out"
    outside = make_video(tmp_path / "outside.avi")
    first = runners(root, FakeSource())
    jid = first.submit(outside, "outside.avi", LINE, OPTIONS)
    assert wait_finished(first, [jid])[0].status == JobStatus.DONE
    assert outside.exists()


def test_worker_survives_persist_failure_and_runs_next_job(tmp_path, runners, monkeypatch):
    real_write = jobs._write_json
    failed: list[Path] = []

    def flaky_write(path: Path, data: dict) -> None:
        if path.name == "job.json" and data["status"] == "RUNNING" and not failed:
            failed.append(path)
            raise PermissionError("job.json is locked by another process")
        real_write(path, data)

    monkeypatch.setattr(jobs, "_write_json", flaky_write)
    runner = runners(tmp_path / "out", FakeSource(), source_root=tmp_path)
    first_path = make_video(tmp_path / "first.avi")
    first = runner.submit(first_path, "first.avi", LINE, OPTIONS)
    second = runner.submit(make_video(tmp_path / "second.avi"), "second.avi", LINE, OPTIONS)
    first_job, second_job = wait_finished(runner, [first, second])
    assert failed == [tmp_path / "out" / first / "job.json"]
    assert first_job.status == JobStatus.ERROR
    assert "PermissionError" in first_job.error
    assert not first_path.exists()
    assert second_job.status == JobStatus.DONE
    assert runner.result(second)["total_count"] == 1
    runner.delete(first)  # no longer stuck as RUNNING


def test_summary_csv_written_next_to_crossings(tmp_path, runners):
    runner = runners(tmp_path / "out", FakeSource())
    job_id = runner.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    wait_finished(runner, [job_id])
    text = (tmp_path / "out" / job_id / "summary.csv").read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == "metrik,deger"
    assert "toplam,1" in text.splitlines()
    assert f"model,{OPTIONS.model_name}" in text.splitlines()


def test_job_result_contains_verified_run_metadata(tmp_path, runners):
    import hashlib

    from visionflow.model_registry import ModelSpec
    from visionflow.models import VehicleClass

    weights = tmp_path / "model.pt"
    weights.write_bytes(b"fake weights")
    source = FakeSource()
    source.registry = {OPTIONS.model_name: ModelSpec(
        OPTIONS.model_name, weights, hashlib.sha256(b"fake weights").hexdigest(),
        {0: VehicleClass.car, 1: VehicleClass.bus, 2: VehicleClass.truck,
         3: VehicleClass.motorcycle},
        {0: "car", 1: "bus", 2: "truck", 3: "motorcycle"})}
    runner = runners(tmp_path / "out", source)
    video = make_video(tmp_path / "in.avi")
    expected_hash = hashlib.sha256(video.read_bytes()).hexdigest()
    job_id = runner.submit(video, "in.avi", LINE, OPTIONS)
    assert wait_finished(runner, [job_id])[0].status == JobStatus.DONE
    result = runner.result(job_id)
    assert result["metadata"]["video_sha256"] == expected_hash
    assert result["metadata"]["confidence"] == OPTIONS.confidence
    assert result["timings"]["end_to_end_s"] >= result["timings"]["encoding_s"]
    csv_text = (tmp_path / "out" / job_id / "summary.csv").read_text(encoding="utf-8-sig")
    assert f"confidence,{OPTIONS.confidence}" in csv_text


def _upload(tmp_path: Path, name: str = "in.avi") -> Path:
    folder = tmp_path / "uploads" / uuid.uuid4().hex
    folder.mkdir(parents=True)
    return make_video(folder / name)


def test_empty_upload_folder_removed_after_processing(tmp_path, runners):
    runner = runners(tmp_path / "out", FakeSource())
    source = _upload(tmp_path)
    job_id = runner.submit(source, "in.avi", LINE, OPTIONS)
    wait_finished(runner, [job_id])
    assert not source.parent.exists()
    assert (tmp_path / "uploads").is_dir()  # only the per-video folder goes


def test_interrupted_job_source_removed_on_reload(tmp_path, runners):
    root = tmp_path / "out"
    gate = threading.Event()
    first = runners(root, FakeSource(gate))
    running_src, queued_src = _upload(tmp_path, "a.avi"), _upload(tmp_path, "b.avi")
    running = first.submit(running_src, "a.avi", LINE, OPTIONS)
    queued = first.submit(queued_src, "b.avi", LINE, OPTIONS)
    assert first.source.started.wait(TIMEOUT_S)
    record = json.loads((root / queued / "job.json").read_text(encoding="utf-8"))
    assert record["source"] == str(queued_src)
    # Simulate a crash: the old process never cleaned up (files and job.json stay as they are).
    first._stop.set()
    second = runners(root, FakeSource())
    for job_id in (running, queued):
        assert (second.get(job_id).status, second.get(job_id).error) == (
            JobStatus.ERROR,
            "interrupted",
        )
    assert not queued_src.exists() and not queued_src.parent.exists()
    reloaded = json.loads((root / queued / "job.json").read_text(encoding="utf-8"))
    assert "source" not in reloaded
    gate.set()


def test_sweep_temp_files_skips_running_jobs(tmp_path, runners):
    gate = threading.Event()
    done_root = tmp_path / "out"
    stale_id = "e" * 32
    (done_root / stale_id).mkdir(parents=True)
    (done_root / stale_id / "job.json").write_text(
        json.dumps({"job_id": stale_id, "video_name": "x", "line": [0, 0.5, 1, 0.5],
                    "status": "DONE", "error": None, "created": 1.0}),
        encoding="utf-8",
    )  # fmt: skip
    runner = runners(done_root, FakeSource(gate))
    leftovers = [done_root / stale_id / n for n in ("annotated.raw.tmp.mp4", "job.json.tmp")]
    for path in leftovers:
        path.write_bytes(b"x")
    running = runner.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    assert runner.source.started.wait(TIMEOUT_S)
    busy = done_root / running / "annotated.raw.tmp.mp4"
    busy.write_bytes(b"x")
    try:
        removed = runner.sweep_temp_files()
        assert sorted(removed) == sorted(leftovers)
        assert busy.exists()
        assert (done_root / stale_id / "job.json").exists()
    finally:
        gate.set()
    wait_finished(runner, [running])


def lock_file(monkeypatch, name: str, times: int | None = None) -> list[str]:
    """Make deleting or renaming job file `name` (also its `*.deleting` copy) fail with
    PermissionError, `times` times or forever. Returns the list of failed attempts."""
    real_delete, real_rename = jobs._delete_path, jobs._rename
    attempts: list[str] = []

    def hit(path: Path) -> bool:
        if path.name.removesuffix(".deleting") != name:
            return False
        if times is not None and len(attempts) >= times:
            return False
        attempts.append(path.name)
        return True

    def delete(path: Path) -> None:
        if hit(path):
            raise PermissionError(f"{name} is open in another program")
        real_delete(path)

    def rename(src: Path, dst: Path) -> None:
        if hit(src):
            raise PermissionError(f"{name} is open in another program")
        real_rename(src, dst)

    monkeypatch.setattr(jobs, "DELETE_DELAY_S", 0.0)
    monkeypatch.setattr(jobs, "_delete_path", delete)
    monkeypatch.setattr(jobs, "_rename", rename)
    return attempts


def _done_job(tmp_path, runners):
    runner = runners(tmp_path / "out", FakeSource())
    job_id = runner.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    wait_finished(runner, [job_id])
    return runner, job_id, tmp_path / "out" / job_id


def test_delete_failure_is_pending_after_restart(tmp_path, runners, monkeypatch):
    runner, jid, folder = _done_job(tmp_path, runners)
    attempts = lock_file(monkeypatch, "crossings.csv")
    with pytest.raises(OSError):
        runner.delete(jid)
    assert attempts
    assert runner.get(jid).status == JobStatus.ERROR
    assert runner.get(jid).error == "deletion_pending"
    with pytest.raises(ValueError):
        runner.result(jid)
    journal = tmp_path / "out" / ".deleting" / f"{jid}.json"
    assert journal.exists()
    monkeypatch.undo()
    runner.shutdown()
    restarted = runners(tmp_path / "out", FakeSource())
    assert jid not in {job.job_id for job in restarted.list_jobs()}
    assert not folder.exists()
    assert not journal.exists()


@pytest.mark.parametrize("read_only", ["result.json", "annotated.mp4", "crossings.csv", "job.json"])
def test_read_only_files_do_not_block_deleting_a_job(tmp_path, runners, read_only):
    """Windows lets a read-only file be renamed but not deleted: the delete must still work."""
    runner, job_id, folder = _done_job(tmp_path, runners)
    os.chmod(folder / read_only, stat.S_IREAD)
    runner.delete(job_id)
    assert not folder.exists()
    assert job_id not in {j.job_id for j in runner.list_jobs()}


def test_failed_delete_restores_the_read_only_attribute(tmp_path, monkeypatch):
    """If a read-only file still cannot be deleted (e.g. held open), it must stay read-only."""
    target = tmp_path / "crossings.csv"
    target.write_text("x")
    os.chmod(target, stat.S_IREAD)
    real_unlink = Path.unlink

    def locked_unlink(self, *args, **kwargs):
        if self == target:
            raise PermissionError("held open by another program")
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", locked_unlink)
    with pytest.raises(PermissionError):
        jobs._delete_path(target)
    assert target.exists()
    assert not target.stat().st_mode & stat.S_IWRITE  # still read-only
    monkeypatch.undo()
    os.chmod(target, stat.S_IWRITE)  # let pytest clean the temp dir


ALL_FILES = {"annotated.mp4", "crossings.csv", "summary.csv", "result.json", "job.json"}


@pytest.mark.parametrize(
    ("locked", "left"),
    [
        # A locked CSV stops the delete before anything else; the job keeps all it needs.
        ("crossings.csv", ALL_FILES),
        ("summary.csv", ALL_FILES - {"crossings.csv"}),
        # Locked essential file: the CSVs are gone, video/result/job.json are all restored.
        ("annotated.mp4", ALL_FILES - {"crossings.csv", "summary.csv"}),
        ("result.json", ALL_FILES - {"crossings.csv", "summary.csv"}),
        ("job.json", ALL_FILES - {"crossings.csv", "summary.csv"}),
    ],
)
def test_locked_file_never_leaves_a_half_deleted_job(tmp_path, runners, monkeypatch, locked, left):
    runner, job_id, folder = _done_job(tmp_path, runners)
    attempts = lock_file(monkeypatch, locked)
    with pytest.raises(OSError):
        runner.delete(job_id)
    assert len(attempts) == jobs.DELETE_ATTEMPTS  # retried, then gave up
    assert {p.name for p in folder.iterdir()} == left  # no `*.deleting` leftovers
    assert runner.get(job_id).status == JobStatus.ERROR
    assert runner.get(job_id).error == "deletion_pending"
    with pytest.raises(ValueError):
        runner.result(job_id)
    assert (folder / "annotated.mp4").stat().st_size > 0

    monkeypatch.undo()
    runner.delete(job_id)  # deletable later
    assert not folder.exists()
    assert runner.list_jobs() == []


def test_delete_succeeds_after_a_transient_lock(tmp_path, runners, monkeypatch):
    for name in ("annotated.mp4", "summary.csv"):
        runner, job_id, folder = _done_job(tmp_path / name, runners)
        lock_file(monkeypatch, name, times=2)
        runner.delete(job_id)
        assert not folder.exists()
        monkeypatch.undo()


class PhaseProbeSource(FakeSource):
    """Records the job's phase before the first frame and while frames are processed."""

    def __init__(self):
        super().__init__()
        self.runner: JobRunner | None = None
        self.seen: list[str | None] = []

    def frames(self, video_path, model_name, confidence, imgsz=640):
        (job,) = self.runner.list_jobs()
        self.seen.append(job.phase)  # before the first frame: model loading
        for i, frame in enumerate(super().frames(video_path, model_name, confidence)):
            yield frame
            if i == 0:
                (job,) = self.runner.list_jobs()
                self.seen.append(job.phase)


def test_phase_transitions(tmp_path, runners, monkeypatch):
    source = PhaseProbeSource()
    runner = runners(tmp_path / "out", source)
    source.runner = runner
    real_exit = jobs.AnnotatedWriter.__exit__

    def probing_exit(self, *exc):
        (job,) = runner.list_jobs()
        source.seen.append(job.phase)  # writer still open: encoding the output video
        return real_exit(self, *exc)

    monkeypatch.setattr(jobs.AnnotatedWriter, "__exit__", probing_exit)
    job_id = runner.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    assert runner.get(job_id).phase is None  # queued: no phase yet
    (job,) = wait_finished(runner, [job_id])
    assert job.status == JobStatus.DONE
    assert source.seen == ["loading", "processing", "encoding"]
    assert job.phase is None


def test_runner_starts_when_persisted_job_json_is_unwritable(tmp_path, runners, monkeypatch):
    root = tmp_path / "out"
    first = runners(root, FakeSource())
    done_id = first.submit(make_video(tmp_path / "in.avi"), "in.avi", LINE, OPTIONS)
    wait_finished(first, [done_id])
    first.shutdown()
    done_file = root / done_id / "job.json"
    done_before = (done_file.read_bytes(), done_file.stat().st_mtime_ns)

    stale = "f" * 32
    (root / stale).mkdir()
    stale_record = {
        "job_id": stale,
        "video_name": "x",
        "line": [0, 0.5, 1, 0.5],
        "status": "QUEUED",
        "error": None,
        "created": time.time() + 1,
    }
    (root / stale / "job.json").write_text(json.dumps(stale_record), encoding="utf-8")

    attempts: list[Path] = []

    def locked_write(path: Path, data: dict) -> None:
        attempts.append(path)
        raise PermissionError("locked")

    monkeypatch.setattr(jobs, "_write_json", locked_write)
    second = runners(root, FakeSource())
    assert attempts == [root / stale / "job.json"]
    listed = {j.job_id: (j.status, j.error) for j in second.list_jobs()}
    assert listed == {done_id: (JobStatus.DONE, None), stale: (JobStatus.ERROR, "interrupted")}
    assert (done_file.read_bytes(), done_file.stat().st_mtime_ns) == done_before
