"""Behavioral regressions: duplicate tracks versus nearby real vehicles."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from visionflow.counter import LineCounter
from visionflow.geometry import Line
from visionflow.models import Detection, VehicleClass

LINE = Line((0, 100), (300, 100))


def detection(frame, tid, x=100, y=None, fps=25):
    y = 75 + 4 * frame if y is None else y
    return Detection(frame, frame / fps, tid, VehicleClass.car, .9,
                     (x - 20, y - 40, x + 20, y))


def count(rows):
    counter = LineCounter(LINE)
    events = [event for d in rows if (event := counter.update(d)) is not None]
    return counter, events


@pytest.mark.parametrize('reverse', [False, True])
@pytest.mark.parametrize('delay', [0, 1])
def test_overlapping_tracks_cross_only_once(reverse, delay):
    rows = []
    for frame in range(14):
        pair = [detection(frame, 1), detection(frame, 2, x=101, y=75+4*(frame-delay))]
        rows.extend(reversed(pair) if reverse else pair)
    counter, events = count(rows)
    assert len(events) == sum(counter.counts.values()) == 1
    kept = events[0].track_id
    assert counter.duplicate_tracks == {3-kept: kept}


@pytest.mark.parametrize('dx,dy', [(12, 0), (0, 10), (70, 0)])
def test_nearby_distinct_cars_are_preserved(dx, dy):
    rows = [d for f in range(14) for d in
            (detection(f, 1), detection(f, 2, x=100+dx, y=75+4*f-dy))]
    _, events = count(rows)
    assert {e.track_id for e in events} == {1, 2}


def test_short_history_is_not_identity_evidence():
    rows = [d for f in (0, 10) for d in (detection(f, 1), detection(f, 2))]
    _, events = count(rows)
    assert len(events) == 2


def test_opposite_motion_is_not_merged():
    rows = [d for f in range(14) for d in
            (detection(f, 1), detection(f, 2, y=125-4*f))]
    _, events = count(rows)
    assert len(events) == 2


def test_repeated_same_frame_is_not_multiple_evidence():
    rows = [d for f in (0, 10) for d in (detection(f, 1), detection(f, 2)) for _ in range(8)]
    _, events = count(rows)
    assert len(events) == 2


def test_transient_overlap_does_not_merge_independent_trajectories():
    rows = [d for f in range(14) for d in
            (detection(f, 1), detection(f, 2, x=100+5*(7-f)))]
    _, events = count(rows)
    assert len(events) == 2


def test_recent_divergence_overrides_earlier_overlap():
    rows = [d for f in range(14) for d in
            (detection(f, 1), detection(f, 2, x=100 if f < 6 else 115))]
    _, events = count(rows)
    assert len(events) == 2


def test_different_classes_do_not_prevent_duplicate_recognition():
    rows = [d for f in range(14) for d in
            (detection(f, 1), replace(detection(f, 2), cls=VehicleClass.bus))]
    _, events = count(rows)
    assert len(events) == 1


def test_later_car_on_same_path_is_kept():
    rows = [detection(f, 1) for f in range(14)]
    rows += [detection(f, 2, y=75+4*(f-50)) for f in range(50, 64)]
    _, events = count(rows)
    assert len(events) == 2


def test_tiny_elapsed_time_is_not_sustained_evidence():
    rows = [d for f in range(14) for d in
            (detection(f, 1, fps=1000), detection(f, 2, fps=1000))]
    _, events = count(rows)
    assert len(events) == 2


def test_history_drops_inactive_tracks_and_caps_dense_samples():
    from visionflow.crossing_identity import CrossingIdentity

    identity = CrossingIdentity()
    for frame in range(500):
        identity.observe(detection(frame, 1, fps=1000))
    # 64 completed observations plus at most the current frame's pending sample.
    assert len(identity._history[1]) <= 65
    identity.observe(detection(1000, 2))
    assert set(identity._history) == {2}


def test_invalid_boxes_cannot_prove_duplicate_identity():
    rows = [replace(d, bbox=(100, d.bbox[1], 100, d.bbox[3]))
            for f in range(14) for d in (detection(f, 1), detection(f, 2))]
    _, events = count(rows)
    assert len(events) == 2


def test_similar_boxes_with_diverging_motion_are_kept():
    rows = [d for f in range(10) for d in
            (detection(f, 1, x=97+f, y=80+3*f), detection(f, 2, x=103-f, y=80+3*f))]
    _, events = count(rows)
    assert len(events) == 2


def test_stale_shared_history_does_not_hide_reappearing_diverged_car():
    rows = []
    for f in range(10):
        if f <= 7:
            rows.append(detection(f, 1))
        if f <= 4:
            rows.append(detection(f, 2, x=101))
        elif f == 8:
            rows.append(detection(f, 2, x=121, y=99))
        elif f == 9:
            rows.append(detection(f, 2, x=125, y=105))
    counter, events = count(rows)
    assert [(e.track_id, e.frame) for e in events] == [(1, 7), (2, 9)]
    assert counter.duplicate_tracks == {}


@pytest.mark.parametrize('reverse', [False, True])
def test_sparse_shared_history_is_independent_of_eviction_order(reverse):
    rows = []
    for f in range(66):
        pair = [detection(f, 1, y=80+.35*f, fps=60)]
        if f in (1, 15, 30, 45, 60, 65):
            pair.append(detection(f, 2, x=101, y=80+.35*f, fps=60))
        rows.extend(reversed(pair) if reverse else pair)
    counter, events = count(rows)
    assert [(e.track_id, e.frame) for e in events] == [(1, 63)]
    assert counter.duplicate_tracks == {2: 1}


@pytest.mark.parametrize('reverse', [False, True])
def test_divergence_in_crossing_observation_is_not_hidden(reverse):
    rows = []
    for f in range(10):
        pair = [detection(f, 1), detection(f, 2, x=101 if f < 7 else 130)]
        rows.extend(reversed(pair) if reverse else pair)
    counter, events = count(rows)
    assert len(events) == 2
    assert counter.duplicate_tracks == {}


def test_old_shared_evidence_without_current_divergence_is_insufficient():
    rows = []
    for f in range(14):
        rows.append(detection(f, 1, y=min(103, 75+4*f)))
        if f <= 4:
            rows.append(detection(f, 2, x=101))
        elif f == 13:
            rows.append(detection(f, 2, x=101, y=103))
    _, events = count(rows)
    assert len(events) == 2


@pytest.mark.parametrize('reverse', [False, True])
def test_noisy_prediction_must_agree_in_both_orders(reverse):
    rows = []
    for f in range(10):
        pair = []
        for tid in (1, 2):
            y = 75+4*f + (2 if tid == 1 and f == 6 else 0)
            pair.append(replace(detection(f, tid, y=y), bbox=(80, y-20, 120, y)))
        rows.extend(reversed(pair) if reverse else pair)
    counter, events = count(rows)
    # One trajectory predicts an incompatible crossing: keep ambiguous events.
    assert len(events) == 2
    assert counter.duplicate_tracks == {}


TRACE = json.loads((Path(__file__).parent / 'fixtures/sysvideo_duplicate_tracks.json')
                   .read_text(encoding='utf-8'))


@pytest.mark.parametrize('case', TRACE['cases'], ids=lambda case: case['name'])
@pytest.mark.parametrize('reverse', [False, True])
def test_recorded_real_tracks(case, reverse):
    points = TRACE['line']
    line = Line(tuple(points[:2]), tuple(points[2:])).to_pixels(TRACE['width'], TRACE['height'])
    counter = LineCounter(line)
    rows = sorted(case['detections'], key=lambda r: (r[0], -r[1] if reverse else r[1]))
    events = []
    for frame, tid, cls, confidence, *box in rows:
        event = counter.update(Detection(frame, frame / TRACE['fps'], tid,
                                         VehicleClass(cls), confidence, tuple(box)))
        if event:
            events.append(event)
    assert len(events) == sum(counter.counts.values()) == case['expected_crossings']
    if case['name'] == 'spare_suv_and_blue_suv':
        assert [(e.track_id, e.frame) for e in events] == [(307, 1118)]
        assert counter.duplicate_tracks == {}
    elif case['name'] == 'two_distinct_cars':
        assert {e.track_id for e in events} == {46, 48}
        assert counter.duplicate_tracks == {}
    else:
        assert len(counter.duplicate_tracks) == 1


MOTORCYCLE_TRACE = json.loads((Path(__file__).parent / 'fixtures/mvi39931_motorcycle_overlap.json')
                              .read_text(encoding='utf-8'))


@pytest.mark.parametrize('reverse', [False, True])
def test_interrupted_motorcycle_alias_is_counted_once(reverse):
    trace = MOTORCYCLE_TRACE
    points = trace['line']
    line = Line(tuple(points[:2]), tuple(points[2:])).to_pixels(
        trace['width'], trace['height']
    )
    counter = LineCounter(line)
    rows = sorted(trace['rows'], key=lambda row: (row[0], -row[1] if reverse else row[1]))
    events = []
    for frame, tid, cls, confidence, *bbox in rows:
        event = counter.update(Detection(frame, frame / trace['fps'], tid,
                                         VehicleClass(cls), confidence, tuple(bbox)))
        if event is not None:
            events.append((event.track_id, event.frame))

    assert events == [(623, 818)]
    assert counter.duplicate_tracks == {611: 623}


@pytest.mark.parametrize('reverse', [False, True])
def test_divergent_last_observation_before_gap_is_not_suppressed(reverse):
    rows = []
    for frame in range(14):
        pair = []
        if frame <= 5 or frame >= 7:
            pair.append(detection(frame, 1))
        if frame <= 6 or frame == 13:
            pair.append(detection(frame, 2, x=130 if frame == 6 else 100))
        rows.extend(reversed(pair) if reverse else pair)

    counter = LineCounter(Line((0, 112), (300, 112)))
    events = [event for det in rows if (event := counter.update(det)) is not None]

    assert [(event.track_id, event.frame) for event in events] == [(1, 10), (2, 13)]
    assert counter.duplicate_tracks == {}

HANDOFF_TRACE = json.loads(
    (Path(__file__).parent / "fixtures/mvi20011_returning_alias.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("reverse", [False, True])
def test_recorded_returning_alias_does_not_count_the_continuing_twin_again(reverse):
    trace = HANDOFF_TRACE
    counter = LineCounter(Line((.05, .65), (.95, .65)).to_pixels(960, 540))
    rows = sorted(trace["rows"], key=lambda row: (row[0], -row[1] if reverse else row[1]))
    events = []
    for frame, tid, cls, confidence, *bbox in rows:
        event = counter.update(Detection(frame, frame / 25, tid, VehicleClass(cls),
                                         confidence, tuple(bbox)))
        if event is not None:
            events.append((event.track_id, event.frame))
    assert events == [(28, 45)]
    assert counter.duplicate_tracks == {64: 28}


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("change", [None, "missing_anchor", "one_return",
                                    "broken_bridge", "divergent_return", "divergent_now"])
def test_returning_alias_requires_anchors_bridge_and_current_agreement(reverse, change):
    rows = []
    for frame in range(18):
        pair = []
        if frame <= 3 or frame in (14, 15):
            if not (change == "one_return" and frame == 15):
                pair.append(detection(frame, 1, y=61+3*frame))
        if frame >= (4 if change == "missing_anchor" else 3):
            if not (change == "broken_bridge" and 8 <= frame <= 12):
                x = 130 if ((change == "divergent_return" and frame in (14, 15))
                            or (change == "divergent_now" and frame >= 16)) else 100
                pair.append(detection(frame, 2, x=x, y=55+3*frame))
        rows.extend(reversed(pair) if reverse else pair)
    counter, events = count(rows)
    if change is None:
        assert [(event.track_id, event.frame) for event in events] == [(1, 14)]
        assert counter.duplicate_tracks == {2: 1}
    else:
        assert {event.track_id for event in events} == {1, 2}
        assert counter.duplicate_tracks == {}


def test_returning_alias_respects_stricter_configured_evidence_span():
    from visionflow.crossing_identity import CrossingIdentity, DuplicateConfig
    from visionflow.models import CrossingEvent, Direction

    identity = CrossingIdentity(DuplicateConfig(min_common_span_s=1.0))
    accepted = []
    for frame, tid, cls, confidence, *bbox in sorted(HANDOFF_TRACE["rows"],
                                                    key=lambda row: (row[0], row[1])):
        det = Detection(frame, frame / 25, tid, VehicleClass(cls), confidence, tuple(bbox))
        identity.observe(det)
        if (frame, tid) in ((45, 28), (48, 64)):
            accepted.append(identity.accept(CrossingEvent(frame, frame / 25, tid, det.cls,
                                                         Direction.ONE, confidence)))
    assert accepted == [True, True]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("history_s", [1.2, .54])
def test_returning_alias_does_not_forget_separated_track_origin(reverse, history_s):
    from visionflow.crossing_identity import CrossingIdentity, DuplicateConfig

    counter = LineCounter(LINE)
    counter._identity = CrossingIdentity(DuplicateConfig(history_s=history_s))
    rows = []
    for frame in range(18):
        pair = []
        if frame <= 3 or frame in (14, 15):
            pair.append(detection(frame, 1, y=61+3*frame))
        x = 100+20*(3-frame) if frame < 3 else 100
        pair.append(detection(frame, 2, x=x, y=55+3*frame))
        rows.extend(reversed(pair) if reverse else pair)
    events = [event for d in rows if (event := counter.update(d)) is not None]
    assert [(e.track_id, e.frame) for e in events] == [(1, 14), (2, 16)]
    assert counter.duplicate_tracks == {}


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("where", ["after_returns", "between_returns"])
def test_unmatched_divergent_return_observation_cannot_be_hidden(reverse, where):
    rows = []
    for frame in range(20):
        pair = []
        visible_a = frame <= 3 or (14 <= frame <= (17 if where == "between_returns" else 16))
        if visible_a:
            diverges = frame == (15 if where == "between_returns" else 16)
            pair.append(detection(frame, 1, x=160 if diverges else 100,
                                  y=min(103, 61+3*frame)))
        missing_b = frame == (15 if where == "between_returns" else 16)
        if frame >= 3 and not missing_b:
            y = (99+2*(frame-16) if where == "between_returns" and frame >= 16
                 else 55+3*frame)
            pair.append(detection(frame, 2, y=y))
        rows.extend(reversed(pair) if reverse else pair)
    counter, events = count(rows)
    assert {e.track_id for e in events} == {1, 2}
    assert counter.duplicate_tracks == {}
