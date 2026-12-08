import hashlib
import sys
import types

import pytest

from eval.detection import evaluate_detection
from visionflow.model_registry import ModelSpec
from visionflow.models import VehicleClass


def test_detection_eval_uses_model_class_ids(tmp_path, monkeypatch):
    weights = tmp_path / "custom.pt"
    weights.write_bytes(b"fake")
    model = ModelSpec("custom", weights, hashlib.sha256(b"fake").hexdigest(),
                      {0: VehicleClass.car, 1: VehicleClass.bus,
                       2: VehicleClass.truck, 3: VehicleClass.motorcycle},
                      {0: "car", 1: "bus", 2: "truck", 3: "motorcycle"})
    dataset = tmp_path / "dataset.yaml"
    dataset.write_text("path: .\nnames: [car, bus, truck, motorcycle]\n", encoding="utf-8")

    class FakeYOLO:
        def __init__(self, path):
            assert path == str(weights)
            self.names = model.names

        def val(self, **kwargs):
            assert kwargs["classes"] == [0, 1, 2, 3]
            return types.SimpleNamespace(box=types.SimpleNamespace(
                ap_class_index=[0, 1, 2, 3], ap50=[.9, .8, .7, .6],
                ap=[.5, .4, .3, .2]))

    monkeypatch.setitem(sys.modules, "ultralytics", types.SimpleNamespace(YOLO=FakeYOLO))
    report = evaluate_detection(model, dataset, tmp_path / "out", imgsz=640)
    assert report["by_class"]["truck"]["ap50"] == .7
    assert report["by_class"]["motorcycle"]["ap50_95"] == .2
    assert report["macro_map50"] is None
    assert report["by_class"]["bicycle"]["ap50"] is None


def test_canonical_labels_are_rejected_for_coco_ids(tmp_path):
    weights = tmp_path / "coco.pt"
    weights.write_bytes(b"fake")
    model = ModelSpec("coco", weights, hashlib.sha256(b"fake").hexdigest(),
                      {2: VehicleClass.car, 3: VehicleClass.motorcycle,
                       5: VehicleClass.bus, 7: VehicleClass.truck},
                      {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"})
    dataset = tmp_path / "dataset.yaml"
    dataset.write_text("path: .\nnames: [car, bus, truck, motorcycle]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="class ids"):
        evaluate_detection(model, dataset, tmp_path / "out", imgsz=640)
