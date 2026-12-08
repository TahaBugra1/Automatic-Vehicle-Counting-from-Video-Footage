import csv
import json
import threading

import pytest
from fakes import LINE, TEST_HOSTS, FakeSource, make_video, wait_finished
from fastapi.testclient import TestClient

from visionflow.api import create_app
from visionflow.export import CROSSING, CSV_COLUMNS, CSV_ENCODING, MISSED
from visionflow.job_storage import valid_completion, write_completion
from visionflow.jobs import JobRunner, JobStatus
from visionflow.models import Direction
from visionflow.pipeline import ProcessOptions
from visionflow.reporting import read_crossing_rows, render_html_report


def csv_file(tmp_path, rows):
    path = tmp_path / "crossings.csv"
    with path.open("w", encoding=CSV_ENCODING, newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(CSV_COLUMNS)
        writer.writerows(rows)
    return path


def sample_rows(tmp_path):
    return read_crossing_rows(
        csv_file(
            tmp_path,
            [
                [CROSSING, "clip", 0, "0.00", 1, "car", Direction.ONE.value, "<b>flag</b>", "0.90"],
                [MISSED, "clip", "", "2.00", 3, "", "", "missed", ""],
            ],
        )
    )


def result_data():
    return {
        "video_name": "<script>alert(1)</script>",
        "line": [0, 0.5, 1, 0.5],
        "model_name": "yolo11s.pt",
        "imgsz": 960,
        "fps": 25,
        "duration_s": 61,
        "processing_fps": 12,
        "total_count": 1,
        "totals": {Direction.ONE.value: 1},
        "by_class": {"car": 1},
        "reliability": "LOW",
        "too_many": 0,
        "too_few": 1,
        "flags": [{"track_id": 3, "time_s": 2, "kind": "<b>kind</b>", "detail": "<img src=x>"}],
    }


def test_report_escapes_dynamic_values_and_is_offline(tmp_path):
    html = render_html_report(result_data(), sample_rows(tmp_path), "en")
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<img src=x>" not in html and "&lt;img src=x&gt;" in html
    assert "<b>flag</b>" not in html and "&lt;b&gt;flag&lt;/b&gt;" in html
    assert 'lang="en"' in html
    assert "Not available" in html and "not a guarantee of accuracy" in html
    assert "<svg" in html and "@media print" in html
    assert "<script " not in html and 'src="http' not in html and 'href="http' not in html
    assert "Minute" in html and "Crossing events" in html


def test_report_empty_legacy_and_missed_rows(tmp_path):
    assert len(sample_rows(tmp_path)) == 1
    data = result_data()
    data.update(total_count=0, by_class={}, totals={}, flags=[], duration_s=0)
    html = render_html_report(data, [], "tr")
    assert 'lang="tr"' in html and "Veri mevcut" in html
    assert "ge\u00e7i\u015f" in html.lower()
    assert "0" in html


@pytest.mark.parametrize(
    "change",
    [
        {"total_count": 2},
        {"by_class": {"truck": 1}},
        {"totals": {Direction.TWO.value: 1}},
        {"class_timeline": [{"minute": 0, "car": 2, "bus": 0, "truck": 0, "motorcycle": 0}]},
    ],
)
def test_inconsistent_report_data_is_rejected(tmp_path, change):
    data = result_data()
    data.update(change)
    with pytest.raises(ValueError):
        render_html_report(data, sample_rows(tmp_path), "en")


@pytest.mark.parametrize(
    "contents",
    [
        "bad,header\n1,2\n",
        ",".join(CSV_COLUMNS) + "\n",
    ],
)
def test_csv_schema_is_checked(tmp_path, contents):
    path = tmp_path / "bad.csv"
    path.write_text(contents, encoding=CSV_ENCODING)
    if contents.startswith("bad"):
        with pytest.raises(ValueError):
            read_crossing_rows(path)
    else:
        assert read_crossing_rows(path) == []


def test_csv_invalid_crossing_is_rejected(tmp_path):
    path = csv_file(
        tmp_path,
        [
            [CROSSING, "clip", 0, "nan", 1, "car", Direction.ONE.value, "", ".9"],
        ],
    )
    with pytest.raises(ValueError):
        read_crossing_rows(path)


@pytest.fixture
def completed_job(tmp_path):
    runner = JobRunner(tmp_path / "out", FakeSource(), source_root=tmp_path)
    client = TestClient(create_app(runner, tmp_path / "uploads", allowed_hosts=TEST_HOSTS))
    video = make_video(tmp_path / "source.avi")
    job_id = runner.submit(video, "clip.avi", LINE, ProcessOptions())
    assert wait_finished(runner, [job_id])[0].status == JobStatus.DONE
    yield client, runner, job_id, tmp_path / "out" / job_id
    runner.shutdown()


def test_report_tr_en_download_and_unchanged_completion(completed_job):
    client, _runner, job_id, folder = completed_job
    before = (folder / "complete.json").read_bytes()
    for lang in ["tr", "en"]:
        response = client.get(f"/api/jobs/{job_id}/report?lang={lang}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")
        assert "clip_report.html" in response.headers["content-disposition"]
        assert f'lang="{lang}"' in response.text
    assert (folder / "complete.json").read_bytes() == before
    assert valid_completion(folder, job_id)
    assert not (folder / "report.html").exists()


def test_report_legacy_result_works(completed_job):
    client, _runner, job_id, folder = completed_job
    data = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    data.pop("track_count", None)
    data.pop("class_timeline", None)
    (folder / "result.json").write_text(json.dumps(data), encoding="utf-8")
    write_completion(folder, job_id)
    response = client.get(f"/api/jobs/{job_id}/report?lang=en")
    assert response.status_code == 200 and "Not available" in response.text


@pytest.mark.parametrize(
    "file,corrupt,status",
    [
        ("crossings.csv", False, 410),
        ("result.json", False, 410),
        ("crossings.csv", True, 500),
        ("result.json", True, 500),
    ],
)
def test_report_missing_or_corrupt_files(completed_job, file, corrupt, status):
    client, _runner, job_id, folder = completed_job
    if corrupt:
        (folder / file).write_text("corrupt", encoding="utf-8")
    else:
        (folder / file).unlink()
    assert client.get(f"/api/jobs/{job_id}/report").status_code == status


def test_report_requires_completed_job(tmp_path):
    gate = threading.Event()
    runner = JobRunner(tmp_path / "out", FakeSource(gate), source_root=tmp_path)
    try:
        client = TestClient(create_app(runner, tmp_path / "uploads", allowed_hosts=TEST_HOSTS))
        job = runner.submit(make_video(tmp_path / "run.avi"), "run.avi", LINE, ProcessOptions())
        assert client.get(f"/api/jobs/{job}/report").status_code == 409
        assert client.get("/api/jobs/invalid/report").status_code == 400
        assert client.get(f"/api/jobs/{'0' * 32}/report").status_code == 404
        gate.set()
        wait_finished(runner, [job])
        assert client.delete(f"/api/jobs/{job}").status_code == 204
        assert client.get(f"/api/jobs/{job}/report").status_code == 404
    finally:
        gate.set()
        runner.shutdown()


@pytest.mark.parametrize("legacy", [False, True])
def test_rounded_csv_time_does_not_move_crossing_to_next_minute(tmp_path, monkeypatch, legacy):
    import visionflow.reporting as reporting

    data = result_data()
    data.update(
        fps=30.001,
        timeline=[
            {"minute": 0, "one": 1, "two": 0},
            {"minute": 1, "one": 0, "two": 0},
        ],
    )
    data["class_timeline"] = [
        {"minute": i, "car": int(i == 0), "bus": 0, "truck": 0, "motorcycle": 0} for i in range(2)
    ]
    if legacy:
        data.pop("class_timeline")
    rows = read_crossing_rows(
        csv_file(
            tmp_path,
            [
                [CROSSING, "clip", 1800, "60.00", 1, "car", Direction.ONE.value, "", ".90"],
            ],
        )
    )
    charts = {}
    chart = reporting._chart

    def capture(bins, series, title, text):
        charts[title] = bins
        return chart(bins, series, title, text)

    monkeypatch.setattr(reporting, "_chart", capture)
    reporting.render_html_report(data, rows, "en")
    assert charts["Crossings per minute"][0]["one"] == 1
    assert charts["Crossings per minute"][1]["one"] == 0
    assert charts["Classes per minute"][0]["car"] == 1


@pytest.mark.parametrize("field", ["timeline", "class_timeline"])
def test_contradictory_per_minute_counts_are_rejected(tmp_path, field):
    data = result_data()
    if field == "timeline":
        data[field] = [
            {"minute": 0, "one": 0, "two": 0},
            {"minute": 1, "one": 1, "two": 0},
        ]
    else:
        data[field] = [
            {"minute": i, "car": int(i == 1), "bus": 0, "truck": 0, "motorcycle": 0}
            for i in range(2)
        ]
    with pytest.raises(ValueError):
        render_html_report(data, sample_rows(tmp_path), "en")


def test_known_flag_reasons_and_uncounted_status_are_localized(tmp_path):
    from visionflow.suspicion import FlagKind

    data = result_data()
    data["flags"] = [
        {
            "kind": FlagKind.MISSED.value,
            "counted": False,
            "detail": "recorded detail",
            "track_id": 2,
            "time_s": 2,
        },
    ]
    rows = sample_rows(tmp_path)
    rows[0]["flags"] = FlagKind.WEAK.value
    html = render_html_report(data, rows, "en")
    assert "Possibly missed vehicle" in html
    assert "Weak detection" in html
    assert "Not included in count" in html
    assert FlagKind.MISSED.value not in html and FlagKind.WEAK.value not in html


def test_deletion_before_report_result_lookup_is_not_corruption(completed_job, monkeypatch):
    client, runner, job_id, _folder = completed_job

    def deleted(_job_id):
        raise KeyError(_job_id)

    monkeypatch.setattr(runner, "result", deleted)
    response = client.get(f"/api/jobs/{job_id}/report?lang=en")
    assert response.status_code == 404


def test_deletion_after_report_render_uses_the_existing_snapshot(completed_job, monkeypatch):
    import visionflow.api as api

    client, runner, job_id, _folder = completed_job
    render = api.render_html_report

    def deleted_after_render(*args):
        html = render(*args)
        runner.delete(job_id)
        return html

    monkeypatch.setattr(api, "render_html_report", deleted_after_render)
    response = client.get(f"/api/jobs/{job_id}/report?lang=en")
    assert response.status_code == 200
    assert "clip_report.html" in response.headers["content-disposition"]


def test_deletion_during_completion_validation_returns_not_found(completed_job, monkeypatch):
    import visionflow.api as api

    client, runner, job_id, _folder = completed_job
    validate = api.valid_completion

    def deleted_during_validation(folder, jid):
        runner.delete(jid)
        return validate(folder, jid)

    monkeypatch.setattr(api, "valid_completion", deleted_during_validation)
    response = client.get(f"/api/jobs/{job_id}/report?lang=en")
    assert response.status_code == 404
