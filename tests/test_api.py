import gc
import json
import os
import sys
import threading
import time
import types

import pytest
from fakes import TEST_HOSTS, TIMEOUT_S, FakeSource, make_bad_video, make_video
from fastapi.testclient import TestClient

from visionflow import api, jobs, paths
from visionflow.api import create_app
from visionflow.jobs import JobRunner


def make_client(runner, upload_dir, **kwargs):
    return TestClient(create_app(runner, upload_dir, allowed_hosts=TEST_HOSTS, **kwargs))


@pytest.fixture
def runner(tmp_path):
    r = JobRunner(tmp_path / "out", FakeSource())
    yield r
    r.shutdown()


@pytest.fixture
def upload_dir(tmp_path):
    return tmp_path / "uploads"


@pytest.fixture
def client(runner, upload_dir):
    return make_client(runner, upload_dir)


@pytest.fixture
def video_bytes(tmp_path):
    return make_video(tmp_path / "src.avi").read_bytes()


def upload(client, data, names=("clip.avi",), **kwargs):
    files = [("files", (n, data, "application/octet-stream")) for n in names]
    return client.post("/api/videos", files=files, **kwargs)


def job_body(video_ids, line=(0.0, 0.5, 1.0, 0.5), **extra):
    return {"videos": [{"video_id": v, "line": list(line)} for v in video_ids], **extra}


def wait_done(client, job_ids):
    deadline = time.monotonic() + TIMEOUT_S
    while time.monotonic() < deadline:
        states = [client.get(f"/api/jobs/{j}").json()["status"] for j in job_ids]
        if all(s in ("DONE", "ERROR") for s in states):
            return states
        time.sleep(0.02)
    raise AssertionError("jobs did not finish")


def run_job(client, video_bytes, **kwargs):
    vid = upload(client, video_bytes).json()[0]["video_id"]
    created = client.post("/api/jobs", json=job_body([vid], **kwargs))
    assert created.status_code == 200, created.text
    job_id = created.json()[0]["job_id"]
    assert wait_done(client, [job_id]) == ["DONE"]
    return job_id


def _must_not_run(*args, **kwargs):
    raise AssertionError("endpoint reached: the body cap did not stop the request")


def stored_files(upload_dir):
    return [p for p in upload_dir.rglob("*") if p.is_file()] if upload_dir.exists() else []


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_upload_returns_metadata_and_preview(client, video_bytes):
    resp = upload(client, video_bytes, names=("Yol Görüntüsü ç.avi",))
    assert resp.status_code == 200
    (item,) = resp.json()
    assert item["name"] == "Yol_Goruntusu_c"
    assert (item["width"], item["height"]) == (64, 48)
    preview = client.get(f"/api/videos/{item['video_id']}/preview")
    assert preview.status_code == 200
    assert preview.headers["content-type"] == "image/jpeg"
    assert preview.content[:2] == b"\xff\xd8"


def test_validation_project_copies_uploaded_video_and_keeps_rounds_blind(client, video_bytes):
    video_id = upload(client, video_bytes).json()[0]["video_id"]
    created = client.post(
        "/api/validation/projects",
        json={"video_id": video_id, "primary_actor": "annotator", "reviewer_actor": "reviewer"},
    )
    assert created.status_code == 200, created.text
    project_id = created.json()["project_id"]
    assert client.get(f"/api/validation/projects/{project_id}/source").status_code == 200
    frame = client.get(f"/api/validation/projects/{project_id}/frame?frame=0")
    assert frame.content[:2] == b"\xff\xd8"
    assert client.put(
        f"/api/validation/projects/{project_id}/line", json={"line": [0, 0.5, 1, 0.5]}
    ).status_code == 200
    event = {
        "event_id": "one", "frame": 1, "time_s": 0.1, "vehicle_class": "car",
        "direction": 1, "status": "valid", "boxes": [{"frame": 1, "xyxy": [1, 1, 20, 20]}],
    }
    saved = client.put(
        f"/api/validation/projects/{project_id}/rounds/primary/events/one",
        json={"actor": "annotator", "event": event},
    )
    assert saved.status_code == 200, saved.text
    blind = client.get(
        f"/api/validation/projects/{project_id}/rounds/reviewer?actor=reviewer"
    )
    assert blind.status_code == 200
    assert blind.json()["events"] == []
    assert "one" not in blind.text


def test_validation_adjudication_and_download_wait_for_both_submitted_rounds(client, video_bytes):
    video_id = upload(client, video_bytes).json()[0]["video_id"]
    project = client.post(
        "/api/validation/projects",
        json={"video_id": video_id, "primary_actor": "annotator", "reviewer_actor": "reviewer"},
    ).json()
    project_id = project["project_id"]
    client.put(f"/api/validation/projects/{project_id}/line", json={"line": [0, 0.5, 1, 0.5]})
    for role, actor, event_id in (("primary", "annotator", "one"), ("reviewer", "reviewer", "two")):
        event = {
            "event_id": event_id, "frame": 1, "time_s": 0.1, "vehicle_class": "car",
            "direction": 1, "status": "valid", "boxes": [{"frame": 1, "xyxy": [1, 1, 20, 20]}],
        }
        assert client.put(
            f"/api/validation/projects/{project_id}/rounds/{role}/events/{event_id}",
            json={"actor": actor, "event": event},
        ).status_code == 200
        assert client.post(
            f"/api/validation/projects/{project_id}/rounds/{role}/submit?actor={actor}"
        ).status_code == 200
    groups = client.get(
        f"/api/validation/projects/{project_id}/comparison?actor=annotator"
    )
    assert groups.status_code == 200
    group_id = groups.json()[0]["group_id"]
    assert client.post(
        f"/api/validation/projects/{project_id}/finalize?actor=annotator"
    ).status_code == 400
    assert client.post(
        f"/api/validation/projects/{project_id}/resolutions/{group_id}",
        json={"actor": "annotator", "decision": "primary", "note": "clear"},
    ).status_code == 200
    assert client.post(
        f"/api/validation/projects/{project_id}/finalize?actor=annotator"
    ).status_code == 200
    downloaded = client.get(f"/api/validation/projects/{project_id}/reference")
    assert downloaded.status_code == 200
    assert downloaded.json()["events"][0]["event_id"].startswith("gt:")


def test_validation_draft_event_can_be_deleted_before_round_submission(client, video_bytes):
    video_id = upload(client, video_bytes).json()[0]["video_id"]
    project_id = client.post(
        "/api/validation/projects",
        json={"video_id": video_id, "primary_actor": "annotator", "reviewer_actor": "reviewer"},
    ).json()["project_id"]
    client.put(f"/api/validation/projects/{project_id}/line", json={"line": [0, 0.5, 1, 0.5]})
    event = {
        "event_id": "one", "frame": 1, "time_s": 0.1, "vehicle_class": "car",
        "direction": 1, "status": "valid", "boxes": [{"frame": 1, "xyxy": [1, 1, 20, 20]}],
    }
    url = f"/api/validation/projects/{project_id}/rounds/primary/events/one?actor=annotator"
    assert client.put(url, json={"actor": "annotator", "event": event}).status_code == 200
    assert client.delete(url).status_code == 200
    assert client.get(
        f"/api/validation/projects/{project_id}/rounds/primary?actor=annotator"
    ).json()["events"] == []


def test_upload_rejects_bad_extension(client, video_bytes, upload_dir):
    resp = upload(client, video_bytes, names=("notes.txt",))
    assert resp.status_code == 400
    assert stored_files(upload_dir) == []


def test_upload_rejects_more_than_five_files(client, video_bytes, upload_dir):
    resp = upload(client, video_bytes, names=[f"v{i}.avi" for i in range(6)])
    assert resp.status_code == 400
    assert stored_files(upload_dir) == []


def test_upload_rejects_oversize(runner, upload_dir, video_bytes):
    client = make_client(runner, upload_dir, max_upload_bytes=len(video_bytes) - 1)
    resp = upload(client, video_bytes)
    assert resp.status_code == 413
    assert stored_files(upload_dir) == []


def test_corrupt_upload_is_rejected_and_not_kept(client, tmp_path, upload_dir, video_bytes):
    bad = make_bad_video(tmp_path / "bad.avi").read_bytes()
    resp = client.post(
        "/api/videos",
        files=[
            ("files", ("good.avi", video_bytes, "video/x-msvideo")),
            ("files", ("bad.avi", bad, "video/x-msvideo")),
        ],
    )
    assert resp.status_code == 400
    assert "bad" in resp.json()["detail"]
    assert stored_files(upload_dir) == []


def test_job_rejects_line_out_of_range(client, video_bytes):
    vid = upload(client, video_bytes).json()[0]["video_id"]
    for line in [(0.0, 0.5, 1.2, 0.5), (-0.1, 0.5, 1.0, 0.5), (0.0, 0.5, 1.0)]:
        resp = client.post("/api/jobs", json=job_body([vid], line=line))
        assert resp.status_code == 400, line
    assert client.get("/api/jobs").json() == []


def test_job_rejects_identical_endpoints(client, video_bytes):
    vid = upload(client, video_bytes).json()[0]["video_id"]
    resp = client.post("/api/jobs", json=job_body([vid], line=(0.3, 0.3, 0.3, 0.3)))
    assert resp.status_code == 400


def test_job_rejects_other_bad_bodies(client, video_bytes):
    vid = upload(client, video_bytes).json()[0]["video_id"]
    bodies = [
        job_body([]),
        job_body([vid, vid]),
        job_body([vid], confidence=0.01),
        job_body([vid], confidence=0.99),
        job_body(["0" * 32]),
        {"nonsense": 1},
    ]
    for body in bodies:
        assert client.post("/api/jobs", json=body).status_code == 400, body


def test_model_name_not_in_allow_list_is_rejected(client, video_bytes):
    vid = upload(client, video_bytes).json()[0]["video_id"]
    for name in ("../../evil.pt", "yolo11x.pt", "yolo11s.pt "):
        resp = client.post("/api/jobs", json=job_body([vid], model_name=name))
        assert resp.status_code == 400, name


def test_models_endpoint_does_not_expose_weights_or_hash(client):
    response = client.get("/api/models")
    assert response.status_code == 200
    models = response.json()
    assert {item["id"] for item in models} == {"yolo11n.pt", "yolo11s.pt", "yolo11m.pt"}
    assert all(set(item) == {"id", "name", "classes", "available"} for item in models)


def test_api_accepts_only_ids_in_source_registry(runner, upload_dir, video_bytes, tmp_path):
    from visionflow.model_registry import ModelSpec
    from visionflow.models import VehicleClass

    weights = tmp_path / "traffic.pt"
    weights.write_bytes(b"fake")
    runner.source.registry = {"traffic-v1": ModelSpec(
        "traffic-v1", weights, "", {0: VehicleClass.car, 1: VehicleClass.bus,
        2: VehicleClass.truck, 3: VehicleClass.motorcycle},
        {0: "car", 1: "bus", 2: "truck", 3: "motorcycle"})}
    custom = make_client(runner, upload_dir)
    assert [item["id"] for item in custom.get("/api/models").json()] == ["traffic-v1"]
    vid = upload(custom, video_bytes).json()[0]["video_id"]
    for name in ("traffic.pt", "yolo11n.pt"):
        assert custom.post("/api/jobs", json=job_body([vid], model_name=name)).status_code == 400
    response = custom.post("/api/jobs", json=job_body([vid], model_name="traffic-v1"))
    assert response.status_code == 200


def test_registered_model_with_missing_weights_is_rejected_before_job(
    runner, upload_dir, video_bytes, tmp_path,
):
    from visionflow.model_registry import ModelSpec
    from visionflow.models import VehicleClass

    runner.source.registry = {"missing": ModelSpec(
        "missing", tmp_path / "absent.pt", "0" * 64,
        {0: VehicleClass.car, 1: VehicleClass.bus, 2: VehicleClass.truck,
         3: VehicleClass.motorcycle},
        {0: "car", 1: "bus", 2: "truck", 3: "motorcycle"})}
    custom = make_client(runner, upload_dir)
    vid = upload(custom, video_bytes).json()[0]["video_id"]
    response = custom.post("/api/jobs?lang=en", json=job_body([vid], model_name="missing"))
    assert response.status_code == 400
    assert "weights" in response.json()["detail"].lower()
    assert custom.get("/api/jobs").json() == []
    assert stored_files(upload_dir)


def test_detection_resolution_is_validated_and_stored(client, video_bytes):
    vid = upload(client, video_bytes).json()[0]["video_id"]
    for bad in (0, 320, 1000, 4096):
        resp = client.post("/api/jobs", json=job_body([vid], imgsz=bad))
        assert resp.status_code == 400, bad
    detail = client.post("/api/jobs?lang=en", json=job_body([vid], imgsz=1000)).json()["detail"]
    assert "960" in detail
    job_id = client.post("/api/jobs", json=job_body([vid], imgsz=960)).json()[0]["job_id"]
    assert wait_done(client, [job_id]) == ["DONE"]
    assert client.get(f"/api/jobs/{job_id}/result").json()["imgsz"] == 960


def test_each_video_uses_its_own_line(client, video_bytes):
    ids = [d["video_id"] for d in upload(client, video_bytes, names=("a.avi", "b.avi")).json()]
    body = {
        "videos": [
            {"video_id": ids[0], "line": [0.0, 0.5, 1.0, 0.5]},
            {"video_id": ids[1], "line": [1.0, 0.5, 0.0, 0.5]},
        ]
    }
    created = client.post("/api/jobs", json=body).json()
    assert [c["video_id"] for c in created] == ids
    job_ids = [c["job_id"] for c in created]
    assert wait_done(client, job_ids) == ["DONE", "DONE"]
    r0, r1 = (client.get(f"/api/jobs/{j}/result").json() for j in job_ids)
    assert r0["line"] == [0.0, 0.5, 1.0, 0.5]
    assert r1["line"] == [1.0, 0.5, 0.0, 0.5]
    assert r0["total_count"] == r1["total_count"] == 1
    assert r0["totals"] != r1["totals"]


def test_result_contains_total_text_and_flags(client, video_bytes):
    job_id = run_job(client, video_bytes)
    data = client.get(f"/api/jobs/{job_id}/result").json()
    assert data["job_id"] == job_id
    assert set(data["total_text"]) == {"tr", "en"}
    assert isinstance(data["flags"], list)
    status = client.get(f"/api/jobs/{job_id}").json()
    assert status["status"] == "DONE" and status["progress"] == 1.0
    assert [j["job_id"] for j in client.get("/api/jobs").json()] == [job_id]


def test_result_not_ready_is_409(runner, upload_dir, video_bytes):
    gate = threading.Event()
    runner.source.gate = gate
    client = make_client(runner, upload_dir)
    vid = upload(client, video_bytes).json()[0]["video_id"]
    job_id = client.post("/api/jobs", json=job_body([vid])).json()[0]["job_id"]
    try:
        for suffix in ("result", "video", "csv", "summary"):
            assert client.get(f"/api/jobs/{job_id}/{suffix}").status_code == 409
        assert runner.source.started.wait(TIMEOUT_S)
        assert client.delete(f"/api/jobs/{job_id}").status_code == 409
    finally:
        gate.set()
    assert wait_done(client, [job_id]) == ["DONE"]


def test_download_csv_and_video(client, video_bytes):
    job_id = run_job(client, video_bytes)
    csv = client.get(f"/api/jobs/{job_id}/csv")
    assert csv.status_code == 200
    assert csv.headers["content-disposition"].startswith("attachment")
    assert "clip.csv" in csv.headers["content-disposition"]
    video = client.get(f"/api/jobs/{job_id}/video")
    assert video.status_code == 200
    assert video.headers["content-disposition"].startswith("attachment")
    assert "clip_annotated.mp4" in video.headers["content-disposition"]
    assert len(video.content) > 0


def test_download_summary_csv(client, video_bytes):
    job_id = run_job(client, video_bytes)
    resp = client.get(f"/api/jobs/{job_id}/summary")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert resp.headers["content-disposition"].startswith("attachment")
    assert "clip_summary.csv" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"\xef\xbb\xbfmetrik,deger")
    csv_resp = client.get(f"/api/jobs/{job_id}/csv")
    assert csv_resp.content.startswith("﻿tür".encode())


def test_delete_job(client, video_bytes):
    job_id = run_job(client, video_bytes)
    assert client.delete(f"/api/jobs/{job_id}").status_code == 204
    assert client.get(f"/api/jobs/{job_id}").status_code == 404
    assert client.delete(f"/api/jobs/{job_id}").status_code == 404


@pytest.mark.parametrize(
    "locked", ["crossings.csv", "summary.csv", "annotated.mp4", "result.json", "job.json"]
)
def test_delete_job_with_locked_file_is_409_and_job_stays(
    client, video_bytes, monkeypatch, locked
):
    job_id = run_job(client, video_bytes)
    real_delete, real_rename = jobs._delete_path, jobs._rename

    def is_locked(path):
        return path.name.removesuffix(".deleting") == locked

    def delete(path):
        if is_locked(path):
            raise PermissionError("in use")
        real_delete(path)

    def rename(src, dst):
        if is_locked(src):
            raise PermissionError("in use")
        real_rename(src, dst)

    monkeypatch.setattr(jobs, "DELETE_DELAY_S", 0.0)
    monkeypatch.setattr(jobs, "_delete_path", delete)
    monkeypatch.setattr(jobs, "_rename", rename)
    en = client.delete(f"/api/jobs/{job_id}?lang=en")
    tr = client.delete(f"/api/jobs/{job_id}?lang=tr")
    assert en.status_code == tr.status_code == 409
    assert en.json()["detail"] == (
        "A file (the video or a CSV) is open in another program. Close it and try again."
    )
    assert tr.json()["detail"] == (
        "Bir dosya (video veya CSV) başka bir programda açık. Dosyayı kapatıp tekrar deneyin."
    )
    status = client.get(f"/api/jobs/{job_id}").json()
    assert status["status"] == "ERROR" and status["error"] == "deletion_pending"
    assert client.get(f"/api/jobs/{job_id}/result").status_code == 409
    video = client.get(f"/api/jobs/{job_id}/video")
    assert video.status_code == 409
    monkeypatch.undo()
    assert client.delete(f"/api/jobs/{job_id}").status_code == 204


def _stale_job_files(data):
    """Files of a QUEUED job of a running first instance (source, job.json, a temp file)."""
    vid, job_id = "a" * 32, "b" * 32
    source = data / "uploads" / vid / "v.avi"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"video")
    empty_upload = data / "uploads" / ("c" * 32)
    empty_upload.mkdir()  # an upload in progress
    folder = data / "outputs" / job_id
    folder.mkdir(parents=True)
    record = {"job_id": job_id, "video_name": "v", "line": [0, 0.5, 1, 0.5],
              "status": "QUEUED", "error": None, "created": 1.0, "source": str(source)}  # fmt: skip
    (folder / "job.json").write_text(json.dumps(record), encoding="utf-8")
    (folder / "annotated.raw.tmp.mp4").write_bytes(b"x")
    files = [source, folder / "job.json", folder / "annotated.raw.tmp.mp4"]
    return {p: p.read_bytes() for p in files}, empty_upload


def test_second_instance_on_the_same_data_dir_fails_without_touching_it(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", str(data))
    first = create_app(allowed_hosts=TEST_HOSTS)
    with TestClient(first):  # runs the lifespan; leaving it releases the lock
        before, empty_upload = _stale_job_files(data)
        with pytest.raises(paths.InstanceLockError) as info:
            create_app(allowed_hosts=TEST_HOSTS)
        message = str(info.value)
        assert str(data) in message and "already running" in message
        assert {p: p.read_bytes() for p in before} == before  # nothing loaded or swept
        assert empty_upload.is_dir()
    second = create_app(allowed_hosts=TEST_HOSTS)  # lock released: starts normally
    with TestClient(second):
        pass
    assert not empty_upload.exists()  # the second instance did its normal start-up sweep


def test_fully_explicit_paths_do_not_take_the_lock(runner, upload_dir, tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", str(data))
    held = paths.acquire_instance_lock(data)
    try:
        create_app(runner, upload_dir, allowed_hosts=TEST_HOSTS)
    finally:
        held.release()


def test_any_default_folder_takes_the_lock(runner, upload_dir, tmp_path, monkeypatch):
    """Explicit runner + default uploads, or default runner + explicit uploads, still use the
    shared data dir, so a second instance must be refused while the first one holds the lock."""
    data = tmp_path / "data"
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", str(data))
    held = paths.acquire_instance_lock(data)
    try:
        with pytest.raises(paths.InstanceLockError):
            create_app(runner, allowed_hosts=TEST_HOSTS)  # default upload dir
        with pytest.raises(paths.InstanceLockError):
            create_app(upload_dir=upload_dir, allowed_hosts=TEST_HOSTS)  # default runner
    finally:
        held.release()


def test_lock_is_released_when_the_app_body_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", str(tmp_path / "data"))
    app = create_app(allowed_hosts=TEST_HOSTS)
    with pytest.raises(RuntimeError, match="boom"):
        with TestClient(app):
            raise RuntimeError("boom")
    again = create_app(allowed_hosts=TEST_HOSTS)  # would raise InstanceLockError if still held
    with TestClient(again):
        pass


def test_lock_outlives_the_app_object_and_is_released_when_the_worker_ends(tmp_path, monkeypatch):
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", str(tmp_path / "data"))
    worker_done = threading.Event()
    monkeypatch.setattr(api.JobRunner, "worker_alive", lambda self: not worker_done.is_set())
    monkeypatch.setattr(
        api.JobRunner, "wait_for_worker", lambda self, timeout=None: worker_done.wait(timeout)
    )
    app = create_app(allowed_hosts=TEST_HOSTS)
    with TestClient(app):
        pass
    del app
    gc.collect()  # the app object is gone, the "worker" still runs: the lock must stay held
    with pytest.raises(paths.InstanceLockError):
        create_app(allowed_hosts=TEST_HOSTS)
    worker_done.set()  # the worker ends: the watcher releases the lock exactly once
    deadline = time.monotonic() + 5
    while True:
        try:
            again = create_app(allowed_hosts=TEST_HOSTS)
            break
        except paths.InstanceLockError:
            assert time.monotonic() < deadline, "lock was never released"
            time.sleep(0.02)
    with TestClient(again):
        pass


def test_delete_uploaded_video(client, video_bytes, upload_dir):
    vid = upload(client, video_bytes).json()[0]["video_id"]
    assert (upload_dir / vid).is_dir()
    assert client.delete(f"/api/videos/{vid}").status_code == 204
    assert not (upload_dir / vid).exists()
    assert client.get(f"/api/videos/{vid}/preview").status_code == 404
    assert client.delete(f"/api/videos/{vid}").status_code == 404
    assert client.post("/api/jobs", json=job_body([vid])).status_code == 400


def test_delete_submitted_video_is_409(runner, upload_dir, video_bytes):
    gate = threading.Event()
    runner.source.gate = gate
    client = make_client(runner, upload_dir)
    vid = upload(client, video_bytes).json()[0]["video_id"]
    job_id = client.post("/api/jobs", json=job_body([vid])).json()[0]["job_id"]
    try:
        assert client.delete(f"/api/videos/{vid}").status_code == 409
    finally:
        gate.set()
    assert wait_done(client, [job_id]) == ["DONE"]
    assert client.delete(f"/api/videos/{vid}").status_code == 409
    assert not (upload_dir / vid).exists()  # consumed: the empty folder is gone too


def test_startup_sweeps_old_uploads_and_temp_leftovers(tmp_path, upload_dir, video_bytes):
    old = upload_dir / ("a" * 32)
    old.mkdir(parents=True)
    (old / "v.avi").write_bytes(video_bytes)
    past = time.time() - 25 * 3600
    for path in (old / "v.avi", old):
        os.utime(path, (past, past))
    fresh = upload_dir / ("b" * 32)
    fresh.mkdir()
    (fresh / "v.avi").write_bytes(video_bytes)

    out = tmp_path / "out2"
    done_id = "c" * 32
    (out / done_id).mkdir(parents=True)
    record = {"job_id": done_id, "video_name": "x", "line": [0, 0.5, 1, 0.5],
              "status": "DONE", "error": None, "created": 1.0}  # fmt: skip
    (out / done_id / "job.json").write_text(json.dumps(record), encoding="utf-8")
    (out / done_id / "annotated.raw.tmp.mp4").write_bytes(b"x")
    second = JobRunner(out, FakeSource())
    try:
        make_client(second, upload_dir)
    finally:
        second.shutdown()
    assert not old.exists()
    assert fresh.is_dir()
    assert not (out / done_id / "annotated.raw.tmp.mp4").exists()
    assert (out / done_id / "job.json").exists()


def test_job_status_has_phase(client, video_bytes):
    job_id = run_job(client, video_bytes)
    status = client.get(f"/api/jobs/{job_id}").json()
    assert "phase" in status and status["phase"] is None
    assert client.get("/api/jobs").json()[0]["phase"] is None


def test_system_endpoint_reports_default_model(client, monkeypatch):
    monkeypatch.setattr(api, "_cuda_available", lambda: False)
    assert client.get("/api/system").json() == {"cuda": False, "default_model": "yolo11n.pt"}
    monkeypatch.setattr(api, "_cuda_available", lambda: True)
    assert client.get("/api/system").json() == {"cuda": True, "default_model": "yolo11s.pt"}


def test_cuda_check_uses_torch_lazily_and_survives_missing_torch(monkeypatch):
    fake = types.ModuleType("torch")
    fake.cuda = types.SimpleNamespace(is_available=lambda: True)
    monkeypatch.setitem(sys.modules, "torch", fake)
    api._cuda_available.cache_clear()
    try:
        assert api._cuda_available() is True
        api._cuda_available.cache_clear()
        monkeypatch.setitem(sys.modules, "torch", None)  # import torch -> ImportError
        assert api._cuda_available() is False
        api._cuda_available.cache_clear()
        broken = types.ModuleType("torch")
        broken.cuda = types.SimpleNamespace(is_available=lambda: 1 / 0)
        monkeypatch.setitem(sys.modules, "torch", broken)
        assert api._cuda_available() is False
    finally:
        api._cuda_available.cache_clear()


def test_post_jobs_default_model_is_unchanged(client, video_bytes, monkeypatch):
    monkeypatch.setattr(api, "_cuda_available", lambda: False)
    vid = upload(client, video_bytes).json()[0]["video_id"]
    job_id = client.post("/api/jobs", json=job_body([vid])).json()[0]["job_id"]
    assert wait_done(client, [job_id]) == ["DONE"]
    assert client.get(f"/api/jobs/{job_id}/result").json()["model_name"] == "yolo11s.pt"


def test_default_hosts_exclude_testserver(runner, upload_dir):
    assert "testserver" not in api.DEFAULT_ALLOWED_HOSTS
    app = create_app(runner, upload_dir)
    assert TestClient(app).get("/api/health").status_code == 403
    local = TestClient(app, base_url="http://127.0.0.1:8000")
    assert local.get("/api/health").status_code == 200


def test_default_folders_come_from_the_data_dir(runner, tmp_path, video_bytes, monkeypatch):
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app(runner, allowed_hosts=TEST_HOSTS)) as client:
        vid = upload(client, video_bytes).json()[0]["video_id"]
        assert (tmp_path / "data" / "uploads" / vid).is_dir()
    default = api._default_runner()
    try:
        assert default.output_root == tmp_path / "data" / "outputs"
        assert default.output_root.is_dir()
    finally:
        default.shutdown()


def test_unknown_or_malformed_ids_are_rejected(client):
    bad = ["xyz", "..", "0" * 31, "G" * 32, "A" * 32, "..%2F..%2Fx"]
    for bid in bad:
        for path in (
            f"/api/videos/{bid}/preview",
            f"/api/jobs/{bid}",
            f"/api/jobs/{bid}/result",
            f"/api/jobs/{bid}/video",
            f"/api/jobs/{bid}/csv",
            f"/api/jobs/{bid}/summary",
        ):
            assert client.get(path).status_code in (400, 404), path
        assert client.delete(f"/api/jobs/{bid}").status_code in (400, 404, 405)
        assert client.delete(f"/api/videos/{bid}").status_code in (400, 404, 405)
    unknown = "0" * 32
    assert client.get(f"/api/videos/{unknown}/preview").status_code == 404
    assert client.delete(f"/api/videos/{unknown}").status_code == 404
    assert client.delete("/api/videos/" + "A" * 32).status_code == 400
    assert client.get(f"/api/jobs/{unknown}").status_code == 404
    assert client.post("/api/jobs", json=job_body(["../x"])).status_code == 400


def test_errors_follow_lang_query_param(client, video_bytes):
    def post(url="/api/videos", **kw):
        files = [("files", ("a.txt", video_bytes, "text/plain"))]
        return client.post(url, files=files, **kw).json()["detail"]

    tr = post()
    en = post("/api/videos?lang=en")
    from_header = post(headers={"Accept-Language": "en-US,en;q=0.9"})
    query_wins = post("/api/videos?lang=tr", headers={"Accept-Language": "en"})
    assert tr != en
    assert en == from_header
    assert query_wins == tr
    assert "nsupported" in en


def test_upload_body_over_total_cap_is_rejected_with_413(runner, upload_dir, monkeypatch):
    monkeypatch.setattr(api, "_stream_to_disk", _must_not_run)
    client = make_client(runner, upload_dir, max_upload_bytes=1024)
    cap = 1024 * 5 + 1024 * 1024
    resp = client.post(
        "/api/videos",
        content=b"x",
        headers={"Content-Length": str(cap + 1), "Content-Type": "multipart/form-data"},
    )
    assert resp.status_code == 413
    assert stored_files(upload_dir) == [] and not upload_dir.exists()


def test_upload_without_content_length_is_capped_while_streaming(
    runner, upload_dir, monkeypatch
):
    monkeypatch.setattr(api, "_stream_to_disk", _must_not_run)
    client = make_client(runner, upload_dir, max_upload_bytes=1024)
    boundary = "bnd"
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="a.avi"\r\n'
        "Content-Type: video/x-msvideo\r\n\r\n"
    ).encode()
    sent = 0

    def body():
        nonlocal sent
        yield head
        for _ in range(5 * 1024 + 8):  # 1 KiB pieces, past 5 KiB + 1 MiB
            sent += 1024
            yield b"y" * 1024
        yield f"\r\n--{boundary}--\r\n".encode()

    resp = client.post(
        "/api/videos",
        content=body(),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    assert resp.status_code == 413
    assert stored_files(upload_dir) == []
    assert "content-length" not in resp.request.headers


def test_same_video_id_cannot_be_submitted_twice(runner, upload_dir, video_bytes):
    gate = threading.Event()
    runner.source.gate = gate
    client = make_client(runner, upload_dir)
    vid = upload(client, video_bytes).json()[0]["video_id"]
    other = upload(client, video_bytes, names=("o.avi",)).json()[0]["video_id"]
    try:
        first = client.post("/api/jobs", json=job_body([vid]))
        assert first.status_code == 200
        job_id = first.json()[0]["job_id"]
        # Mixing a used and a fresh id: rejected whole, the fresh id stays usable.
        assert client.post("/api/jobs", json=job_body([other, vid])).status_code == 409
        assert client.post("/api/jobs", json=job_body([vid])).status_code == 409
        assert [j["job_id"] for j in client.get("/api/jobs").json()] == [job_id]
    finally:
        gate.set()
    assert wait_done(client, [job_id]) == ["DONE"]
    second = client.post("/api/jobs", json=job_body([other]))
    assert second.status_code == 200
    assert wait_done(client, [second.json()[0]["job_id"]]) == ["DONE"]


def test_failed_batch_can_be_resubmitted(runner, upload_dir, video_bytes, monkeypatch):
    client = make_client(runner, upload_dir)
    ids = [r["video_id"] for r in upload(client, video_bytes, names=("a.avi", "b.avi")).json()]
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
    first = client.post("/api/jobs?lang=en", json=job_body(ids))
    assert first.status_code == 503
    assert client.get("/api/jobs").json() == []
    assert len(stored_files(upload_dir)) == 2

    monkeypatch.setattr(jobs, "_write_json", real_write)
    second = client.post("/api/jobs", json=job_body(ids))
    assert second.status_code == 200
    assert [item["video_id"] for item in second.json()] == ids
    assert wait_done(client, [item["job_id"] for item in second.json()]) == ["DONE", "DONE"]
