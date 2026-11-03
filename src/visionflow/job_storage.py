"""Verified completion records for finished local jobs."""

import hashlib
import json
import os
import re
import shutil
from pathlib import Path

OUTPUTS = ("annotated.mp4", "crossings.csv", "summary.csv", "result.json")
_ID = re.compile(r"[0-9a-f]{32}\Z")


def _digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_completion(folder: Path, job_id: str) -> None:
    """Write the final marker only after all four result files are closed."""
    if not _ID.fullmatch(job_id) or folder.name != job_id:
        raise ValueError("invalid completion job id")
    record = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    if record.get("job_id") != job_id or result.get("job_id") != job_id:
        raise ValueError("completion job id mismatch")
    files = {
        name: {"name": name, "size": (folder / name).stat().st_size,
               "sha256": _digest(folder / name)}
        for name in OUTPUTS
    }
    marker = {
        "schema_version": 1,
        "job_id": job_id,
        "video_name": record["video_name"],
        "line": record["line"],
        "created": record["created"],
        "batch_id": record.get("batch_id"),
        "files": files,
    }
    temporary = folder / "complete.json.tmp"
    temporary.write_text(json.dumps(marker, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, folder / "complete.json")


def valid_completion(folder: Path, job_id: str) -> bool:
    """Reject missing, modified, mismatched, or path-bearing completion records."""
    if not _ID.fullmatch(job_id) or folder.name != job_id:
        return False
    try:
        data = json.loads((folder / "complete.json").read_text(encoding="utf-8"))
        if data.get("schema_version") != 1 or data.get("job_id") != job_id:
            return False
        if set(data["files"]) != set(OUTPUTS):
            return False
        for name in OUTPUTS:
            info = data["files"][name]
            path = folder / name
            if info["name"] != name or info["size"] != path.stat().st_size:
                return False
            if info["sha256"] != _digest(path):
                return False
        result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        return result.get("job_id") == job_id
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False


def mark_deleting(output_root: Path, job_id: str) -> None:
    if not _ID.fullmatch(job_id):
        raise ValueError("invalid deletion job id")
    journal_dir = output_root / ".deleting"
    journal_dir.mkdir(exist_ok=True)
    target = journal_dir / f"{job_id}.json"
    temporary = journal_dir / f"{job_id}.json.tmp"
    temporary.write_text(json.dumps({"schema_version": 1, "job_id": job_id}), encoding="utf-8")
    os.replace(temporary, target)


def resume_deletions(output_root: Path) -> set[str]:
    """Finish journaled deletions when possible; return ids still pending."""
    journal_dir = output_root / ".deleting"
    if not journal_dir.is_dir():
        return set()
    pending: set[str] = set()
    for journal in journal_dir.glob("*.json"):
        job_id = journal.stem
        if not _ID.fullmatch(job_id):
            continue
        try:
            data = json.loads(journal.read_text(encoding="utf-8"))
            if data != {"schema_version": 1, "job_id": job_id}:
                continue
            folder = output_root / job_id
            if folder.exists():
                shutil.rmtree(folder)
            journal.unlink()
        except (OSError, ValueError, TypeError):
            pending.add(job_id)
    return pending
