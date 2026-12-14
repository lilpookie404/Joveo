"""Offline checks for the evaluation harness, not model accuracy claims."""

import json
from pathlib import Path

from evals.evaluate_fresh import compare


def test_scoring_counts_missing_records_false_positives_and_frozen_aliases():
    cases = [
        dict(posting_id="one", relevant=True, skills=["nodejs", "sql"], aliases={}),
        dict(posting_id="two", relevant=False, skills=[], aliases={}),
        dict(
            posting_id="three", relevant=True, skills=["linux"], aliases={"embedded linux": "linux"}
        ),
    ]
    actual = [
        dict(posting_id="one", relevant=True, skills=[dict(name="Node.js"), dict(name="AI")]),
        dict(posting_id="three", relevant=True, skills=[dict(name="Embedded Linux")]),
    ]
    counts, rows = compare(cases, actual)
    assert counts == dict(relevance_correct=2, cases=3, skill_tp=2, skill_fp=1, skill_fn=1)
    assert rows[0]["missed_skills"] == ["sql"]
    assert rows[0]["unexpected_skills"] == ["ai"]
    assert rows[1]["actual_relevant"] is None


def test_fresh_sources_are_disjoint_from_original_regression_samples():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "evals/fresh_postings.json").read_text())
    sources = {p["id"] for p in data["postings"]}
    assert len(sources) == len(data["postings"])
    previous = {
        p["id"]
        for path in (root / "samples").glob("*/brief.json")
        for p in json.loads(path.read_text())["sources"]
    }
    assert sources.isdisjoint(previous)
    for group in data["requests"]:
        ids = [c["posting_id"] for c in group["cases"]]
        assert len(ids) == len(set(ids))
        assert set(ids) <= sources


def test_confirmation_labels_use_sources_unseen_in_development():
    root = Path(__file__).resolve().parents[1]
    development = json.loads((root / "evals/fresh_postings.json").read_text())
    confirmation = json.loads((root / "evals/confirmation_postings.json").read_text())
    assert {p["id"] for p in development["postings"]}.isdisjoint(
        p["id"] for p in confirmation["postings"]
    )
