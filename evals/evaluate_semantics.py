"""Opt-in paid model evaluation over manually labelled captured evidence."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from talent_scout.config import load_model
from talent_scout.graph import structured
from talent_scout.schemas import Brief, Extraction, SkillEvidence
from talent_scout.semantics import AUDIT_INSTRUCTION, verify_skills


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Allow paid OpenAI verification calls")
    parser.add_argument(
        "--output", required=True, type=Path, help="New result file under ignored runs/"
    )
    args = parser.parse_args()
    if not args.live:
        parser.error("Pass --live to authorize real model calls; normal tests make none.")
    if args.output.exists():
        parser.error("Output already exists; choose a new path.")
    root = Path(__file__).resolve().parents[1]
    labels = json.loads((root / "evals/semantic_labels.json").read_text())
    model = load_model()
    results, warnings = [], []
    for sample in sorted({label["sample"] for label in labels}):
        brief = Brief.model_validate_json((root / "samples" / sample / "brief.json").read_text())
        selected = [label for label in labels if label["sample"] == sample]
        entries = {}
        for label in selected:
            entry = entries.setdefault(
                label["posting_id"],
                Extraction(
                    posting_id=label["posting_id"],
                    relevant=True,
                    reason="Relevance held fixed; evaluation measures skill claims only.",
                    skills=[],
                ),
            )
            entry.skills.append(SkillEvidence(name=label["name"], quote=label["quote"]))
        reviews, notes = verify_skills(model, brief.sources, list(entries.values()), structured)
        warnings.extend(notes)
        by_key = {(r.posting_id, r.name, r.quote): r for r in reviews}
        for label in selected:
            review = by_key[(label["posting_id"], label["name"], label["quote"])]
            results.append(
                {
                    **label,
                    "actual_supported": review.supported,
                    "context": review.context,
                    "passage_ids": review.passage_ids,
                    "reason": review.reason,
                }
            )
    tp = sum(r["expected_supported"] and r["actual_supported"] for r in results)
    fp = sum(not r["expected_supported"] and r["actual_supported"] for r in results)
    fn = sum(r["expected_supported"] and not r["actual_supported"] for r in results)
    tn = sum(not r["expected_supported"] and not r["actual_supported"] for r in results)
    counts = dict(true_positive=tp, false_positive=fp, false_negative=fn, true_negative=tn)
    payload = {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "policy_sha256": hashlib.sha256(AUDIT_INSTRUCTION.encode()).hexdigest(),
        "labels_sha256": hashlib.sha256(
            (root / "evals/semantic_labels.json").read_bytes()
        ).hexdigest(),
        "passages_sha256": hashlib.sha256(
            (root / "talent_scout/passages.py").read_bytes()
        ).hexdigest(),
        "model": model.model_name,
        "counts": counts,
        "warnings": warnings,
        "claims": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as output:
        output.write(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(counts), flush=True)
    for r in results:
        if r["expected_supported"] != r["actual_supported"]:
            print("Mismatch:", r["posting_id"], r["name"], r["reason"], flush=True)


if __name__ == "__main__":
    main()
