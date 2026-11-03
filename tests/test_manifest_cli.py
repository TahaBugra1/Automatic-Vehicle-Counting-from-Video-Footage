import hashlib
import json

from eval import evaluate


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_batch_failure_is_visible(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    video = source / "video.avi"
    annotation = source / "reference.json"
    video.write_bytes(b"video")
    annotation.write_text("{}", encoding="utf-8")
    rows = []
    for name in ("good", "bad"):
        rows.append({"sequence_id": name, "camera_group": name, "source_id": name,
                     "split": "val", "scope": "four_class", "video_path": "source/video.avi",
                     "annotation_path": "source/reference.json", "video_sha256": _sha(video),
                     "annotation_sha256": _sha(annotation), "fps": 25, "width": 64,
                     "height": 48, "line": [0.1, 0.5, 0.9, 0.5], "conditions": [],
                     "permission": "local test"})
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema_version": 1, "sequences": rows}), encoding="utf-8")
    protocol = tmp_path / "protocol.json"
    protocol.write_text(json.dumps({"max_time_s": 0.6, "min_mean_iou": 0.5,
                                    "frozen": True}), encoding="utf-8")
    weights = tmp_path / "model.pt"
    weights.write_bytes(b"fake")
    from visionflow.model_registry import ModelSpec
    from visionflow.models import VehicleClass

    model = ModelSpec("local", weights, _sha(weights),
                      {0: VehicleClass.car, 1: VehicleClass.bus,
                       2: VehicleClass.truck, 3: VehicleClass.motorcycle},
                      {0: "car", 1: "bus", 2: "truck", 3: "motorcycle"})
    monkeypatch.setattr(evaluate, "default_registry", lambda: {"local": model})

    def fake_run(sequence, *args, **kwargs):
        if sequence.sequence_id == "bad":
            raise RuntimeError("sequence failed")
        return {"status": "COMPLETE", "score": {"sequence_id": "good", "scope": "four_class",
            "gt_count": 0, "system_count": 0, "tp": 0, "fp": 0, "fn": 0,
            "by_class": {}, "unresolved_count": 0, "classless_reference_count": 0}}

    monkeypatch.setattr(evaluate, "run_experiment", fake_run)
    report = evaluate.run_manifest(manifest, protocol, tmp_path / "out", ["local"], split="val")
    assert report["status"] == "INCOMPLETE"
    assert report["failed_sequences"] == ["bad"]
    assert set(report["sequences"]) == {"good", "bad"}
