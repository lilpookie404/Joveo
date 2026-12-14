# Current reviewed sample outputs

These are now **fixed pre-passage-ID comparison captures**. The current application selects source references in both extraction and review; see [the newer evaluation](../../evals/PASSAGE_REVIEW.md). These files intentionally retain their original outputs and code hashes.

These outputs use real Adzuna evidence captured during this work, then re-run the final relevance/skill/metrics/brief pipeline over those captured records. The original real tool receipts and the Texas run's actual checkpointed interrupt/resume questions and scripted demonstration answers are retained. This is **captured-evidence reanalysis**, not a claim that clarification and fresh retrieval were repeated during every replay. See `generation_mode` and analysis-policy/code hashes in each `run.json`.

| Sample | Collected | Relevance-assessed | Accepted by current rules | Comparable salaries | Retained/withheld reviewed skill claims |
| --- | ---: | ---: | ---: | ---: | ---: |
| Data Analyst, Bangalore | 50 | 50 | 49 | 0 | 59 / 26 |
| Engineer, Texas → Software Engineer, Austin metro | 50 | 50 | 50 | 0 | 53 / 60 |

- [Bangalore brief](clear-bangalore/brief.md), [JSON](clear-bangalore/brief.json), [input/extractions](clear-bangalore/run.json), [tool receipts](clear-bangalore/tool_trace.json).
- [Austin brief](clarified-texas/brief.md), [JSON](clarified-texas/brief.json), [clarification/extractions](clarified-texas/run.json), [tool receipts](clarified-texas/tool_trace.json).

All source IDs, computed metrics, canonical insight findings, JSON/Markdown parity, accepted skill quotations and approval contexts were checked. Both samples assessed all 50 captured records without an analysis-batch failure. Original requests and one actual clarification round are preserved. Credentials and local home-directory paths were checked and excluded.

## Manual review and limits

Spot-reviewed source positions 1, 7, 15, 29, 36, 38, 43 and 50 in each capture against their full supplied snippets. This is not an independently adjudicated 100-posting benchmark. The current pipeline retains the three Bangalore matching-title/location records previously rejected for lacking skill text, and includes unrestricted senior/principal Austin software roles. One adjacent title, Data Science Analyst (5970562569), was excluded from the Data Analyst scope; that role boundary is debatable and should be explicit for a real hiring brief.

The summaries now state calculated sample facts without unsupported demand trends. Counts describe these captured search samples, not the market or hiring difficulty. The outlook remains the documented provisional demand-only heuristic, not measured candidate scarcity.

**Skill recall remains weak in places.** In the spot review, the Kyndryl posting (6000805227) retains Risk Analytics but misses visible SQL/Python/SAS/PySpark requirements. The Jobot principal software role (5994422570) retains no skills despite visible C++/Rust/Linux text, and the Elasticsearch Search Infra role (5993502432) retains Lucene but misses Elasticsearch. Some candidates are withheld because the verifier's proposed context is not verbatim, so a conservative safety check can also lose genuine skills. An empty skills list is not evidence that the job needs no skills.

No compensation recommendation is fabricated: four Bangalore and five Austin accepted records have non-predicted salary bounds but lack verified comparable-unit metadata. Salary statistics are unavailable. The samples are auditable workflow demonstrations with visible quality limits, **not client-ready market research**. [The fresh evaluation](../../evals/FRESH_REVIEW.md) records development versus unseen results, remaining broad-label errors and scoring limitations.

Earlier root sample folders remain unchanged historical captures for the original regression set. Exploratory failures remain in ignored `runs/`; they are not these reviewed outputs.

Vacancy source: [The Adzuna API](https://www.adzuna.com/). Source links in each brief go through Adzuna; captured descriptions remain snippets. Listing availability, employer accuracy and full source descriptions were not independently verified.
