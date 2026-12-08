"""Five-class crossing metrics and acceptance decision."""

from collections import defaultdict

from visionflow.models import VehicleClass

from .dataset import DatasetManifest
from .events import EvalEvent
from .matching import MatchResult


def score_events(
    pred: list[EvalEvent], gt: list[EvalEvent], matches: MatchResult
) -> dict[str, object]:
    pmap = {event.event_id: event for event in pred}
    gmap = {event.event_id: event for event in gt}
    if len(pmap) != len(pred) or len(gmap) != len(gt):
        raise ValueError("duplicate event id")
    if any(pid not in pmap or gid not in gmap for pid, gid in matches.pairs.items()):
        raise ValueError("match refers to unknown event")
    if len(set(matches.pairs.values())) != len(matches.pairs):
        raise ValueError("reference event matched twice")
    classes = [cls.value for cls in VehicleClass]
    by_class = {name: {"support": 0, "tp": 0, "fp": 0, "fn": 0} for name in classes}
    confusion = {actual: {predicted: 0 for predicted in classes} for actual in classes}
    for item in gt:
        if item.cls is not None:
            by_class[item.cls.value]["support"] += 1
    for pid, gid in matches.pairs.items():
        predicted, actual = pmap[pid].cls, gmap[gid].cls
        if predicted is not None and actual is not None:
            confusion[actual.value][predicted.value] += 1
        if predicted == actual and actual is not None:
            by_class[actual.value]["tp"] += 1
        else:
            if predicted is not None:
                by_class[predicted.value]["fp"] += 1
            if actual is not None:
                by_class[actual.value]["fn"] += 1
    matched_pred = set(matches.pairs)
    matched_gt = set(matches.pairs.values())
    for item in pred:
        if item.event_id not in matched_pred and item.cls is not None:
            by_class[item.cls.value]["fp"] += 1
    for item in gt:
        if item.event_id not in matched_gt and item.cls is not None:
            by_class[item.cls.value]["fn"] += 1
    for row in by_class.values():
        row["precision"] = _ratio(row["tp"], row["tp"] + row["fp"])
        row["recall"] = _ratio(row["tp"], row["support"])
        row["f1"] = _f1(row["precision"], row["recall"])
    count_error = abs(len(pred) - len(gt)) / len(gt) if gt else None
    return {
        "gt_count": len(gt),
        "system_count": len(pred),
        "tp": len(matches.pairs),
        "fp": len(pred) - len(matches.pairs),
        "fn": len(gt) - len(matches.pairs),
        "precision": _ratio(len(matches.pairs), len(pred)),
        "recall": _ratio(len(matches.pairs), len(gt)),
        "count_error": count_error,
        "by_class": by_class,
        "confusion": confusion,
        "missed_by_class": {name: row["fn"] for name, row in by_class.items()},
        "extra_by_class": {name: row["fp"] for name, row in by_class.items()},
        "unresolved_count": len(matches.unresolved),
        "classless_reference_count": sum(item.cls is None for item in gt),
    }


def _ratio(num: int, den: int) -> float | None:
    return num / den if den else None


def _f1(precision: float | None, recall: float | None) -> float | None:
    if recall == 0:
        return 0.0
    if precision is None or recall is None:
        return None
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def acceptance_report(
    sequence_scores: list[dict[str, object]],
    manifest: DatasetManifest,
    *,
    failed_sequences: list[str],
    expected_sequences: list[str],
) -> dict[str, object]:
    reasons: list[str] = []
    by_id = {str(row["sequence_id"]): row for row in sequence_scores}
    manifest_by_id = {spec.sequence_id: spec for spec in manifest.sequences}
    expected = set(expected_sequences)
    missing = expected - set(by_id)
    if missing or failed_sequences:
        reasons.append("missing or failed sequences")
    if len(by_id) != len(sequence_scores) or any(name not in manifest_by_id for name in by_id):
        reasons.append("duplicate or unknown sequence")
    if not expected or expected - set(manifest_by_id):
        reasons.append("expected sequence list is incomplete")
    diagnostic = bool(expected) and all(
        manifest_by_id[name].scope == "ua_detrac_diagnostic"
        for name in expected
        if name in manifest_by_id
    )
    selected = [row for name, row in by_id.items() if name in expected]
    gt_total = sum(int(row["gt_count"]) for row in selected)
    abs_error = sum(abs(int(row["system_count"]) - int(row["gt_count"])) for row in selected)
    pooled_count_error = abs_error / gt_total if gt_total else None
    class_counts = {cls.value: {"support": 0, "tp": 0, "fp": 0, "fn": 0} for cls in VehicleClass}
    class_groups: dict[str, set[str]] = defaultdict(set)
    for name, row in by_id.items():
        if name not in expected or name not in manifest_by_id:
            continue
        if row.get("scope") != manifest_by_id[name].scope:
            reasons.append(f"{name}: scope mismatch")
        if row.get("unresolved_count", 0) or row.get("classless_reference_count", 0):
            reasons.append(f"{name}: unresolved or classless references")
        for cls in VehicleClass:
            class_row = row.get("by_class", {}).get(cls.value, {})
            if class_row.get("support", 0) > 0:
                class_groups[cls.value].add(manifest_by_id[name].camera_group)
            for key in ("support", "tp", "fp", "fn"):
                class_counts[cls.value][key] += int(class_row.get(key, 0))
    if not diagnostic:
        if any(
            manifest_by_id[name].scope != "five_class"
            for name in expected
            if name in manifest_by_id
        ):
            reasons.append("mixed or legacy non-five-class scope")
        groups = {manifest_by_id[name].camera_group for name in expected if name in manifest_by_id}
        if len(groups) < 3:
            reasons.append("fewer than three camera groups")
        for cls in VehicleClass:
            if class_counts[cls.value]["support"] < 50 or len(class_groups[cls.value]) < 2:
                reasons.append(f"{cls.value}: insufficient support or camera groups")
    class_metrics = {}
    for cls in VehicleClass:
        count = class_counts[cls.value]
        precision = _ratio(count["tp"], count["tp"] + count["fp"])
        recall = _ratio(count["tp"], count["support"])
        class_metrics[cls.value] = {
            **count,
            "precision": precision,
            "recall": recall,
            "f1": _f1(precision, recall),
            "camera_groups": len(class_groups[cls.value]),
        }
    f1_values = [row["f1"] for row in class_metrics.values()]
    macro_f1 = (
        sum(f1_values) / len(class_metrics)
        if all(value is not None for value in f1_values)
        else None
    )
    tp = sum(int(row["tp"]) for row in selected)
    fp = sum(int(row["fp"]) for row in selected)
    fn = sum(int(row["fn"]) for row in selected)
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    if diagnostic:
        status = "DIAGNOSTIC"
    elif reasons or pooled_count_error is None or macro_f1 is None:
        status = "INCOMPLETE"
    else:
        metrics_pass = (
            pooled_count_error <= 0.10
            and precision is not None
            and precision >= 0.90
            and recall is not None
            and recall >= 0.90
            and macro_f1 >= 0.90
            and all(
                row["precision"] is not None
                and row["precision"] >= 0.85
                and row["recall"] is not None
                and row["recall"] >= 0.85
                for row in class_metrics.values()
            )
        )
        status = "PASS" if metrics_pass else "FAIL"
        if not metrics_pass:
            reasons.append("one or more accuracy thresholds failed")
    return {
        "schema_version": 3,
        "classes": [cls.value for cls in VehicleClass],
        "status": status,
        "reasons": reasons,
        "pooled_count_error": pooled_count_error,
        "precision": precision,
        "recall": recall,
        "macro_f1": macro_f1,
        "by_class": class_metrics,
        "failed_sequences": list(failed_sequences),
        "missing_sequences": sorted(missing),
        "absolute_count_error": abs_error,
    }
