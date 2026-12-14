"""Measure the text cases excluded from the initial live subset."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

from run_benchmark import DATASET, REPO, Settings, PROMPT_VERSION, _run_live_one


def main():
    settings = Settings()
    if settings.ai_model != "deepseek-flash" or settings.ai_mode != "live":
        raise SystemExit("Requires configured DeepSeek Flash.")
    cases = [c for c in DATASET["text_cases"] if not c.get("live_subset")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda case: _run_live_one("text", case, settings), cases))
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = REPO / "docs" / "evidence" / f"deepseek-additional-{stamp}.json"
    out.write_text(json.dumps({"model": settings.ai_model, "prompt": PROMPT_VERSION, "cases": rows},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(out.name)
    for row in rows:
        ev = row["eval"]
        print(row["id"], ev["group_ok"], ev["missed_fields"], ev["forbidden_returned"])


if __name__ == "__main__":
    main()
