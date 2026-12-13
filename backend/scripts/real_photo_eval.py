"""Run explicitly to evaluate real photos. Uses the configured provider and incurs usage."""
import json
import hashlib
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.analyzer import live_analyze
from app.config import Settings
from app.sample_data import SAMPLE_PREFERENCE
from app.scoring import need_key

PHOTOS = ROOT / "samples/real_photos"
SOURCES = json.loads((PHOTOS / "sources.json").read_text(encoding="utf-8"))
# Predefined before running. These are presence checks on observation text only.
TARGETS = {
    0: ["淋浴", "花洒", "马桶", "坐便", "洗手", "卫浴", "卫生间"],
    1: ["浴缸", "浴帘", "洗手", "马桶", "卫浴", "卫生间"],
    2: ["淋浴", "花洒", "马桶", "坐便", "台盆", "卫浴", "卫生间"],
    3: ["厨房", "灶", "油烟机", "橱柜", "烤箱"],
    12: ["阳台", "窗", "树", "晾", "绿植"],
    13: ["窗", "空房", "空置", "空屋"],
    14: ["窗", "纱帘", "落地帘"],
}
CASES = [[i] for i in TARGETS] + [[3, 1], [0, 13], [12, 2, 3]]
TEXT = "整租，月租4500元，无额外固定月费，通勤约20分钟。步行五分钟可到超市。卧室朝向小区内部，不靠马路。"
NEEDS = SAMPLE_PREFERENCE["needs"] + [{"text": "有独立书房", "dimension": "living", "hard": False}]


def run(ids):
    paths = [PHOTOS / f"{i}.jpg" for i in ids]
    record = {"photos": [p.name for p in paths]}
    try:
        result = live_analyze(TEXT, paths, settings, NEEDS)
    except Exception as exc:
        return {**record, "error": type(exc).__name__}
    output = result["output"]
    observations = output["observations"]
    visible = " ".join(o["observation"] for o in observations)
    facts = {f["field"]: f["value"] for f in output["facts"]}
    return {**record, "result": result,
            "has_action": any(o["observation"] and o["action"] for o in observations),
            "scene_terms": [[term for term in TARGETS[i] if term in visible] for i in ids],
            "answers": [facts.get(need_key(n["text"])) for n in NEEDS]}


if __name__ == "__main__":
    settings = Settings()
    if settings.ai_mode != "live" or not settings.ai_api_key:
        sys.exit("Requires live model configuration.")
    with ThreadPoolExecutor(max_workers=2) as pool:
        runs = list(pool.map(run, CASES))
    evidence = {"sources": {k: {"url": v, "sha256": hashlib.sha256((PHOTOS/k).read_bytes()).hexdigest()}
                            for k, v in SOURCES.items()},
                "text": TEXT, "needs": NEEDS, "runs": runs}
    destination = ROOT / "docs/evidence/real-photo-results.json"
    if destination.exists():
        from datetime import datetime
        destination = destination.with_stem(destination.stem + datetime.now().strftime("-%Y%m%d-%H%M%S"))
    destination.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
    for row in runs:
        print(row["photos"], row.get("error", "OK"), row.get("scene_terms"), row.get("answers"))
