"""Frame-level detection validation on independently labeled YOLO datasets."""

import statistics
from pathlib import Path

import yaml

from visionflow.model_registry import ModelSpec, resolve_model, validate_names
from visionflow.models import VehicleClass


def evaluate_detection(
    model: ModelSpec, dataset_yaml: Path, output_dir: Path, *, imgsz: int
) -> dict[str, object]:
    if not Path(dataset_yaml).is_file():
        raise ValueError("local detection dataset YAML missing")
    resolve_model(model.model_id, {model.model_id: model})
    dataset = yaml.safe_load(Path(dataset_yaml).read_text(encoding="utf-8"))
    raw_names = dataset.get("names") if isinstance(dataset, dict) else None
    if isinstance(raw_names, list):
        dataset_names = dict(enumerate(raw_names))
    elif isinstance(raw_names, dict):
        dataset_names = {int(k): v for k, v in raw_names.items()}
    else:
        raise ValueError("detection dataset needs explicit class ids and names")
    if any(dataset_names.get(i) != model.names[i] for i in model.class_map):
        raise ValueError("dataset class ids must match model class ids before AP")
    if len(set(model.class_map.values())) != len(model.class_map):
        raise ValueError("detection AP requires one model id per target class")
    from ultralytics import YOLO

    detector = YOLO(str(model.weights))
    validate_names(model, detector.names)
    metrics = detector.val(
        data=str(dataset_yaml),
        imgsz=imgsz,
        classes=list(model.class_map),
        project=str(output_dir),
        name="detection",
        exist_ok=True,
        verbose=False,
    )
    box = metrics.box
    by_id = {
        int(class_id): (float(ap50), float(ap))
        for class_id, ap50, ap in zip(box.ap_class_index, box.ap50, box.ap, strict=True)
    }
    by_class = {}
    for class_id, target in model.class_map.items():
        values = by_id.get(class_id)
        by_class[target.value] = {
            "ap50": values[0] if values else None,
            "ap50_95": values[1] if values else None,
        }
    for cls in VehicleClass:
        by_class.setdefault(cls.value, {"ap50": None, "ap50_95": None})
    present = [row for row in by_class.values() if row["ap50"] is not None]
    return {
        "by_class": by_class,
        "dataset_class_ids": {str(i): dataset_names[i] for i in model.class_map},
        "macro_map50": statistics.mean(row["ap50"] for row in present)
        if len(present) == len(VehicleClass)
        else None,
        "macro_map50_95": statistics.mean(row["ap50_95"] for row in present)
        if len(present) == len(VehicleClass)
        else None,
        "evaluated_class_count": len(present),
    }
