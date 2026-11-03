"""Spatially evidenced event matching."""

import math
from dataclasses import dataclass

from .events import EvalEvent


@dataclass(frozen=True, slots=True)
class MatchProtocol:
    max_time_s: float
    min_mean_iou: float
    frozen: bool


@dataclass(frozen=True, slots=True)
class MatchResult:
    pairs: dict[str, str]
    unresolved: tuple[str, ...]


def match_crossings(
    pred: list[EvalEvent], gt: list[EvalEvent], protocol: MatchProtocol,
    adjudicated: dict[str, str] | None = None, *, confirmed_unmatched: tuple[str, ...] = (),
) -> MatchResult:
    """Match only one-to-one, spatially supported crossings; defer ambiguities."""
    if not (math.isfinite(protocol.max_time_s) and protocol.max_time_s > 0):
        raise ValueError("invalid time tolerance")
    if not (math.isfinite(protocol.min_mean_iou) and 0 < protocol.min_mean_iou <= 1):
        raise ValueError("invalid IoU threshold")
    pmap = {event.event_id: event for event in pred}
    gmap = {event.event_id: event for event in gt}
    if len(pmap) != len(pred) or len(gmap) != len(gt):
        raise ValueError("duplicate event id")
    if any(not key.startswith("pred:") for key in pmap) or any(
        not key.startswith("gt:") for key in gmap
    ):
        raise ValueError("event id namespace mismatch")
    choices = dict(adjudicated or {})
    unmatched = set(confirmed_unmatched)
    if not unmatched <= (set(pmap) | set(gmap)):
        raise ValueError("unknown confirmed unmatched id")
    if any(pid not in pmap or gid not in gmap for pid, gid in choices.items()):
        raise ValueError("unknown adjudicated event")
    if len(set(choices.values())) != len(choices) or unmatched.intersection(
        set(choices) | set(choices.values())
    ):
        raise ValueError("conflicting adjudication")
    if any(
        pmap[pid].direction != gmap[gid].direction or
        abs(pmap[pid].time_s - gmap[gid].time_s) > protocol.max_time_s + 1e-9
        for pid, gid in choices.items()
    ):
        raise ValueError("adjudication contradicts direction or time")
    pairs = dict(choices)
    remaining_p = set(pmap) - set(pairs) - unmatched
    remaining_g = set(gmap) - set(pairs.values()) - unmatched
    edges: set[tuple[str, str]] = set()
    lacking_evidence: set[tuple[str, str]] = set()
    for pid in remaining_p:
        p = pmap[pid]
        for gid in remaining_g:
            g = gmap[gid]
            if p.direction != g.direction or (
                abs(p.time_s - g.time_s) > protocol.max_time_s + 1e-9
            ):
                continue
            pboxes = {sample.frame: sample.bbox for sample in p.samples}
            gboxes = {sample.frame: sample.bbox for sample in g.samples}
            common = pboxes.keys() & gboxes.keys()
            if not common:
                lacking_evidence.add((pid, gid))
            elif sum(_iou(pboxes[f], gboxes[f]) for f in common) / len(common) >= (
                protocol.min_mean_iou
            ):
                edges.add((pid, gid))
    while True:
        singleton = [
            (pid, gid) for pid, gid in sorted(edges)
            if sum(a == pid for a, _ in edges) == 1 and sum(b == gid for _, b in edges) == 1
        ]
        if not singleton:
            break
        for pid, gid in singleton:
            pairs[pid] = gid
            edges = {(a, b) for a, b in edges if a != pid and b != gid}
    unresolved_edges = edges | {
        (pid, gid) for pid, gid in lacking_evidence
        if pid not in pairs and gid not in pairs.values()
    }
    unresolved = tuple(sorted({event_id for edge in unresolved_edges for event_id in edge}))
    return MatchResult(pairs, unresolved)


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    overlap = max(0.0, right - left) * max(0.0, bottom - top)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - overlap
    return overlap / union if union > 0 else 0.0
