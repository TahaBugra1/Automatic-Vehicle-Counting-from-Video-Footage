"""Persistent, local, human-authored crossing references.

This module deliberately has no FastAPI, OpenCV, torch, or model dependency.  It owns
the validation-project state machine and uses atomic JSON records so an interrupted
write never creates a partially readable annotation round.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .paths import resolve_within

_ID = re.compile(r"[0-9a-f]{32}\Z")
_ROLES = {"primary", "reviewer"}
_CLASSES = {"car", "bus", "truck", "motorcycle", "bicycle"}
_STATUSES = {"valid", "ambiguous", "ignored"}


class ValidationError(ValueError):
    """A caller supplied an invalid validation-project operation."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ValidationStore:
    """Own validation projects rooted in one trusted local directory."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _project_dir(self, project_id: str) -> Path:
        if not isinstance(project_id, str) or not _ID.fullmatch(project_id):
            raise ValidationError("invalid_project_id")
        path = resolve_within(self.root, self.root / project_id)
        if not path.is_dir():
            raise ValidationError("project_not_found")
        return path

    @staticmethod
    def _write_json(path: Path, value: dict[str, Any]) -> None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(value, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )
        os.replace(temporary, path)

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValidationError("project_corrupt") from exc
        if not isinstance(value, dict):
            raise ValidationError("project_corrupt")
        return value

    def _project(self, project_id: str) -> dict[str, Any]:
        return self._read_json(self._project_dir(project_id) / "project.json")

    def _round_path(self, project_id: str, role: str) -> Path:
        if role not in _ROLES:
            raise ValidationError("invalid_role")
        return self._project_dir(project_id) / "annotations" / f"{role}.json"

    def _round(self, project_id: str, role: str) -> dict[str, Any]:
        return self._read_json(self._round_path(project_id, role))

    @staticmethod
    def _validate_actor(project: dict[str, Any], role: str, actor: str) -> None:
        if not isinstance(actor, str) or project.get("roles", {}).get(role) != actor:
            raise ValidationError("role_forbidden")

    def create_project(
        self,
        *,
        source: Path,
        video_name: str,
        width: int,
        height: int,
        fps: float,
        frame_count: int,
        primary_actor: str,
        reviewer_actor: str,
    ) -> dict[str, Any]:
        source = Path(source)
        if not source.is_file():
            raise ValidationError("source_not_found")
        if not all(isinstance(v, int) and v > 0 for v in (width, height, frame_count)):
            raise ValidationError("invalid_video")
        if not isinstance(fps, (int, float)) or fps <= 0:
            raise ValidationError("invalid_video")
        if not isinstance(video_name, str) or not video_name.strip():
            raise ValidationError("invalid_video")
        if not all(isinstance(v, str) and v.strip() for v in (primary_actor, reviewer_actor)):
            raise ValidationError("invalid_actor")
        if primary_actor == reviewer_actor:
            raise ValidationError("roles_must_differ")

        project_id = uuid.uuid4().hex
        folder = resolve_within(self.root, self.root / project_id)
        folder.mkdir()
        (folder / "annotations").mkdir()
        suffix = source.suffix.lower() or ".video"
        stored_source = folder / f"source{suffix}"
        try:
            shutil.copyfile(source, stored_source)
            project = {
                "schema_version": 1,
                "project_id": project_id,
                "status": "draft",
                "revision": 0,
                "roles": {"primary": primary_actor, "reviewer": reviewer_actor},
                "line": None,
                "source_file": stored_source.name,
                "video": {
                    "name": video_name,
                    "width": width,
                    "height": height,
                    "fps": float(fps),
                    "frame_count": frame_count,
                    "sha256": _sha256(stored_source),
                },
            }
            self._write_json(folder / "project.json", project)
            for role in sorted(_ROLES):
                self._write_json(
                    folder / "annotations" / f"{role}.json",
                    {
                        "schema_version": 1,
                        "role": role,
                        "status": "draft",
                        "revision": 0,
                        "events": [],
                        "history": [],
                    },
                )
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return copy.deepcopy(project)

    def source_path(self, project_id: str) -> Path:
        project = self._project(project_id)
        folder = self._project_dir(project_id)
        path = resolve_within(folder, folder / project["source_file"])
        if not path.is_file():
            raise ValidationError("source_not_found")
        return path

    def reference_path(self, project_id: str) -> Path:
        project = self._project(project_id)
        if project["status"] != "finalized":
            raise ValidationError("not_finalized")
        path = self._project_dir(project_id) / "reference-events.json"
        if not path.is_file():
            raise ValidationError("reference_not_found")
        return path

    def project(self, project_id: str) -> dict[str, Any]:
        return copy.deepcopy(self._project(project_id))

    def set_line(self, project_id: str, line: list[float]) -> dict[str, Any]:
        if len(line) != 4 or not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in line):
            raise ValidationError("invalid_line")
        if line[:2] == line[2:]:
            raise ValidationError("invalid_line")
        project = self._project(project_id)
        if project["status"] != "draft":
            raise ValidationError("project_not_draft")
        if any(self._round(project_id, role)["events"] for role in _ROLES):
            raise ValidationError("line_locked")
        project["line"] = [float(v) for v in line]
        project["revision"] += 1
        self._write_json(self._project_dir(project_id) / "project.json", project)
        return copy.deepcopy(project)

    @staticmethod
    def _validate_event(event: dict[str, Any], video: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(event, dict):
            raise ValidationError("invalid_event")
        value = copy.deepcopy(event)
        if not isinstance(value.get("event_id"), str) or not value["event_id"].strip():
            raise ValidationError("invalid_event_id")
        frame = value.get("frame")
        if not isinstance(frame, int) or not 0 <= frame < video["frame_count"]:
            raise ValidationError("invalid_frame")
        expected_time = frame / video["fps"]
        valid_time = isinstance(value.get("time_s"), (int, float)) and (
            abs(value["time_s"] - expected_time) <= 1e-9
        )
        if not valid_time:
            raise ValidationError("invalid_time")
        status = value.get("status")
        if status not in _STATUSES:
            raise ValidationError("invalid_status")
        if status == "valid":
            if value.get("vehicle_class") not in _CLASSES:
                raise ValidationError("invalid_class")
            if value.get("direction") not in (-1, 1):
                raise ValidationError("invalid_direction")
            boxes = value.get("boxes")
            if not isinstance(boxes, list) or not boxes:
                raise ValidationError("box_required")
            for box in boxes:
                valid_shape = (
                    isinstance(box, dict)
                    and box.get("frame") is not None
                    and isinstance(box.get("xyxy"), list)
                )
                if not valid_shape:
                    raise ValidationError("invalid_box")
                valid_frame = isinstance(box["frame"], int) and (
                    0 <= box["frame"] < video["frame_count"]
                )
                if not valid_frame:
                    raise ValidationError("invalid_box")
                xyxy = box["xyxy"]
                if len(xyxy) != 4 or not all(isinstance(v, (int, float)) for v in xyxy):
                    raise ValidationError("invalid_box")
                x1, y1, x2, y2 = xyxy
                if not (0 <= x1 < x2 <= video["width"] and 0 <= y1 < y2 <= video["height"]):
                    raise ValidationError("invalid_box")
        elif not isinstance(value.get("reason"), str) or not value["reason"].strip():
            raise ValidationError("reason_required")
        return value

    def round(self, project_id: str, role: str, actor: str) -> dict[str, Any]:
        project = self._project(project_id)
        self._validate_actor(project, role, actor)
        return copy.deepcopy(self._round(project_id, role))

    def put_event(
        self, project_id: str, role: str, actor: str, event: dict[str, Any]
    ) -> dict[str, Any]:
        project = self._project(project_id)
        self._validate_actor(project, role, actor)
        if project["status"] != "draft":
            raise ValidationError("project_not_draft")
        if project["line"] is None:
            raise ValidationError("line_required")
        round_data = self._round(project_id, role)
        if round_data["status"] != "draft":
            raise ValidationError("round_submitted")
        value = self._validate_event(event, project["video"])
        events = round_data["events"]
        replaced = False
        for index, existing in enumerate(events):
            if existing["event_id"] == value["event_id"]:
                round_data["history"].append(
                    {"action": "updated", "before": existing, "after": value}
                )
                events[index] = value
                replaced = True
                break
        if not replaced:
            round_data["history"].append({"action": "created", "after": value})
            events.append(value)
        round_data["revision"] += 1
        self._write_json(self._round_path(project_id, role), round_data)
        return copy.deepcopy(round_data)

    def delete_event(self, project_id: str, role: str, actor: str, event_id: str) -> dict[str, Any]:
        """Remove a draft event while retaining the prior value in its audit history."""
        project = self._project(project_id)
        self._validate_actor(project, role, actor)
        if project["status"] != "draft":
            raise ValidationError("project_not_draft")
        round_data = self._round(project_id, role)
        if round_data["status"] != "draft":
            raise ValidationError("round_submitted")
        for index, existing in enumerate(round_data["events"]):
            if existing["event_id"] == event_id:
                del round_data["events"][index]
                round_data["history"].append({"action": "deleted", "before": existing})
                round_data["revision"] += 1
                self._write_json(self._round_path(project_id, role), round_data)
                return copy.deepcopy(round_data)
        raise ValidationError("event_not_found")

    def submit_round(self, project_id: str, role: str, actor: str) -> dict[str, Any]:
        project = self._project(project_id)
        self._validate_actor(project, role, actor)
        if project["status"] != "draft":
            raise ValidationError("project_not_draft")
        round_data = self._round(project_id, role)
        if round_data["status"] != "draft":
            raise ValidationError("round_submitted")
        round_data["status"] = "submitted"
        round_data["revision"] += 1
        round_data["history"].append({"action": "submitted"})
        self._write_json(self._round_path(project_id, role), round_data)
        if all(self._round(project_id, name)["status"] == "submitted" for name in _ROLES):
            project["status"] = "adjudication"
            project["revision"] += 1
            self._write_json(self._project_dir(project_id) / "project.json", project)
        return copy.deepcopy(round_data)

    def _groups(self, project_id: str) -> list[dict[str, Any]]:
        primary = sorted(
            self._round(project_id, "primary")["events"], key=lambda event: event["frame"]
        )
        reviewer = sorted(
            self._round(project_id, "reviewer")["events"], key=lambda event: event["frame"]
        )
        remaining = set(range(len(reviewer)))
        groups: list[dict[str, Any]] = []
        for event in primary:
            candidates = [
                index for index in remaining
                if event.get("direction") == reviewer[index].get("direction")
                and abs(event["time_s"] - reviewer[index]["time_s"]) <= 0.6
            ]
            closest = (
                min(candidates, key=lambda index: abs(event["frame"] - reviewer[index]["frame"]))
                if candidates
                else None
            )
            if closest is not None:
                remaining.remove(closest)
            groups.append({
                "primary": event,
                "reviewer": reviewer[closest] if closest is not None else None,
            })
        groups.extend({"primary": None, "reviewer": reviewer[index]} for index in sorted(remaining))
        for index, group in enumerate(groups, 1):
            group["group_id"] = f"group-{index:04d}"
        return groups

    def comparison(self, project_id: str, actor: str) -> list[dict[str, Any]]:
        project = self._project(project_id)
        if actor != project["roles"]["primary"]:
            raise ValidationError("owner_forbidden")
        if project["status"] != "adjudication":
            raise ValidationError("rounds_not_submitted")
        return copy.deepcopy(self._groups(project_id))

    def _adjudication(self, project_id: str) -> dict[str, Any]:
        path = self._project_dir(project_id) / "adjudication.json"
        if not path.exists():
            return {"schema_version": 1, "revision": 0, "resolutions": {}, "history": []}
        return self._read_json(path)

    def resolve(
        self,
        project_id: str,
        actor: str,
        group_id: str,
        decision: str,
        note: str,
        combined: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        project = self._project(project_id)
        if actor != project["roles"]["primary"]:
            raise ValidationError("owner_forbidden")
        if project["status"] != "adjudication":
            raise ValidationError("not_adjudicating")
        if decision not in {"primary", "reviewer", "combined", "excluded"}:
            raise ValidationError("invalid_decision")
        if not isinstance(note, str) or not note.strip():
            raise ValidationError("note_required")
        groups = {group["group_id"]: group for group in self._groups(project_id)}
        if group_id not in groups:
            raise ValidationError("group_not_found")
        group = groups[group_id]
        if decision in {"primary", "reviewer"} and group[decision] is None:
            raise ValidationError("decision_event_missing")
        if decision == "combined":
            if combined is None:
                raise ValidationError("combined_required")
            selected = self._validate_event(combined, project["video"])
        else:
            selected = group.get(decision) if decision != "excluded" else None
        adjudication = self._adjudication(project_id)
        before = adjudication["resolutions"].get(group_id)
        resolution = {
            "group_id": group_id,
            "decision": decision,
            "note": note.strip(),
            "actor": actor,
            "event": selected,
        }
        adjudication["resolutions"][group_id] = resolution
        adjudication["history"].append(
            {"action": "resolved", "before": before, "after": resolution}
        )
        adjudication["revision"] += 1
        self._write_json(self._project_dir(project_id) / "adjudication.json", adjudication)
        return copy.deepcopy(resolution)

    def finalize(self, project_id: str, actor: str) -> Path:
        project = self._project(project_id)
        if actor != project["roles"]["primary"]:
            raise ValidationError("owner_forbidden")
        if project["status"] != "adjudication":
            raise ValidationError("not_adjudicating")
        groups = self._groups(project_id)
        adjudication = self._adjudication(project_id)
        if {group["group_id"] for group in groups} != set(adjudication["resolutions"]):
            raise ValidationError("unresolved_groups")
        events = []
        for index, group in enumerate(groups, 1):
            selected = adjudication["resolutions"][group["group_id"]]["event"]
            if selected is None or selected["status"] != "valid":
                continue
            events.append({
                "event_id": f"gt:{project_id}:{index}",
                "track_id": f"manual-{index}",
                "frame": selected["frame"],
                "time_s": selected["time_s"],
                "direction": "Yön 1" if selected["direction"] == 1 else "Yön 2",
                "cls": selected["vehicle_class"],
                "raw_class": selected["vehicle_class"],
                "samples": [
                    {"frame": box["frame"], "bbox": box["xyxy"]} for box in selected["boxes"]
                ],
            })
        result = {
            "schema_version": 1,
            "reviewer": actor,
            "reviewed_at": datetime.now(UTC).isoformat(),
            "source_sha256": project["video"]["sha256"],
            "round_revisions": {role: self._round(project_id, role)["revision"] for role in _ROLES},
            "adjudication_revision": adjudication["revision"],
            "events": events,
        }
        path = self._project_dir(project_id) / "reference-events.json"
        self._write_json(path, result)
        project["status"] = "finalized"
        project["revision"] += 1
        self._write_json(self._project_dir(project_id) / "project.json", project)
        return path
