"""Explicit live test, billed by provider. A new JSON file is created on every run."""
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.analyzer import live_analyze
from app.config import Settings
from app.sample_data import SAMPLE_PREFERENCE
from app.scoring import need_key, score_listing
from real_photo_eval import TARGETS, PHOTOS, SOURCES, NEEDS

CASES = json.loads((ROOT / "samples/photo_cases_36.json").read_text(encoding="utf8"))
SCENES = {
    **TARGETS,
    **dict.fromkeys([20, 21, 22], ["床头", "床铺", "卧室", "枕头", "双人床", "床具", "床单"]),
    **dict.fromkeys([24, 25], ["客厅", "沙发", "茶几"]),
    **dict.fromkeys([28, 29], ["洗衣", "滚筒", "烘干机"]),
    **dict.fromkeys([32, 33], ["书桌", "电脑", "显示器", "办公桌", "工作台", "工作区"]),
    **dict.fromkeys([36, 37], ["阳台", "露台", "护栏", "栏杆"]),
}
PREF = {**SAMPLE_PREFERENCE, "needs": NEEDS}


def evaluate(case, result):
    output = result["output"]
    fields = {}
    for item in output["facts"]:
        key = item["field"]
        if key in fields and fields[key] != item["value"]:
            fields[key] = None
        else:
            fields[key] = item["value"]
    group = score_listing(fields, PREF)["group"]
    study = fields.get(need_key("有独立书房"))
    observations = output["observations"]
    visible = " ".join(o["observation"] for o in observations)
    terms = [[term for term in SCENES[int(Path(file).stem)] if term in visible] for file in case["photos"]]
    return {"group": group, "study": study, "scene_terms": terms, "group_ok": group == case["group"],
            "study_ok": study is case["study"], "scene_ok": all(terms),
            "has_action": any(bool(o["action"] and o["observation"]) for o in observations)}


def run(case):
    try:
        result = live_analyze(case["text"], [PHOTOS / f for f in case["photos"]], settings, NEEDS)
        return {"id": case["id"], **evaluate(case, result), "result": result}
    except Exception as exc:
        return {"id": case["id"], "error": type(exc).__name__}


if __name__ == "__main__":
    settings = Settings()
    if settings.ai_mode != "live" or not settings.ai_api_key:
        sys.exit("Requires live model configuration.")
    files = sorted({name for case in CASES for name in case["photos"]})
    evidence = {"cases": CASES, "needs": NEEDS, "budget": PREF["budget"], "targets": SCENES,
                "sources": {f: {"url": SOURCES[f], "sha256": hashlib.sha256((PHOTOS/f).read_bytes()).hexdigest()}
                            for f in files}, "runs": []}
    destination = ROOT / "docs/evidence/photo-36.json"
    if destination.exists():
        destination = destination.with_stem(destination.stem + datetime.now().strftime("-%Y%m%d-%H%M%S"))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(run, CASES):
            evidence["runs"].append(row)
            destination.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf8")
            print(row["id"], row.get("error", "OK"), row.get("group_ok"), row.get("study_ok"), row.get("scene_ok"), flush=True)
