# Source-passage IDs and skill recall — 14 December 2026

## Change

Both candidate extraction and independent semantic review now select IDs for code-owned source passages. Neither response schema accepts generated supporting quotations. Passages are exact slices of the captured posting title/description, up to 600 Python characters with 200-character overlap for longer fields. Stable versioned IDs encode the posting, field and offsets. Those offsets refer to Unicode code points in normalized `Posting` text, not raw HTTP bytes or JavaScript UTF-16 indexes.

For proposals, code checks that selected IDs belong to that posting and contain the literal skill name, then derives the backwards-compatible `SkillEvidence.quote` from its exact occurrence. For approvals, it resolves selected IDs and constructs `SkillReview.context` from the original spans in source order. The JSON retains `passage_ids`; a combined context may join more than one field/passage and is not itself claimed to be one contiguous sentence.

Unknown, foreign, repeated, empty or non-supporting references withhold only that candidate/claim. Missing, duplicate or unknown claim attribution still fails the affected review chunk closed after the bounded correction attempt. Skill failures do not change established relevance. Historical reviews without IDs remain readable; their legacy quote validator is preserved.

This establishes **text provenance**, not job-requirement meaning. A source passage containing a company name is still insufficient to establish a skill; the semantic reviewer must reject that claim. The model can still make the wrong judgment or fail to propose a genuine skill.

## Frozen evaluations

No gold labels or aliases were changed after seeing results. All calls used real `gpt-5.4-mini` against captured evidence; no new Adzuna searches were needed. These are known development/regression cases, not new held-out accuracy estimates.

| Check | Observed result |
| --- | --- |
| Original 26 fixed claims | 21/21 labelled role skills retained; all five branding claims rejected |
| Focused identical candidates from three current-sample postings | 11/11 labelled positives retained, versus 2/11 retained in the saved earlier reviews |
| Reviewer-only change: development pipeline | 19/19 relevance; 12 correct skill labels, zero unexpected, zero missed |
| Reviewer-only change: confirmation pipeline | 8/8 relevance; two correct skill labels, one unexpected, five missed |
| IDs in both extraction and review: development pipeline | 19/19 relevance; 11 correct skill labels, zero unexpected, one missed |
| IDs in both extraction and review: confirmation pipeline | 8/8 relevance; five correct skill labels, one unexpected, two missed |

The focused comparison holds candidate names, quotations and captured postings fixed (input snapshots are preserved in `passage_focus_sources.json`); only the gate was rerun. It recovered the Kyndryl SQL/PL-SQL/Python/SAS/PySpark/cloud-platform claims and the Jobot C++/Rust/Linux claims. Six had previously been withheld for non-verbatim reviewer contexts; three had been semantically rejected despite visible Job Details technologies. Two had already been retained. A single before/after model run does not prove every difference was caused solely by the ID contract.

The reviewer-only full confirmation run exposed evidence failures **before** the gate: four proposed skill claims were discarded by the extractor's literal-evidence check. Applying the same ID contract upstream restored Java/Python/Spring Boot/Oracle Database support in the final observed run. This is why the change covers both stages rather than only the reviewer.

The original confirmation run in the earlier fresh evaluation recovered four of seven labels with one unexpected label. The final both-stages run recovered **five of seven (71.4%)**, also with one unexpected label. This is a descriptive comparison on reused known data, not a statistically established accuracy gain. Against the last historical confirmation retest (four correct, three unexpected, three missed), the observed counts are also better; neither reference is an independent final-release benchmark.

Raw results, including the weaker reviewer-only run, are retained under `passage_results/`. The standalone reviewer regression records the evaluated passage-code hash, matched by `passage_results/evaluated_passages.py.txt`; a later helper-only check duplicates the schema's existing maximum-three selection bound, without changing any valid evaluated selection. Full-pipeline runs record graph/semantic-policy and label hashes.

## Remaining errors

- The final development run rejected **Embedded Linux** despite it being an allowed technical speciality explicitly present in the role title. No citation was fabricated; this was a wrong semantic judgment.
- The final confirmation run rejected **AI ecosystem technologies** as too broad/branding-like and did not propose **Agile**. These are still misses under the unchanged assistant-authored labels; the broad AI label also merits independent adjudication.
- **analytics solutions** remains an overly broad retained label under the declared concrete-skill policy.

The development score was perfect in the reviewer-only run but weaker after the second extraction run, illustrating model variability and initial-candidate dependence. Source IDs remove quote-writing as a failure mode; they do not guarantee complete extraction or consistent semantic decisions. Initial candidates can still be omitted, named differently, or assigned invalid references. Wider independently reviewed evidence is still needed before claiming client-ready accuracy.

The historical two-run sample folders were intentionally not overwritten; they are the fixed comparison sources. Current evidence-ID outputs are visible in the briefs saved inside the new full-pipeline evaluation results.

## Verification and repeat

Offline tests cover exact slicing and stable offsets, Unicode/punctuation, overlap, missing/foreign/duplicate/non-supporting IDs, canonical source order, forbidden generated-quote fields, candidate-local failures, bounded review correction and backwards-compatible report loading. Live results were checked by resolving every approved ID and comparing the stored context to the computed source spans; skill quotes, metric recomputation, insight references and credential privacy were checked too.

From the configured project root (paid model calls; choose new output files):

```sh
python evals/evaluate_semantics.py --live --output runs/passage-regression-new.json
python evals/evaluate_passage_focus.py --live --output runs/passage-focus-new.json
python evals/evaluate_fresh.py --live --output runs/passage-development-new.json
python evals/evaluate_fresh.py --live --dataset evals/confirmation_postings.json --output runs/passage-confirmation-new.json
```

Vacancy source: [The Adzuna API](https://www.adzuna.com/). Existing source attribution, snippet limitations and evaluation-use terms still apply.
