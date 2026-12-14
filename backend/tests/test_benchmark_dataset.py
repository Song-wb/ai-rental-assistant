"""Parametrized regression suite over all 34 labeled cases in samples/eval_dataset.json."""

import json
from pathlib import Path

import pytest

from app.analyzer import sample_analyze
from app.sample_data import SAMPLE_PREFERENCE
from app.scoring import score_listing

DATASET_PATH = Path(__file__).resolve().parents[2] / "samples" / "eval_dataset.json"
DATASET = json.loads(DATASET_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", DATASET["text_cases"], ids=[c["id"] for c in DATASET["text_cases"]])
def test_text_benchmark_case(case):
    result = sample_analyze(case["text"], image_count=0)
    output = result["output"]
    facts = {item["field"]: item["value"] for item in output["facts"]}

    # 100% citation grounding: every excerpt must exist verbatim in original text
    for item in output["facts"]:
        assert item["excerpt"] and item["excerpt"] in case["text"]

    # Expected extracted facts match
    for field, expected_value in case.get("expected_facts", {}).items():
        assert field in facts, f"{case['id']} missing field {field}"
        assert facts[field] == expected_value

    # Forbidden (unknown/conflicting) facts must NOT be emitted
    for forbidden in case.get("forbidden_facts", []):
        assert forbidden not in facts, f"{case['id']} must keep {forbidden} unknown"

    # Expected observation categories (fee / conflict / instruction)
    categories = {obs["category"] for obs in output["observations"]}
    for expected_cat in case.get("expected_observation_categories", []):
        assert expected_cat in categories, f"{case['id']} missing observation {expected_cat}"

    # Deterministic grouping under SAMPLE_PREFERENCE
    scored = score_listing(facts, SAMPLE_PREFERENCE)
    assert scored["group"] == case["expected_group_default"]


@pytest.mark.parametrize("case", DATASET["image_cases"], ids=[c["id"] for c in DATASET["image_cases"]])
def test_image_benchmark_case(case):
    result = sample_analyze(case["text"], image_count=1)
    output = result["output"]

    for item in output["facts"]:
        assert item["excerpt"] and item["excerpt"] in case["text"]

    has_lighting = any(obs["category"] == "lighting" for obs in output["observations"])
    assert has_lighting is case["expect_observation"]

    joined = " ".join(
        f"{obs.get('observation', '')} {obs.get('limitation', '')}"
        for obs in output["observations"]
    )
    for bad_word in case.get("forbidden_claim_words", []):
        assert bad_word not in joined
