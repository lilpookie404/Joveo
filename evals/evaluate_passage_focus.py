"""Review identical known-failure candidates using source IDs, not new extraction."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from talent_scout.config import load_model
from talent_scout.graph import structured
from talent_scout.schemas import Extraction, Posting, SkillEvidence
from talent_scout.semantics import verify_skills


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.live or args.output.exists():
        parser.error("Requires --live and a new output path")
    root = Path(__file__).resolve().parents[1]
    label_path = root / "evals/passage_focus_labels.json"
    labels = json.loads(label_path.read_text())
    sources_path = root / "evals/passage_focus_sources.json"
    sources = {p["id"]: Posting.model_validate(p) for p in json.loads(sources_path.read_text())}
    model = load_model()
    results, warnings = [], []
    for sample in sorted({label["sample"] for label in labels}):
        selected = [label for label in labels if label["sample"] == sample]
        entries = {}
        for label in selected:
            entry = entries.setdefault(
                label["posting_id"],
                Extraction(
                    posting_id=label["posting_id"],
                    relevant=True,
                    reason="Fixed candidate comparison",
                    skills=[],
                ),
            )
            entry.skills.append(SkillEvidence(name=label["name"], quote=label["quote"]))
        reviews, notes = verify_skills(
            model, [sources[key] for key in entries], list(entries.values()), structured
        )
        warnings.extend(notes)
        by_key = {(r.posting_id, r.name, r.quote): r for r in reviews}
        for label in selected:
            review = by_key[(label["posting_id"], label["name"], label["quote"])]
            results.append(
                {
                    **label,
                    "actual_supported": review.supported,
                    "passage_ids": review.passage_ids,
                    "context": review.context,
                    "reason": review.reason,
                }
            )
    payload = dict(
        evaluated_at=datetime.now(UTC).isoformat(),
        model=model.model_name,
        labels_sha256=hashlib.sha256(label_path.read_bytes()).hexdigest(),
        sources_sha256=hashlib.sha256(sources_path.read_bytes()).hexdigest(),
        claims=results,
        warnings=warnings,
        before=sum(r["previous_supported"] for r in results),
        after=sum(r["actual_supported"] for r in results),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as f:
        f.write(json.dumps(payload, indent=2) + "\n")
    print(
        "Same fixed candidates:",
        payload["before"],
        "before;",
        payload["after"],
        "after;",
        len(results),
        "labelled positives",
    )
    for r in results:
        if not r["actual_supported"]:
            print("Missed", r["name"], r["reason"])


if __name__ == "__main__":
    main()
