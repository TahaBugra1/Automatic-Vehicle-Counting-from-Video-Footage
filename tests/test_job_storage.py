import json
from pathlib import Path

import pytest

from visionflow.job_storage import valid_completion, write_completion


@pytest.fixture
def completed_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "1234567890abcdef1234567890abcdef"
    folder.mkdir()
    (folder / "result.json").write_text(
        json.dumps({"job_id": folder.name, "total_count": 1}), encoding="utf-8"
    )
    (folder / "job.json").write_text(
        json.dumps({
            "job_id": folder.name,
            "video_name": "sample",
            "line": [0.0, 0.5, 1.0, 0.5],
            "created": 1.0,
            "status": "RUNNING",
        }),
        encoding="utf-8",
    )
    for name in ("annotated.mp4", "crossings.csv", "summary.csv"):
        (folder / name).write_bytes(name.encode())
    return folder


@pytest.mark.parametrize("name", ("annotated.mp4", "crossings.csv", "summary.csv", "result.json"))
def test_completion_rejects_missing_or_modified_output(completed_folder, name):
    write_completion(completed_folder, completed_folder.name)
    target = completed_folder / name
    target.write_bytes(target.read_bytes() + b"tampered")
    assert not valid_completion(completed_folder, completed_folder.name)


def test_completion_wrong_job_or_path_rejected(completed_folder):
    write_completion(completed_folder, completed_folder.name)
    assert not valid_completion(completed_folder, "0" * 32)
    marker = completed_folder / "complete.json"
    data = json.loads(marker.read_text(encoding="utf-8"))
    data["files"]["result.json"]["name"] = "../outside.json"
    marker.write_text(json.dumps(data), encoding="utf-8")
    assert not valid_completion(completed_folder, completed_folder.name)
