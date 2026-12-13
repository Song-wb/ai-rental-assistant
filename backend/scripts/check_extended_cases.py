"""Evaluate the extra synthetic text cases and remaining image cases once per run."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

from run_benchmark import DATASET, REPO, Settings, PROMPT_VERSION, _run_live_one


def main():
    settings = Settings()
    if settings.ai_model != "deepseek-flash" or settings.ai_mode != "live":
        raise SystemExit("Requires configured DeepSeek Flash.")
    texts = json.loads((REPO / "samples/eval_extension.json").read_text(encoding="utf-8"))
    tasks = [("text", case) for case in texts] + [
        ("image", case) for case in DATASET["image_cases"] if not case.get("live_subset")
    ]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = REPO / "docs/evidence" / f"deepseek-extended-{stamp}.json"
    results = {"model": settings.ai_model, "prompt": PROMPT_VERSION, "cases": []}

    def measure(task):
        kind, case = task
        try:
            return _run_live_one(kind, case, settings)
        except Exception as exc:
            return {"id": case["id"], "kind": kind, "error": type(exc).__name__}

    with ThreadPoolExecutor(max_workers=2) as pool:
        for row in pool.map(measure, tasks):
            print(row["id"], row.get("error", "ok"), flush=True)
            results["cases"].append(row)
            out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
            if len(results["cases"]) == 2 and all("error" in r for r in results["cases"]):
                raise SystemExit("Check live access before retrying.")
    print(out.name)


if __name__ == "__main__":
    main()
