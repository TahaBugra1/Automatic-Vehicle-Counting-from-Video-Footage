import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from eval.deadline_baseline import run_baseline, trim_xml


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture_selection(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    xml = inputs / "clip.xml"
    xml.write_text('<sequence name="s"><frame num="1"><target_list/></frame></sequence>')
    clips = []
    for name in ("one", "two"):
        video = inputs / (name + ".avi")
        video.write_bytes(b"video" + name.encode())
        clips.append(
            {
                "id": name,
                "source_id": name,
                "camera_group": name,
                "video_path": str(video),
                "annotation_path": str(xml),
                "video_sha256": digest(video),
                "annotation_sha256": digest(xml),
                "frame_start": 100,
                "frame_end": 101,
                "fps": 25,
                "width": 64,
                "height": 48,
                "line": [0.05, 0.65, 0.95, 0.65],
            }
        )
    models = []
    for name in ("nano", "small"):
        weights = inputs / (name + ".pt")
        weights.write_bytes(name.encode())
        models.append({"id": name, "weights": str(weights), "sha256": digest(weights)})
    selection = tmp_path / "selection.json"
    selection.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "clips": clips,
                "models": models,
                "confidence": 0.25,
                "imgsz": 640,
            }
        )
    )
    return selection


def fake_worker(request):
    data = json.loads(request.read_text(encoding="utf-8"))
    out = Path(data["out_dir"])
    (out / "metadata.json").write_text("{}")
    (out / "tracks.jsonl").write_text('{"frame":0,"detections":[]}\n')
    (out / "events.jsonl").write_text("")
    (out / "repeat.json").write_text(json.dumps({"elapsed_s": 1.0}))


def test_trim_xml_preserves_source_and_uses_zero_based_clip_offset(tmp_path):
    source = tmp_path / "source.xml"
    source.write_text(
        '<sequence name="s"><ignored_region/><frame num="100"/>'
        '<frame num="101"/><frame num="111"/><frame num="112"/></sequence>'
    )
    before = source.read_bytes()
    dest = tmp_path / "trim.xml"
    trim_xml(source, 100, 111, dest)
    assert [int(f.get("num")) for f in ET.parse(dest).getroot().findall("frame")] == [1, 11]
    assert source.read_bytes() == before
    with pytest.raises(ValueError):
        trim_xml(source, 100, 111, dest)


def test_models_share_settings_and_cached_artifacts_prevent_reinference(tmp_path):
    selection = fixture_selection(tmp_path)
    calls = []

    def runner(path):
        calls.append(json.loads(path.read_text(encoding="utf-8")))
        fake_worker(path)

    out = tmp_path / "output"
    report = run_baseline(selection, out, runner=runner)
    assert len(calls) == 4
    assert {(r["confidence"], r["imgsz"], tuple(r["line"])) for r in calls} == {
        (0.25, 640, (0.05, 0.65, 0.95, 0.65))
    }
    assert json.loads(report.read_text(encoding="utf-8"))["status"] == "DIAGNOSTIC"
    run_baseline(selection, out, runner=runner)
    assert len(calls) == 4
    marker = json.loads(report.read_text(encoding="utf-8"))["runs"][0]
    (Path(marker["output_dir"]) / "tracks.jsonl").write_text("broken")
    run_baseline(selection, out, runner=runner)
    assert len(calls) == 5
    run_baseline(selection, out, runner=runner)
    assert len(calls) == 5


def test_one_failed_clip_remains_visible_and_does_not_remove_successes(tmp_path):
    selection = fixture_selection(tmp_path)

    def runner(path):
        if json.loads(path.read_text(encoding="utf-8"))["sequence_id"] == "one":
            raise RuntimeError("deliberate failure")
        fake_worker(path)

    report = json.loads(
        run_baseline(selection, tmp_path / "output", runner=runner).read_text(encoding="utf-8")
    )
    assert len(report["runs"]) == 4
    assert sum(r["status"] == "ERROR" for r in report["runs"]) == 2
    assert sum(r["status"] == "DIAGNOSTIC" for r in report["runs"]) == 2
    assert report["status"] == "INCOMPLETE"


def test_changed_inputs_and_source_output_overlap_are_rejected(tmp_path):
    selection = fixture_selection(tmp_path)
    with pytest.raises(ValueError):
        run_baseline(selection, tmp_path / "inputs", runner=fake_worker)
    data = json.loads(selection.read_text(encoding="utf-8"))
    Path(data["models"][0]["weights"]).write_bytes(b"changed")
    report = json.loads(
        run_baseline(selection, tmp_path / "output", runner=fake_worker).read_text(encoding="utf-8")
    )
    assert sum(row["status"] == "ERROR" for row in report["runs"]) == 2
    assert sum(row["status"] == "DIAGNOSTIC" for row in report["runs"]) == 2


def test_incomplete_video_evidence_never_gets_verified_marker(tmp_path):
    selection = fixture_selection(tmp_path)
    data = json.loads(selection.read_text(encoding="utf-8"))
    data["clips"][0]["frame_end"] = 102
    selection.write_text(json.dumps(data))
    report = json.loads(
        run_baseline(selection, tmp_path / "output", runner=fake_worker).read_text(encoding="utf-8")
    )
    bad = [r for r in report["runs"] if r["clip_id"] == "one"]
    assert all(r["status"] == "ERROR" for r in bad)
    assert all(not (Path(r["output_dir"]) / "verified.json").exists() for r in bad)


@pytest.mark.parametrize("name", ["summary.json", "summary.pending.json"])
def test_selection_cannot_be_overwritten_by_report(tmp_path, name):
    selection = fixture_selection(tmp_path)
    out = tmp_path / "output"
    out.mkdir()
    protected = out / name
    protected.write_bytes(selection.read_bytes())
    before = protected.read_bytes()
    with pytest.raises(ValueError, match="selection"):
        run_baseline(protected, out, runner=fake_worker)
    assert protected.read_bytes() == before


def test_missing_clip_is_error_while_healthy_clips_still_run(tmp_path):
    selection = fixture_selection(tmp_path)
    data = json.loads(selection.read_text(encoding="utf-8"))
    Path(data["clips"][0]["video_path"]).unlink()
    report = json.loads(
        run_baseline(selection, tmp_path / "output", runner=fake_worker).read_text(encoding="utf-8")
    )
    assert sum(r["status"] == "ERROR" for r in report["runs"]) == 2
    assert sum(r["status"] == "DIAGNOSTIC" for r in report["runs"]) == 2


def test_pipeline_and_wall_timing_are_distinct(tmp_path):
    selection = fixture_selection(tmp_path)
    report = json.loads(
        run_baseline(selection, tmp_path / "output", runner=fake_worker).read_text(encoding="utf-8")
    )
    assert report["batch_wall_s"] >= 0
    for row in report["runs"]:
        assert "end_to_end_fps" not in row
        assert row["pipeline_fps"] == 1
        assert row["worker_wall_s"] >= 0
