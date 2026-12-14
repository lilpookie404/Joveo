# Semantic skill regression evaluation

`semantic_labels.json` contains 26 manually reviewed claims from the two captured real-data samples: 21 explicit role skills and five employer-name/product-branding false positives. Labels refer to the unchanged source evidence in `samples/`. They were written before running the verifier; the rationale records the intended distinction. They do not evaluate role relevance, omitted skills, salary accuracy, or unrelated job families.

`semantic_result.json` records one real `gpt-5.4-mini` verification run on 14 December 2026, including per-claim contexts/reasons and policy/label hashes:

| Method | Retained labelled skills | Retained labelled branding | Withheld labelled skills | Withheld labelled branding |
| --- | ---: | ---: | ---: | ---: |
| Previous exact-substring check | 21 | 5 | 0 | 0 |
| Context verifier, observed run | 21 | 0 | 0 | 5 |

The baseline accepted every labelled claim because each was a retained claim from the previous sample captures. The verifier rejected “AI” from “Legible AI” and all four corporate “Search AI Platform” claims while retaining SQL, Power BI, Python, C++/Rust/Linux, Elasticsearch/Lucene, database internals, and other labelled role skills.

This is a targeted regression set selected around known failures, **not a held-out benchmark or evidence of general accuracy**. The prompt explicitly names known failure examples. The verifier uses another call to the same model, so correlated errors remain possible. Exact-context validation detects fabricated approval quotations, but cannot mechanically establish their meaning. Future evaluation should include new employers, ambiguous requirements, geographic relevance and omitted skills. Model results can vary between runs.

To repeat (uses paid OpenAI calls, no fresh jobs API calls):

```sh
python evals/evaluate_semantics.py --live --output runs/semantic-evaluation-new.json
```

The command refuses to overwrite an existing result. It uses captured source text, holds relevance fixed and evaluates candidate skills only. Run from the project root after configuring credentials. Default offline tests never make these calls.

Original sample briefs remain historical snapshots and preserve the earlier defects. New graph runs apply the verifier before statistics, export `skill_reviews`, and use a summary generated from computed sample facts. The recorded evaluation does not regenerate or retroactively correct the historical briefs.


For the subsequent evaluation on genuinely new postings, including skill recall and relevance, see [FRESH_REVIEW.md](FRESH_REVIEW.md). The original result above remains a historical targeted regression run.


The current implementation selects code-owned passage IDs in both skill extraction and review. See [PASSAGE_REVIEW.md](PASSAGE_REVIEW.md) for the new contract, frozen comparisons and remaining errors; earlier results remain historical snapshots.
