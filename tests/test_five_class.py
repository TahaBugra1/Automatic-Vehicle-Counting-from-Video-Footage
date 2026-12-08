import json
import shutil
import subprocess
from pathlib import Path

from eval.finetune_data import CLASSES
from visionflow.model_registry import COCO_CLASS_MAP
from visionflow.models import VehicleClass


def test_bicycle_is_counted_target_with_stable_ids():
    assert [c.value for c in VehicleClass] == ["car", "bus", "truck", "motorcycle", "bicycle"]
    assert COCO_CLASS_MAP[1] == VehicleClass.bicycle
    assert CLASSES == ("car", "bus", "truck", "motorcycle", "bicycle")


def test_bicycle_localized_for_ui_and_reports():
    from visionflow.reporting import render_html_report

    # Public report API is exercised elsewhere; inspect both localization dictionaries here.
    text = Path("src/visionflow/reporting.py").read_text(encoding="utf-8")
    raw = Path("web/i18n.js").read_text(encoding="utf-8")
    i18n = json.loads(raw.split("window.I18N = ", 1)[1].rstrip().removesuffix(";"))
    assert i18n["tr"]["class.bicycle"] == "Bisiklet"
    assert i18n["en"]["class.bicycle"] == "Bicycle"
    assert '"bicycle": "Bisiklet"' in text
    assert '"bicycle": "Bicycle"' in text
    assert render_html_report


def test_saved_annotation_migration_preserves_work_and_requires_bicycle_review():
    node = shutil.which("node")
    assert node, "Node required for annotation regression"
    script = """
const a=require(process.argv[1]);
const old={dataset_id:'same',classes:['car','bus','truck','motorcycle'],
 frames:[{id:'f',reviewed:true,complete:true,reviewer:'Taha',annotations:[
 {object_id:'x',class:'bus',bbox:[1,1,5,5],identity_verified:true}]},
 {id:'excluded',excluded:true,exclusion_reason:'unclear',annotations:[]}]};
const migrated=a.migrateData(old);
if(migrated.frames[0].annotations[0].class!=='bus')throw Error('label lost');
if(migrated.frames[0].reviewed || migrated.frames[0].complete)
 throw Error('old completeness trusted');
if(migrated.frames[0].previous_review.reviewer!=='Taha')throw Error('review lost');
if(!migrated.frames[1].excluded)throw Error('exclusion lost');
if(migrated.classes[4]!=='bicycle')throw Error('scope not upgraded');
migrated.frames[0].reviewed=true;migrated.frames[0].complete=true;
if(!a.migrateData(migrated).frames[0].reviewed)throw Error('migration repeated');
"""
    result = subprocess.run(
        [node, "-e", script, str(Path("eval/pilot_annotation.js").resolve())],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_bicycle_crossing_reaches_totals_csv_and_html(tmp_path):
    import csv
    from dataclasses import replace

    from fakes import LINE, FakeSource, make_video

    from visionflow.export import write_csv, write_summary_csv
    from visionflow.jobs import JobStatus, VideoJob, build_result
    from visionflow.pipeline import ProcessOptions, process_video
    from visionflow.reporting import read_crossing_rows, render_html_report

    class BikeSource(FakeSource):
        def frames(self, *args, **kwargs):
            for frame in super().frames(*args, **kwargs):
                yield replace(
                    frame,
                    detections=[replace(d, cls=VehicleClass.bicycle) for d in frame.detections],
                )

    result = process_video(make_video(tmp_path / "bike.avi"), LINE, ProcessOptions(), BikeSource())
    assert result.summary.total_count == 1
    assert result.summary.by_class[VehicleClass.bicycle] == 1
    job = VideoJob("a" * 32, "bike", LINE, JobStatus.DONE, 1.0, None)
    data = build_result(job, ProcessOptions(), result)
    assert data["by_class"]["bicycle"] == 1
    path = tmp_path / "events.csv"
    write_csv(result, "bike", path)
    rows = read_crossing_rows(path)
    assert rows[0]["cls"] == "bicycle"
    summary = tmp_path / "summary.csv"
    write_summary_csv(result, "bike", "model", summary)
    with summary.open(encoding="utf-8-sig", newline="") as f:
        assert dict(list(csv.reader(f))[1:])["bicycle"] == "1"
    for lang, label in [("tr", "Bisiklet"), ("en", "Bicycle")]:
        assert label in render_html_report(data, rows, lang)


def test_legacy_report_does_not_chart_unknown_bicycle_zero():
    from visionflow.reporting import render_html_report

    legacy = {"by_class": {}, "total_count": 0, "totals": {}, "duration_s": 5}
    html = render_html_report(legacy, [], "en")
    assert "Bicycle: 0" not in html
    assert "Not available" in html


def test_legacy_registry_entry_does_not_break_builtin_startup(tmp_path):
    from visionflow.model_registry import load_registry

    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "id": "old",
                        "weights": "old.pt",
                        "sha256": "0" * 64,
                        "class_map": {
                            str(i): c for i, c in enumerate(["car", "bus", "truck", "motorcycle"])
                        },
                        "names": {
                            str(i): c for i, c in enumerate(["car", "bus", "truck", "motorcycle"])
                        },
                    }
                ]
            }
        )
    )
    assert load_registry(path) == {}


def test_import_rejects_malformed_draft_before_replacing_saved_work():
    script = """
const a=require(process.argv[1]);
const original={dataset_id:'same',classes:['car','bus','truck','motorcycle','bicycle'],
 frames:[{id:'f',image:'f.jpg',sha256:'hash',width:10,height:10,annotations:[]}]};
const bad=JSON.parse(JSON.stringify(original));bad.frames[0].annotations=null;
let rejected=false;try{a.restoreData(original,bad)}catch(_){rejected=true}
if(!rejected)throw Error('malformed import accepted');
"""
    result = subprocess.run(
        [shutil.which("node"), "-e", script, str(Path("eval/pilot_annotation.js").resolve())],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
