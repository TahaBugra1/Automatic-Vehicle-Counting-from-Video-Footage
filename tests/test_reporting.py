from dataclasses import replace

import pytest
from fakes import LINE, FakeSource, make_video

from visionflow.models import CrossingEvent, Direction, VehicleClass
from visionflow.pipeline import ProcessOptions, process_video
from visionflow.reporting import class_timeline


def event(time_s, cls=VehicleClass.car):
    return CrossingEvent(int(time_s * 25), time_s, 1, cls, Direction.ONE, 0.9)


def test_class_timeline_minute_boundary_and_empty():
    bins = class_timeline([event(59.99), event(60.0, VehicleClass.bus)], 61)
    assert bins == [
        {"minute": 0, "car": 1, "bus": 0, "truck": 0, "motorcycle": 0, "bicycle": 0},
        {"minute": 1, "car": 0, "bus": 1, "truck": 0, "motorcycle": 0, "bicycle": 0},
    ]
    assert class_timeline([], 61) == [
        {"minute": i, "car": 0, "bus": 0, "truck": 0, "motorcycle": 0, "bicycle": 0}
        for i in range(2)
    ]
    assert sum(sum(b[c.value] for c in VehicleClass) for b in bins) == 2


@pytest.mark.parametrize("duration", [0, -1, float("nan")])
def test_empty_unknown_duration_has_one_zero_bin(duration):
    assert class_timeline([], duration) == [
        {"minute": 0, "car": 0, "bus": 0, "truck": 0, "motorcycle": 0, "bicycle": 0}
    ]


def test_timeline_includes_late_events_and_all_classes():
    events = [event(121, cls) for cls in VehicleClass]
    bins = class_timeline(events, 1)
    assert len(bins) == 3
    assert all(bins[2][c.value] == 1 for c in VehicleClass)


class ExtraTrackSource(FakeSource):
    def frames(self, *args, **kwargs):
        for frame in super().frames(*args, **kwargs):
            other = replace(frame.detections[0], track_id=2, bbox=(0, 0, 4, 4))
            yield replace(frame, detections=[*frame.detections, other])


def test_distinct_observed_tracks_include_uncounted_ids(tmp_path):
    result = process_video(
        make_video(tmp_path / "tracks.avi"), LINE, ProcessOptions(), ExtraTrackSource()
    )
    assert result.track_count == 2
    assert result.summary.total_count == 1


def test_build_result_adds_optional_metrics_without_changing_counts(tmp_path):
    from visionflow.jobs import JobStatus, VideoJob, build_result

    result = process_video(
        make_video(tmp_path / "job.avi"), LINE, ProcessOptions(), ExtraTrackSource()
    )
    job = VideoJob("a" * 32, "clip", LINE, JobStatus.DONE, 1.0, None)
    data = build_result(job, ProcessOptions(), result)
    assert data["track_count"] == 2
    assert data["total_count"] == 1
    assert data["class_timeline"][0]["car"] == 1
    legacy = build_result(job, ProcessOptions(), replace(result, track_count=None))
    assert legacy["track_count"] is None
