from eval.dataset import DatasetManifest, SequenceSpec
from eval.events import BoxSample, EvalEvent
from eval.matching import MatchResult
from eval.metrics import acceptance_report, score_events
from visionflow.geometry import Line
from visionflow.models import Direction, VehicleClass


def event(tag, cls, x=0):
    return EvalEvent(
        tag, tag, 10, 0.4, Direction.ONE, cls, cls.value, (BoxSample(10, (x, 0, x + 10, 10)),)
    )


def spec(name, group, scope="five_class"):
    return SequenceSpec(
        name,
        group,
        name,
        "test",
        scope,
        None,
        None,
        "0" * 64,
        "0" * 64,
        25.0,
        64,
        48,
        Line((0, 0.5), (1, 0.5)),
        (),
        "owned",
    )


def test_wrong_class_counts_fp_and_fn():
    pred = [event("pred:1", VehicleClass.car)]
    gt = [event("gt:1", VehicleClass.motorcycle)]
    score = score_events(pred, gt, MatchResult({"pred:1": "gt:1"}, ()))
    assert score["by_class"]["car"]["fp"] == 1
    assert score["by_class"]["motorcycle"]["fn"] == 1
    assert score["confusion"]["motorcycle"]["car"] == 1


def test_miss_and_extra_do_not_cancel():
    pred = [event("pred:1", VehicleClass.car, x=0), event("pred:2", VehicleClass.car, x=100)]
    gt = [event("gt:1", VehicleClass.car, x=0), event("gt:2", VehicleClass.car, x=200)]
    score = score_events(pred, gt, MatchResult({"pred:1": "gt:1"}, ()))
    assert score["count_error"] == 0
    assert score["precision"] == score["recall"] == 0.5


def score(name, gt_count, pred_count, *, per_class=None, unresolved=0):
    per_class = per_class or {
        cls.value: {"support": gt_count // 5, "tp": gt_count // 5, "fp": 0, "fn": 0}
        for cls in VehicleClass
    }
    return {
        "sequence_id": name,
        "scope": "five_class",
        "gt_count": gt_count,
        "system_count": pred_count,
        "tp": min(gt_count, pred_count),
        "fp": max(0, pred_count - gt_count),
        "fn": max(0, gt_count - pred_count),
        "by_class": per_class,
        "unresolved_count": unresolved,
    }


def test_abs_errors_are_pooled():
    manifest = DatasetManifest(1, (spec("a", "A"), spec("b", "B")), None)
    report = acceptance_report(
        [score("a", 10, 12), score("b", 10, 8)],
        manifest,
        failed_sequences=[],
        expected_sequences=["a", "b"],
    )
    assert report["pooled_count_error"] == 0.2


def test_empty_class_is_not_perfect():
    gt = [event("gt:1", VehicleClass.car)]
    scored = score_events([], gt, MatchResult({}, ()))
    assert scored["by_class"]["motorcycle"]["recall"] is None
    report = acceptance_report(
        [dict(scored, sequence_id="a", scope="five_class")],
        DatasetManifest(1, (spec("a", "A"),), None),
        failed_sequences=[],
        expected_sequences=["a"],
    )
    assert report["status"] == "INCOMPLETE"


def test_failed_or_missing_sequence_blocks_pass():
    manifest = DatasetManifest(1, (spec("a", "A"), spec("b", "B")), None)
    report = acceptance_report(
        [score("a", 100, 100)],
        manifest,
        failed_sequences=["b"],
        expected_sequences=["a", "b"],
    )
    assert report["status"] == "INCOMPLETE"


def test_support_gate():
    manifest = DatasetManifest(1, tuple(spec(str(i), f"camera-{i}") for i in range(3)), None)
    rows = [score(str(i), 100, 100) for i in range(3)]
    rows[0]["by_class"]["motorcycle"] = {"support": 0, "tp": 0, "fp": 0, "fn": 0}
    rows[1]["by_class"]["motorcycle"] = {"support": 49, "tp": 49, "fp": 0, "fn": 0}
    rows[2]["by_class"]["motorcycle"] = {"support": 0, "tp": 0, "fp": 0, "fn": 0}
    assert (
        acceptance_report(rows, manifest, failed_sequences=[], expected_sequences=["0", "1", "2"])[
            "status"
        ]
        == "INCOMPLETE"
    )
    rows[0]["by_class"]["motorcycle"] = {"support": 25, "tp": 25, "fp": 0, "fn": 0}
    assert (
        acceptance_report(rows, manifest, failed_sequences=[], expected_sequences=["0", "1", "2"])[
            "status"
        ]
        == "PASS"
    )


def test_ua_scope_is_diagnostic():
    manifest = DatasetManifest(1, (spec("ua", "A", "ua_detrac_diagnostic"),), None)
    row = score("ua", 100, 100)
    row["scope"] = "ua_detrac_diagnostic"
    assert (
        acceptance_report([row], manifest, failed_sequences=[], expected_sequences=["ua"])["status"]
        == "DIAGNOSTIC"
    )


def test_unresolved_blocks_acceptance():
    manifest = DatasetManifest(1, tuple(spec(str(i), f"camera-{i}") for i in range(3)), None)
    rows = [score(str(i), 200, 200) for i in range(3)]
    rows[0]["unresolved_count"] = 1
    assert (
        acceptance_report(rows, manifest, failed_sequences=[], expected_sequences=["0", "1", "2"])[
            "status"
        ]
        == "INCOMPLETE"
    )


def test_acceptance_boundaries():
    manifest = DatasetManifest(1, tuple(spec(str(i), f"camera-{i}") for i in range(3)), None)
    rows = [
        score(
            "0",
            400,
            460,
            per_class={
                cls.value: {"support": 100, "tp": 90, "fp": 25, "fn": 10} for cls in VehicleClass
            },
        ),
        score(
            "1",
            400,
            340,
            per_class={
                cls.value: {"support": 100, "tp": 85, "fp": 0, "fn": 15} for cls in VehicleClass
            },
        ),
        score(
            "2",
            400,
            400,
            per_class={
                cls.value: {"support": 100, "tp": 95, "fp": 5, "fn": 5} for cls in VehicleClass
            },
        ),
    ]
    for row, tp, fp, fn in zip(rows, (360, 340, 380), (100, 0, 20), (40, 60, 20), strict=True):
        row.update(tp=tp, fp=fp, fn=fn)
    report = acceptance_report(
        rows, manifest, failed_sequences=[], expected_sequences=["0", "1", "2"]
    )
    assert report["status"] == "PASS"
    assert report["pooled_count_error"] == 0.1
    assert report["precision"] == report["recall"] == report["macro_f1"] == 0.9
    rows[0]["system_count"] += 1
    report = acceptance_report(
        rows, manifest, failed_sequences=[], expected_sequences=["0", "1", "2"]
    )
    assert report["status"] == "FAIL"


def test_legacy_four_class_never_passes_five_class_acceptance():
    manifest = DatasetManifest(
        1, tuple(spec(str(i), f"camera-{i}", "four_class") for i in range(3)), None
    )
    rows = [dict(score(str(i), 200, 200), scope="four_class") for i in range(3)]
    assert (
        acceptance_report(rows, manifest, failed_sequences=[], expected_sequences=["0", "1", "2"])[
            "status"
        ]
        == "INCOMPLETE"
    )


def test_observed_bicycles_with_zero_predictions_are_failure_not_incomplete():
    manifest = DatasetManifest(1, tuple(spec(str(i), f"camera-{i}") for i in range(3)), None)
    rows = [score(str(i), 100, 80) for i in range(3)]
    for row in rows:
        row["by_class"]["bicycle"] = {"support": 20, "tp": 0, "fp": 0, "fn": 20}
    report = acceptance_report(
        rows, manifest, failed_sequences=[], expected_sequences=["0", "1", "2"]
    )
    assert report["status"] == "FAIL"
    assert report["by_class"]["bicycle"]["f1"] == 0
    assert report["macro_f1"] == 0.8
