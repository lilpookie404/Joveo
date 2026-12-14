"""Opt-in live extraction evaluation over frozen, freshly collected posting labels."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from langchain_core.tools import tool

from talent_scout.analysis import canonical
from talent_scout.config import load_model
from talent_scout.graph import create_graph
from talent_scout.schemas import Posting, Request, SearchArgs


def compare(cases, entries):
    """Exact concept matching after predeclared aliases; no post-hoc fuzzy matching."""
    actual = {entry["posting_id"]: entry for entry in entries}
    rows = []
    counts = dict(relevance_correct=0, cases=len(cases), skill_tp=0, skill_fp=0, skill_fn=0)
    for case in cases:
        entry = actual.get(case["posting_id"])
        predicted_relevance = entry["relevant"] if entry else None
        counts["relevance_correct"] += predicted_relevance == case["relevant"]
        aliases = case["aliases"]
        observed = (
            {aliases.get(canonical(s["name"]), canonical(s["name"])) for s in entry["skills"]}
            if entry and entry["relevant"]
            else set()
        )
        expected = set(case["skills"])
        tp, fp, fn = observed & expected, observed - expected, expected - observed
        counts["skill_tp"] += len(tp)
        counts["skill_fp"] += len(fp)
        counts["skill_fn"] += len(fn)
        rows.append(
            dict(
                posting_id=case["posting_id"],
                expected_relevant=case["relevant"],
                actual_relevant=predicted_relevance,
                unexpected_skills=sorted(fp),
                missed_skills=sorted(fn),
                retained_expected_skills=sorted(tp),
            )
        )
    return counts, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=Path("evals/fresh_postings.json"))
    args = parser.parse_args()
    if not args.live:
        parser.error("--live is required for paid model calls")
    if args.output.exists():
        parser.error("Output already exists")
    root = Path(__file__).resolve().parents[1]
    data_path = args.dataset.resolve()
    data = json.loads(data_path.read_text())
    sources = {p["id"]: Posting.model_validate(p) for p in data["postings"]}
    model = load_model()

    @tool(args_schema=SearchArgs)
    def search_jobs(country: str, keywords: str, location: str, max_days_old: int, page: int):
        """Unused: evaluation starts after fetching captured source evidence."""
        raise AssertionError("Evaluation must not fetch jobs")

    result = dict(
        evaluated_at=datetime.now(UTC).isoformat(),
        model=model.model_name,
        labels_sha256=hashlib.sha256(data_path.read_bytes()).hexdigest(),
        graph_sha256=hashlib.sha256((root / "talent_scout/graph.py").read_bytes()).hexdigest(),
        semantics_sha256=hashlib.sha256(
            (root / "talent_scout/semantics.py").read_bytes()
        ).hexdigest(),
        passages_sha256=hashlib.sha256(
            (root / "talent_scout/passages.py").read_bytes()
        ).hexdigest(),
        runs=[],
    )
    for group in data["requests"]:
        graph = create_graph(model, search_jobs, target=1)
        config = {"configurable": {"thread_id": uuid4().hex}, "recursion_limit": 45}
        request = Request.model_validate(group["request"])
        # Seed the real production graph after search: only analysis/metrics/brief run.
        graph.update_state(
            config,
            {
                "original": f"{request.role}, {request.location}",
                "request": request,
                "attempts": 3,
                "postings": [sources[c["posting_id"]] for c in group["cases"]],
            },
            as_node="search",
        )
        output = graph.invoke(None, config)
        entries = [e.model_dump() for e in output.get("extractions", [])]
        counts, rows = compare(group["cases"], entries)
        result["runs"].append(
            dict(
                id=group["id"],
                counts=counts,
                comparison=rows,
                extractions=entries,
                brief=output["brief"].model_dump(mode="json"),
            )
        )
        print(group["id"], json.dumps(counts), flush=True)
        for row in rows:
            if (
                row["actual_relevant"] != row["expected_relevant"]
                or row["unexpected_skills"]
                or row["missed_skills"]
            ):
                print("Mismatch", json.dumps(row), flush=True)
        # Save partial progress too, so a later API failure doesn't lose completed runs.
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
