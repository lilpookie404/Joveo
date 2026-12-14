# Fresh-posting accuracy evaluation — 14 December 2026

## What was evaluated

Collected **16 distinct real Adzuna postings** not present in the original Bangalore/Austin samples: software engineering around Manchester, nursing in London, data engineering in Pune, and civil engineering around Dallas. Source snippets, URLs and collection times are preserved in `fresh_postings.json` (12 sources) and `confirmation_postings.json` (four additional sources).

The assistant read the visible text and froze relevance and skill labels **before each dataset's first model evaluation**. These are assistant-authored manual labels, not independent human adjudication. First novel records were selected from ranked API results, not randomly sampled. Some unrelated-role/country negatives were deliberately paired into each request; these are easy controlled negatives, not naturally occurring API error rates.

The first set has 19 posting/request judgments over 12 unique sources, including repeated sources under a city-only scope. The separate confirmation set has eight judgments over four new sources. Do not describe these as 27 independent jobs.

The harness seeds the real production graph immediately after search and executes its analysis, context verification, aggregation and brief generation with real `gpt-5.4-mini` calls. It holds the labelled request fixed; it does not evaluate request interpretation, tool selection, pagination or clarification. No fresh jobs calls occur during scoring.

## Observed results

Skill scores use exact concept labels plus aliases frozen before evaluation. Recall means labelled skills recovered; precision means retained skill labels matching this annotation policy.

| Run | Relevance | Correct skills | Unexpected labels | Missed labels | Skill precision | Skill recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First unseen development set, before changes | 19/19 | 9 | 3 | 3 | 75% | 75% |
| Development set after shared policy | 19/19 | 10 | 0 | 2 | 100% | 83.3% |
| New confirmation set, first unseen run | 8/8 | 4 | 1 | 3 | 80% | 57.1% |
| Development set after initial coverage pass | 19/19 | 10 | 0 | 2 | 100% | 83.3% |
| Development retest after coverage ordering fix | 19/19 | 12 | 0 | 0 | 100% | 100% |
| Confirmation retest after further development | 8/8 | 4 | 3 | 3 | 57.1% | 57.1% |

Raw per-posting comparisons, generated extractions, audit reasons and briefs are in `fresh_results/`. `summary.json` contains mechanically aggregated counts. Preserve every run, including the weaker retest; model variability and selective reporting matter.

Once an error motivated a change, that dataset became **development data**. The perfect final development result is not held-out accuracy. The confirmation retest is also development evidence: its first run prompted further changes. The last robustness fix (isolating invalid approval contexts per claim) was added after these scored runs and is covered by an offline regression; the tables are the observed model runs, not a claim of final-release accuracy.

## What was learned and changed

- All recorded relevance decisions matched the frozen labels, including a nurse indexed under London whose explicit job site is near Derry, a Salford software job allowed for metro scope but rejected for Manchester city-only scope, unrelated roles, and senior roles without a seniority restriction. The small curated set does not establish broad relevance accuracy.
- The initial extraction treated municipal/transportation/water-wastewater project sectors as skills and missed holistic care, land development and civil design. Extraction and review now share one explicit skill definition: concrete tools, methods, clinical practices and technical specialities; project settings, qualifications, benefits and corporate industries alone do not count.
- Relevant postings with empty valid skill lists now receive a focused coverage pass before independent context review. This is one additional bounded call for the relevant empty records in each analysis batch. No recovery changes relevance, and failure preserves the records with a visible warning.
- Exact-quote filtering runs before deciding which postings need coverage, then runs again on recovered candidates. Previously a fabricated initial quote could leave a record empty after the recovery opportunity had already passed.
- A malformed approval context now withholds only its attributed claim. Duplicate/missing/unknown verdict IDs or a failed verifier still withhold the affected chunk because attribution is unreliable. This prevents one bad context from hiding otherwise valid claims in a review batch.
- One larger sample reanalysis failed for 25 records. Production extraction batches were reduced to 10 to bound request size and the amount of evidence lost per failure; safe error categories now appear in warnings. The exact provider failure cause was not established, and smaller batches add API-call overhead rather than guaranteeing success. This operational change followed the scored small-set runs (each already had at most four records).

A larger refreshed sample subsequently exposed three matching-title/location records rejected solely because skills were absent. The implementation now decides relevance through a dedicated `RelevanceBatch` call before skill extraction; skill responses cannot override those verdicts, and an extraction failure preserves established relevance. Offline regressions exercise both an attempted override and an extraction outage. A following Austin replay also rejected two senior/principal titles despite unrestricted seniority. Relevance now has separate role/location/level/mode criteria; code enforces unconstrained level/mode and recognizes exact role titles differing only by seniority/level affixes. This never bypasses the location criterion or explicit level/mode preferences. These changes followed the tabled runs; their scores are retained as historical observations, not a final-code accuracy claim.

## Remaining defects and scoring limits

The first unseen confirmation run missed **AI ecosystem technologies**, **Agile**, and **data pipelines**, and incorrectly counted **Dementia** from a care-home category. The later retest removed that care-home false positive but still missed the AI/Agile labels. It returned “building and maintaining data pipelines,” which is a valid phrase variant of the labelled “data pipelines” but was not a predeclared alias. Exact scoring penalizes that as both unexpected and missed; the labels/aliases were intentionally not edited after seeing output. “applications” and “analytics solutions” were additional overly broad retained labels under the declared concrete-skill policy.

Therefore the retest's three unexpected/three missed labels are **not three unambiguous hallucinations and three unrelated omissions**. The phrase-equivalence problem needs better predeclared concept/span annotation, while the broad labels and omitted explicit skills remain real quality concerns. A second reviewer using the same model is not an independent guarantee.

Only visible snippets are evaluated. Full descriptions, omitted skills outside those snippets, live vacancy availability, salary-unit accuracy, candidate supply, and actual time to hire are not established. There is no calibrated general-accuracy claim. Broader independently reviewed labels and better concept matching are required before client-facing reports can be treated as dependable research.

## Repeat

From the configured project root (paid model calls; output must be a new file):

```sh
python evals/evaluate_fresh.py --live --output runs/fresh-new-run.json
python evals/evaluate_fresh.py --live --dataset evals/confirmation_postings.json --output runs/confirmation-new-run.json
```

The sources are captured evidence, not fresh retrieval on every repeat. Result files retain label and code hashes. Labels and model observations remain unchanged after their first evaluation.

Vacancy source: [The Adzuna API](https://www.adzuna.com/), collected for this prototype's evaluation. Provider terms and attribution remain as described in the sample README.


## Final larger-sample check

After the per-criterion relevance rules and smaller batches were in place, the refreshed Bangalore/Austin evidence was reanalysed. All 50 records in each sample were assessed without a batch failure; 49 Bangalore and 50 Austin records were accepted. The previous missing-skill relevance exclusions and unrestricted seniority exclusions were removed. The [current sample review](../samples/current/README.md) records residual omissions of visibly stated skills and an adjacent-title scope dispute. These full samples were spot-reviewed, not exhaustively labelled, so their accepted counts are not accuracy scores. The small-set table above was not silently replaced with these outcomes.
