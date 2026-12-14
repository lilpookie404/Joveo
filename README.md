# Talent Market Scout Agent

This is my AI Enablement Engineer assignment: a Python/LangGraph agent that turns a hiring request into an evidence-backed talent market brief using real Adzuna job advertisements.

The local web app and CLI support clarification with a real checkpointed pause/resume, model-selected tool calls, bounded search broadening, batched analysis, and JSON/Markdown exports. It is an assessment prototype, not an exhaustive labour-market data product.

## Setup

Python 3.11+ is required; the current environment was tested with Python 3.14. Use a local environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install -e .
```

`requirements.lock` records the dependency versions tested during development, including test tools. For development without the snapshot, use `python -m pip install -e '.[dev]'`.

Copy `.env.example` to `.env` and configure `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, and `OPENAI_API_KEY`. The default model is `gpt-5.4-mini`; set `OPENAI_MODEL` to a compatible model available to your account. Real calls use your provider quota and may incur costs.

Credentials can instead remain in external secure files: set `ADZUNA_APP_ID_FILE`, `ADZUNA_APP_KEY_FILE`, and `OPENAI_API_KEY_FILE` to their file paths. The backend reads them directly. Never commit credentials. `.env`, local outputs, and private planning documents are ignored.

## Run Scout in a browser

From the project root with the virtual environment active, run:

```sh
python -m talent_scout.web
```

Open [Scout](http://127.0.0.1:8765/) on the same computer. Choose **View examples** to open saved Bengaluru and Austin, Texas reports without API calls, or enter a role and location. If Scout asks follow-up questions, answer them in the same tab. Progress streams from the graph, including each search attempt and analysis batch. Expand findings to inspect the contributing ads, then download Markdown and JSON before refreshing or starting over. The browser creates the downloads from one validated brief. Use the CLI for an additional tool trace on disk.

This server is for local, single-user use. It binds only to 127.0.0.1 and accepts research submissions from its own origin. The server keeps up to 16 paused runs in memory and resumes each pause once. Restarting clears them. Closing a tab does not guarantee cancellation of provider work already in progress. Stop the server with Ctrl+C.

## Run from the command line

```sh
talent-scout "Data Analyst, Bangalore"
talent-scout "Engineer, Texas"
```

The second request should ask which engineering discipline and geographical scope you mean. Enter one answer per displayed question. The process resumes the same thread using `Command(resume=...)`. A maximum of two clarification rounds prevents endless questioning.

Each successful run creates an independent folder under ignored `runs/`, containing `brief.json`, `brief.md`, and `tool_trace.json`. Existing run folders are never overwritten. Use `--output` to choose a parent directory or `--target 10` to adjust the relevant-posting target (default 30, maximum 300).

Keep the process open during clarification. In-memory checkpoints do not survive a restart and are not a multi-worker deployment solution.

## Graph and decisions

```mermaid
flowchart TD
    A[Interpret request] --> B{Clear?}
    B -->|No| C[Interrupt: ask user]
    C -->|Resume same thread| A
    B -->|Yes| D[Plan search]
    D --> E[Model selects search tool arguments]
    E --> F[Fetch, normalize, deduplicate]
    F --> G[Analyse new records in batches]
    G --> H{Enough relevant postings?}
    H -->|No, fewer than 3 attempts| D
    H -->|Yes or exhausted| I[Calculate metrics in Python]
    I --> J[Pydantic brief and validated evidence]
    J --> K[JSON and Markdown]
```

`graph.State` stores the original request, interpreted request, question/answer history, clarification rounds, current/search-history plans, search attempts, tool receipts, unique postings, per-posting extractions, metrics, warnings, and brief/error. Credentials are not stored in state.

Routing decisions are explicit conditional edges. At most three search attempts are allowed: one initial search plus two broadenings. A model tool call can request pages 1 and 2, with up to 50 records each. The API client retries transient failures at most three total times per request; technical retries are distinct from search broadening. Search country and location are locked to the interpreted request. Model-selected title variants and date windows can broaden without silently moving the search elsewhere.

Only India, the United States, and the United Kingdom are currently supported. Other countries require clarification rather than silent substitution.

## Evidence and statistics

- Postings retain Adzuna IDs, source URLs, provider dates, fetch times, and search provenance. Deduplication uses provider IDs; reposts under different IDs can remain.
- The model analyses up to 10 records per batch. Descriptions are capped before prompting; more than 200 records follow the same batch/merge path. Only new records are analysed on subsequent searches.
- Candidate extraction and review select code-owned source-passage IDs rather than generating quotations. The backend checks ownership, distinct/known IDs and literal name support, then derives the quote and review context from captured text. JSON `skill_reviews.passage_ids` identifies the evidence. Historical quote-based reports remain readable.
- Relevance is assessed in a separate typed model call before skill extraction. Role, location, seniority and work mode have separate criteria. Unspecified level/mode are enforced as unrestricted in code; exact role titles with only seniority/level affixes are recognized without overriding location or explicit user constraints. Skill responses cannot change those role/location verdicts, and failed skill extraction retains relevance with warnings. `analysed` counts relevance-assessed records; it does not prove complete skill extraction. This separation adds one model call per analysis batch.
- Relevant postings with empty valid candidate lists receive one focused coverage pass; recovered candidates must resolve valid source references and pass semantic review. Both stages share a concrete-skill policy excluding branding, qualifications and project settings alone.
- A separate model call judges role-specific support in groups of at most 30 claims. Valid source IDs establish provenance, not meaning: corporate branding can appear in a real passage and still be an incorrect skill claim. Unknown/foreign/duplicate/non-supporting passage choices withhold only the affected claim; malformed claim attribution or verifier failure withholds the affected chunk. Review reasons/context and warnings remain visible. This adds model usage and latency, and remains a fallible judgment.
- Python computes sample counts, employers, recency, and salary statistics. The summary is rendered from computed sample counts and pay availability, so it cannot introduce an inferred demand trend. The final model chooses insight metric keys; code replaces their numerical findings, counts, confidence, and evidence with the computed facts.
- Numerical salary statistics use the median and linearly interpolated quartiles of valid advertised-range midpoints. Predicted/unknown-disclosure, invalid, one-sided, unknown-unit, and other-currency ranges are excluded from the comparable sample. Hourly inputs with explicit units use 2,080 hours/year; monthly inputs use 12 months/year. No exchange rates are invented.
- The [documented search response](https://developer.adzuna.com/docs/search) includes salary bounds and a prediction flag, but its example has no explicit currency or pay-period fields. The current adapter conservatively leaves unspecified units unknown, so live compensation statistics may be unavailable even when salary bounds exist. Handling explicit-unit normalized inputs is tested; missing provider metadata is reported rather than guessed.
- JSON includes `metrics.salary_exclusions`, mapping one primary exclusion reason to source IDs for every relevant posting outside the comparable salary sample. Markdown shows the same counts and IDs, plus usable/total coverage. Reasons are checked in order: predicted pay, unknown disclosure, missing bounds, invalid bounds, unknown currency, other currency, unknown period. A primary reason does not mean other metadata is complete. Excluded postings still contribute to demand and skill analysis.
- Counts describe the collected sample, not all jobs in a location. Provider match counts remain in tool receipts and are not presented as deduplicated market totals.

## Captured sample runs

See [samples/current/README.md](samples/current/README.md) for the current reviewed Adzuna/OpenAI evidence reanalyses, retaining an actual clarification interrupt/resume record and provider receipts. Original historical captures remain indexed in [samples/README.md](samples/README.md). Each retains the original request, question/answer record, model/tool receipts, posting-level extractions, and matching JSON/Markdown exports. [samples/REVIEW.md](samples/REVIEW.md) records review findings and limitations. Captures are not stable expected counts for future live runs. The current sample review explicitly records missed skills and ambiguous role boundaries. See [evals/README.md](evals/README.md) for the focused 26-claim verification result.

See [the fresh-posting evaluation](evals/FRESH_REVIEW.md) for relevance and skill comparisons across new software, nursing, data and civil-engineering records. It documents development versus unseen results, remaining recall/wording errors and the limits of assistant-authored labels.

See [the passage-ID evaluation](evals/PASSAGE_REVIEW.md) for the current evidence contract, targeted recovery, all frozen reruns and remaining semantic/recall errors. Full sample folders remain fixed historical comparison captures; they were not regenerated for this change.

## Confidence and outlook

Insights with fewer than 10 supporting records are Low confidence; those with at least 10 are Medium. High is deliberately not awarded by this snippet-only prototype. Confidence is a transparent sample heuristic, not a calibrated probability or proof of representative coverage.

The required outlook is a provisional demand-only heuristic: at least 50 relevant postings across at least five observed employers yields Hard to fill; otherwise Competitive with an explicit insufficient-supply-evidence caveat. Favourable is a valid output category but is not inferred from low posting volume. Candidate supply and actual time to hire are never measured here.

## Verification

```sh
python -m pytest -q
ruff check talent_scout tests
ruff format --check talent_scout tests
```

Tests use explicitly synthetic postings and a fake model. They cover hand-calculated salary quartiles, unit conversion/exclusions, non-finite/negative pay, salary-coverage JSON/Markdown parity, skill aliases/quotes, HTTP failures, malformed results, deduplication, real LangGraph interruption/resume, vague answers, bounded broadening, and 201-posting batching. They do not establish live model accuracy or provider coverage. Live checks confirmed India/US API access, a clear request returning 50 collected/29 relevant postings, and a real ambiguous request pause/resume. Some earlier live analysis batches failed strict evidence validation; regression handling now discards individual unsupported skill claims and reports that omission. Reviewed captures are included under `samples/`; exploratory runs remain ignored under `runs/`.

## Limitations and safety

Adzuna returns shortened descriptions, which limits skills recall. Missing skills are not evidence of absence. A valid model quote does not prove the model extracted every skill. Role relevance and semantic skill verdicts still require review; a second model pass is not proof of accuracy. There is no hosted deployment, persistent database, candidate-supply dataset, or cross-provider reconciliation yet.

API errors produce safe messages without credential-bearing request URLs. Job text is treated as untrusted evidence and never used to choose arbitrary network destinations. Keys stay on the backend. Model output validation is bounded; unrecoverable failures stop instead of fabricating a report.

Source: [The Adzuna API](https://developer.adzuna.com/overview). Check its [usage and attribution terms](https://developer.adzuna.com/docs/terms_of_service) before publishing raw data or operating an ongoing commercial service. The recorded walkthrough and remaining submission materials still need final review before submission.
