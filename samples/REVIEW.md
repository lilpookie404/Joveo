# Live sample review — 14 December 2026

## Outcomes

| Run | Collected | Analysed | Relevant by model | Search attempts | Clarification | Comparable salaries |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Data Analyst, Bangalore | 50 | 50 | 50 | 1 | None | 0 |
| Engineer, Texas → Software Engineer, Austin metro | 50 | 50 | 50 | 1 | Actual interrupt and resume on the same thread | 0 |

Both runs used real Adzuna API responses and `gpt-5.4-mini`. `run.json` preserves actual questions and scripted demonstration answers. No final brief was manually rewritten. The requested target was 30 relevant postings; neither final run required broadening. Offline tests cover bounded broadening, and exploratory live attempts exercised it, but those exploratory attempts are not the two final captures.

Bangalore has four non-predicted salary-bound records, all without explicit currency metadata; 46 lack complete bounds. Austin has five non-predicted salary-bound records without explicit currency metadata and 45 predicted-pay records. Neither produces a salary recommendation. Currency is the first missing-unit exclusion reason; this does not imply the period is known. Some snippets visibly mention salary text, but the adapter intentionally does not parse free-text compensation yet.

## Mechanical review performed

- Loaded both briefs through the current Pydantic schema.
- Recomputed all metrics from saved postings and extractions and compared them with the captures on the capture date.
- Verified exact JSON-to-Markdown rendering, insight IDs/counts/canonical findings, and full analysis coverage.
- Checked every retained skill name and quote against its supplied posting text. This establishes textual occurrence, not semantic correctness.
- Checked original requests, actual interruption records, model-generated search arguments, provider receipts, collection times, and Adzuna source links.
- Scanned sample files against the actual saved credentials and for local home-directory paths. No matches were found.
- Reviewed the Adzuna evaluation/research and attribution terms linked in the sample README. No repository push or website publication was performed in this work.

## Manual spot review

Reviewed the same eight source positions (1, 7, 15, 29, 36, 38, 43, 50) in each final capture against the supplied title, location, description and per-posting extraction. This is a small spot review, not a hand-labelled accuracy benchmark.

Bangalore examples include explicit Power BI/SQL duties (5983734064), SQL/Python/SAS/PySpark work (6000805227), a Senior Data Analyst correctly retained with unspecified seniority (5996767200), and a company-only snippet retained as relevant with no skills (5996267978). Broad Data Analyst variants, including clinical/data-management roles, remain in scope; a narrower hiring need should specify the speciality.

Austin examples include explicit C++/Rust/Linux requirements (5994422570), Elasticsearch/Lucene team work (5993502432), Java/cloud requirements (5998545109), and a company-only snippet without extracted skills (5980531765). Bee Cave records are consistent with the explicit demo answer accepting nearby Austin metro towns; this capture does not demonstrate city-only geographical precision.

## Issues corrected during preparation

- Recommendation title is now deterministically the interpreted hiring role; generic section headings cannot become the recommended job title.
- Interpretation prompts keep canonical API place names separate from explanatory metro scope. One exploratory query embedded an entire scope sentence into the location and returned no records.
- Analysis prompts explicitly allow all seniority/work modes when unspecified and separate relevance from the presence of extractable skills. Earlier exploratory output incorrectly rejected senior roles and a matching posting with explicit skills.
- Analysis prompts distinguish role requirements from corporate marketing and distinguish city-only from metro scope. Prompt rules improve guidance but do not guarantee semantic correctness.

## Remaining quality limits

These are usable workflow/evidence demonstrations, not fully accurate market research. Exact quote checks still permit semantic mistakes: the Austin extraction for 5968756436 labels “AI” from the employer name “Legible AI” as a skill, and several Elastic postings contribute “Search AI Platform” from corporate branding. Do not treat those as verified job requirements; the resulting search-platform skill insight/recommendation needs human review. Broad method labels and overlapping skill phrases also fragment counts.

The Austin summary says “steady demand,” but a single snapshot cannot establish a trend. Read this as an unsupported generated phrase, not a validated finding. The numeric insight records are mechanically grounded; the free-text narrative is not fully fact-checked.

Two unsupported skill claims were removed from the Bangalore run and five from Austin, with warnings preserved. Missing snippets limit recall. The demand-only “Hard to fill” category is an application heuristic with a visible caveat; candidate scarcity and time to hire were not measured. Actual listing availability and employer/source accuracy were not independently checked.

The next quality improvement should evaluate role relevance and skill semantics on a labelled set and tighten semantic validation before presenting the reports as client-ready. The samples intentionally retain these shortcomings and the review, rather than silently editing model output into a better result.


## Subsequent semantic-validation change

These files intentionally remain the original live captures. The current application now independently reviews role context before aggregating skills and renders its summary from calculated facts. See [the targeted evaluation](../evals/README.md): all five known branding errors were withheld and all 21 labelled positive skills retained in one live verification run. This does not retroactively validate these historical briefs or establish general accuracy.
