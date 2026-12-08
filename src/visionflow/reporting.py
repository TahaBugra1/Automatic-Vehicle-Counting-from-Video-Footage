"""Offline presentation helpers; counts always derive from counted crossing events."""

import csv
import math
from collections import Counter
from html import escape
from pathlib import Path

from .export import CROSSING, CSV_COLUMNS, CSV_ENCODING, MISSED
from .models import CrossingEvent, Direction, VehicleClass
from .suspicion import FlagKind

COLORS = ("#2563eb", "#d97706", "#059669", "#9333ea", "#dc2626")
TEXT = {
    "en": {
        "title": "Vehicle counting report",
        "video": "Video",
        "model": "Model",
        "imgsz": "Detection resolution",
        "duration": "Duration (s)",
        "fps": "Video FPS",
        "speed": "Processing FPS",
        "line": "Counting line (normalized coordinates)",
        "tracks": "Observed track IDs",
        "crossings": "Vehicles crossing the line",
        "track_note": (
            "Track IDs are not unique physical vehicles: one vehicle may receive multiple IDs."
        ),
        "unavailable": "Not available",
        "directions": "By direction",
        "classes": "By class",
        "minute": "Minute",
        "count": "Count",
        "time": "Time (s)",
        "frame": "Frame",
        "track": "Track ID",
        "class": "Class",
        "direction": "Direction",
        "confidence": "Confidence",
        "flags": "Suspicious events",
        "detail": "Detail",
        "kind": "Reason",
        "events": "Crossing events",
        "empty": "No records.",
        "dir1": "Direction 1",
        "dir2": "Direction 2",
        "timeline": "Crossings per minute",
        "class_timeline": "Classes per minute",
        "reliability": "Experimental reliability",
        "experimental": "Experimental indicator; not a guarantee of accuracy.",
        "calibrated": "Reported reliability",
        "possible": "Possible extra / missed crossings",
        "car": "Car",
        "bus": "Bus",
        "truck": "Truck",
        "motorcycle": "Motorcycle",
        "bicycle": "Bicycle",
        "HIGH": "High",
        "MEDIUM": "Medium",
        "LOW": "Low",
        "UNKNOWN": "Unknown",
    },
    "tr": {
        "title": "Araç sayım raporu",
        "video": "Video",
        "model": "Model",
        "imgsz": "Algılama çözünürlüğü",
        "duration": "Süre (sn)",
        "fps": "Video kare/sn",
        "speed": "İşleme kare/sn",
        "line": "Sayım çizgisi (normalize koordinatlar)",
        "tracks": "Gözlenen takip kimlikleri",
        "crossings": "Çizgiden geçen araçlar",
        "track_note": (
            "Takip kimlikleri benzersiz fiziksel araçlar değildir; aynı araç "
            "birden fazla kimlik alabilir."
        ),
        "unavailable": "Veri mevcut değil",
        "directions": "Yöne göre",
        "classes": "Sınıfa göre",
        "minute": "Dakika",
        "count": "Sayı",
        "time": "Zaman (sn)",
        "frame": "Kare",
        "track": "Takip kimliği",
        "class": "Sınıf",
        "direction": "Yön",
        "confidence": "Güven",
        "flags": "Şüpheli olaylar",
        "detail": "Açıklama",
        "kind": "Neden",
        "events": "Geçiş kayıtları",
        "empty": "Kayıt yok.",
        "dir1": "Yön 1",
        "dir2": "Yön 2",
        "timeline": "Dakikalık geçiş sayıları",
        "class_timeline": "Dakikalık sınıf dağılımı",
        "reliability": "Deneysel güvenilirlik",
        "experimental": "Deneysel gösterge; doğruluk garantisi değildir.",
        "calibrated": "Raporlanan güvenilirlik",
        "possible": "Olası fazla / eksik geçiş",
        "car": "Otomobil",
        "bus": "Otobüs",
        "truck": "Kamyon",
        "motorcycle": "Motosiklet",
        "bicycle": "Bisiklet",
        "HIGH": "Yüksek",
        "MEDIUM": "Orta",
        "LOW": "Düşük",
        "UNKNOWN": "Bilinmiyor",
    },
}


FLAG_LABELS = {
    lang: dict(zip(FlagKind, labels, strict=True))
    for lang, labels in {
        "en": [
            "Possibly missed vehicle",
            "Possible double count",
            "Unstable crossing",
            "Weak detection",
            "Uncertain class",
            "Crowded crossing",
        ],
        "tr": [
            "Olası kaçırılan araç",
            "Olası çift sayım",
            "Kararsız geçiş",
            "Zayıf tespit",
            "Sınıf belirsiz",
            "Kalabalık geçiş",
        ],
    }.items()
}
for _lang, _values in {
    "en": {
        "status": "Count inclusion",
        "included": "Included in count",
        "excluded": "Not included in count",
    },
    "tr": {
        "status": "Sayıma dahil olma",
        "included": "Sayıma dahil",
        "excluded": "Sayıma dahil değil",
    },
}.items():
    TEXT[_lang].update(_values)


def class_timeline(events: list[CrossingEvent], duration_s: float) -> list[dict[str, int]]:
    """Use the same minute boundaries and duration padding as the direction summary."""
    n = max(1, math.ceil(duration_s / 60)) if math.isfinite(duration_s) and duration_s > 0 else 1
    n = max([n] + [max(0, int(e.time_s // 60)) + 1 for e in events])
    bins = [{"minute": minute, **{cls.value: 0 for cls in VehicleClass}} for minute in range(n)]
    for event in events:
        bins[max(0, int(event.time_s // 60))][event.cls.value] += 1
    return bins


def read_crossing_rows(path: Path) -> list[dict[str, str]]:
    """Validate the existing BOM CSV; possible misses never become counted events."""
    fields = ("frame", "time_s", "track_id", "cls", "direction", "flags", "confidence")
    crossings = []
    with path.open(encoding=CSV_ENCODING, newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(CSV_COLUMNS):
            raise ValueError("invalid crossing CSV header")
        for row in reader:
            if row.get(CSV_COLUMNS[0]) == MISSED:
                continue
            if row.get(CSV_COLUMNS[0]) != CROSSING or None in row or None in row.values():
                raise ValueError("invalid crossing CSV row")
            item = dict(zip(fields, (row[key] for key in CSV_COLUMNS[2:]), strict=True))
            VehicleClass(item["cls"])
            Direction(item["direction"])
            for key in ("frame", "track_id"):
                if int(item[key]) < 0:
                    raise ValueError("negative crossing identifier")
            time_s, confidence = float(item["time_s"]), float(item["confidence"])
            if not math.isfinite(time_s) or time_s < 0 or not 0 <= confidence <= 1:
                raise ValueError("invalid crossing time or confidence")
            crossings.append(item)
    return crossings


def _count(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError("invalid count")
    return value


def _row_time(row: dict[str, str], result: dict) -> float:
    """Recover frame-accurate time; the CSV is deliberately rounded for display."""
    shown = float(row["time_s"])
    fps = float(result.get("fps", 0))
    if math.isfinite(fps) and fps > 0:
        exact = int(row["frame"]) / fps
        if abs(exact - shown) > 0.005001:
            raise ValueError("CSV frame and time disagree")
        return exact
    return shown


def _validated_bins(result: dict, rows: list[dict[str, str]]) -> list[dict[str, int]]:
    counts = Counter(r["cls"] for r in rows)
    if _count(result["total_count"]) != len(rows):
        raise ValueError("crossing total differs from CSV")
    supplied = result["by_class"]
    if set(supplied) - {cls.value for cls in VehicleClass}:
        raise ValueError("unknown result class")
    if any(_count(supplied.get(c.value, 0)) != counts[c.value] for c in VehicleClass):
        raise ValueError("class total differs from CSV")
    directions = Counter(r["direction"] for r in rows)
    if any(_count(result["totals"].get(d.value, 0)) != directions[d.value] for d in Direction):
        raise ValueError("direction total differs from CSV")
    events = [
        CrossingEvent(
            int(r["frame"]),
            _row_time(r, result),
            int(r["track_id"]),
            VehicleClass(r["cls"]),
            Direction(r["direction"]),
            float(r["confidence"]),
        )
        for r in rows
    ]
    expected = class_timeline(events, float(result.get("duration_s", 0)))
    bins = result.get("class_timeline")
    if bins is None:
        return expected
    if not isinstance(bins, list) or not bins:
        raise ValueError("invalid class timeline")
    normalized = [
        {
            "minute": _count(b["minute"]),
            **{c.value: _count(b.get(c.value, 0)) for c in VehicleClass},
        }
        for b in bins
    ]
    if normalized != expected:
        raise ValueError("per-minute class counts differ from crossing events")
    return normalized


def _direction_bins(result: dict, rows: list[dict[str, str]], count: int) -> list[dict[str, int]]:
    expected = [{"minute": i, "one": 0, "two": 0} for i in range(count)]
    for row in rows:
        minute = max(0, int(_row_time(row, result) // 60))
        key = "one" if row["direction"] == Direction.ONE.value else "two"
        expected[minute][key] += 1
    supplied = result.get("timeline")
    if supplied is None:
        return expected
    if not isinstance(supplied, list):
        raise ValueError("invalid direction timeline")
    normalized = [{key: _count(b[key]) for key in ("minute", "one", "two")} for b in supplied]
    if normalized != expected:
        raise ValueError("per-minute direction counts differ from crossing events")
    return normalized


def _flag_text(value: str, lang: str) -> str:
    return "; ".join(
        FLAG_LABELS[lang].get(token.strip(), token.strip())
        for token in value.split(";")
        if token.strip()
    )


def _table(headers: list[str], rows: list[list[object]], empty: str) -> str:
    head = "".join("<th scope='col'>" + escape(h) + "</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join("<td>" + escape(str(v)) + "</td>" for v in row) + "</tr>" for row in rows
    )
    if not rows:
        body = f"<tr><td colspan='{len(headers)}'>{escape(empty)}</td></tr>"
    return (
        f"<div class='table-wrap'><table><thead><tr>{head}</tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def _chart(bins: list[dict], series: list[tuple[str, str]], title: str, text: dict) -> str:
    """Inline SVG with an accessible title/description and a visible series legend."""
    width, height, left, top, bottom = 960, 260, 55, 28, 208
    maximum = max(1, *(sum(b.get(key, 0) for key, _ in series) for b in bins))
    group = (width - left - 15) / max(len(bins), 1)
    parts = [
        f"<svg viewBox='0 0 {width} {height}' role='img' xmlns='http://www.w3.org/2000/svg'>",
        "<title>" + escape(title) + "</title>",
        "<desc>" + escape(text["minute"] + " / " + text["count"]) + "</desc>",
    ]
    for step in range(5):
        value = maximum * step / 4
        y = bottom - (bottom - top) * step / 4
        parts.append(f"<line x1='{left}' x2='945' y1='{y}' y2='{y}' stroke='#cbd5e1'/>")
        parts.append(f"<text x='48' y='{y + 4}' text-anchor='end'>{value:g}</text>")
    for i, bin_ in enumerate(bins):
        y = bottom
        for j, (key, label) in enumerate(series):
            value = bin_.get(key, 0)
            bar_h = value / maximum * (bottom - top)
            y -= bar_h
            x = left + group * i + group * 0.15
            parts.append(
                f"<rect x='{x}' y='{y}' width='{group * 0.7}' height='{bar_h}' "
                f"fill='{COLORS[j]}'><title>{escape(label)}: {value}</title></rect>"
            )
        if i % max(1, math.ceil(len(bins) / 12)) == 0:
            parts.append(
                f"<text x='{left + group * (i + 0.5)}' y='225' text-anchor='middle'>{i + 1}</text>"
            )
    parts.append(
        f"<text x='480' y='251' text-anchor='middle'>{escape(text['minute'])}</text></svg>"
    )
    legend = "".join(
        f"<span><i style='background:{COLORS[i]}'></i>{escape(label)}</span>"
        for i, (_, label) in enumerate(series)
    )
    return "".join(parts) + "<div class='legend'>" + legend + "</div>"


def render_html_report(result: dict, crossings: list[dict[str, str]], lang: str) -> str:
    """Return an escaped, standalone report; reject internally inconsistent count data."""
    lang = lang if lang in TEXT else "tr"
    text = TEXT[lang]
    bins = _validated_bins(result, crossings)
    directions = [d.value for d in Direction]
    track_count = result.get("track_count")
    if track_count is not None:
        _count(track_count)
    metrics = [
        [text["video"], result.get("video_name", "")],
        [text["model"], result.get("model_name", text["unavailable"])],
        [text["imgsz"], result.get("imgsz", text["unavailable"])],
        [text["duration"], result.get("duration_s", text["unavailable"])],
        [text["fps"], result.get("fps", text["unavailable"])],
        [text["speed"], result.get("processing_fps", text["unavailable"])],
        [text["line"], result.get("line", text["unavailable"])],
        [text["tracks"], text["unavailable"] if track_count is None else track_count],
        [text["crossings"], result["total_count"]],
    ]

    def heading(key):
        return "<h2>" + escape(text[key]) + "</h2>"

    def table(headers, rows):
        return _table(headers, rows, text["empty"])

    content = [table([text["video"], text["count"]], metrics)]
    content.append("<p class='note'>" + escape(text["track_note"]) + "</p>")
    level = result.get("reliability", "UNKNOWN")
    content.append(
        "<p>" + escape(text["reliability"] + ": " + text.get(level, str(level))) + "</p>"
    )
    if result.get("reliability_calibrated") is not True:
        content.append("<p class='note'>" + escape(text["experimental"]) + "</p>")
    content.append(
        "<p>"
        + escape(
            text["possible"]
            + ": "
            + str(result.get("too_many", 0))
            + " / "
            + str(result.get("too_few", 0))
        )
        + "</p>"
    )
    content.extend(
        [
            heading("directions"),
            table(
                [text["direction"], text["count"]],
                [
                    [text[f"dir{i + 1}"], result["totals"].get(d, 0)]
                    for i, d in enumerate(directions)
                ],
            ),
            heading("classes"),
            table(
                [text["class"], text["count"]],
                [
                    [
                        text[c.value],
                        (
                            text["unavailable"]
                            if c == VehicleClass.bicycle
                            and "bicycle" not in result.get("counted_classes", [])
                            and "bicycle" not in result["by_class"]
                            else result["by_class"].get(c.value, 0)
                        ),
                    ]
                    for c in VehicleClass
                ],
            ),
        ]
    )
    direction_bins = _direction_bins(result, crossings, len(bins))
    content.extend(
        [
            heading("timeline"),
            _chart(
                direction_bins,
                [("one", text["dir1"]), ("two", text["dir2"])],
                text["timeline"],
                text,
            ),
            heading("class_timeline"),
            _chart(
                bins,
                [
                    (c.value, text[c.value])
                    for c in VehicleClass
                    if c != VehicleClass.bicycle
                    or "bicycle" in result.get("counted_classes", [])
                    or "bicycle" in result["by_class"]
                ],
                text["class_timeline"],
                text,
            ),
            heading("flags"),
            table(
                [text["track"], text["time"], text["kind"], text["status"], text["detail"]],
                [
                    [
                        f.get("track_id", ""),
                        f.get("time_s", ""),
                        _flag_text(str(f.get("kind", "")), lang),
                        (
                            text["included"]
                            if f.get("counted") is True
                            else text["excluded"]
                            if f.get("counted") is False
                            else text["unavailable"]
                        ),
                        f.get("detail", ""),
                    ]
                    for f in result.get("flags", [])
                ],
            ),
            heading("events"),
            table(
                [
                    text["frame"],
                    text["time"],
                    text["track"],
                    text["class"],
                    text["direction"],
                    text["confidence"],
                    text["flags"],
                ],
                [
                    [
                        r["frame"],
                        r["time_s"],
                        r["track_id"],
                        text[r["cls"]],
                        text["dir1"] if r["direction"] == directions[0] else text["dir2"],
                        r["confidence"],
                        _flag_text(r["flags"], lang),
                    ]
                    for r in crossings
                ],
            ),
        ]
    )
    title = escape(text["title"])
    style = """
body{font:16px system-ui,sans-serif;color:#172033;background:#f1f5f9;margin:0;padding:24px}
main{max-width:1050px;margin:auto;background:white;padding:32px;border-radius:12px}
h1{font-size:1.8rem}h2{margin-top:2rem;border-bottom:1px solid #cbd5e1;padding-bottom:8px}
table{width:100%;border-collapse:collapse;margin:12px 0}th,td{padding:9px;text-align:left;
border-bottom:1px solid #e2e8f0;overflow-wrap:anywhere}th{background:#f1f5f9}
.table-wrap{overflow:auto}.note{color:#475569;font-size:.95rem}
svg{width:100%;height:auto}svg text{font:13px system-ui,sans-serif;fill:#334155}
.legend{display:flex;gap:20px;flex-wrap:wrap}.legend i{display:inline-block;width:12px;
height:12px;margin-right:6px;border-radius:2px}
@media(max-width:600px){body{padding:8px}main{padding:16px}th,td{padding:6px;font-size:.85rem}}
@media print{body{padding:0;background:white}main{padding:0;max-width:none}
.table-wrap{overflow:visible}
thead{display:table-header-group}tr,svg{break-inside:avoid}h2{break-after:avoid}th,td{font-size:10pt}
*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
"""
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{title}</title><style>{style}</style></head><body><main>"
        f"<h1>{title}</h1>" + "".join(content) + "</main></body></html>"
    )
