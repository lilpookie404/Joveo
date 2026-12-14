# Talent Market Scout: architecture and tradeoffs

## Architecture

The application is an explicit LangGraph StateGraph with typed state. Interpretation routes either to clarification or to planning. The model calls a LangChain search tool against Adzuna; backend validation limits countries, pages, geography, date windows, and attempts. The analysis node processes only unseen records in batches of 10, deciding relevance in a separate typed call before extracting skills only from accepted records. Separate role/location/level/mode criteria are combined in code, which enforces unrestricted preferences and compatible exact titles without bypassing geography. Skill responses cannot override that verdict, and extraction failure preserves role counts with a warning. It then routes back to planning if evidence is thin. There are at most two broadenings after the first search.

Pydantic defines the request, search plan, job evidence, extracted skills, metrics, and brief. Python computes counts and salary statistics rather than asking the model to perform arithmetic. The final structured model result selects useful insights; code publishes their canonical metrics, evidence IDs, and supporting counts. Markdown is rendered from the same brief as JSON.

## Human input

Interpretation saves questions in state. A separate node calls `interrupt()` without performing API work before the pause. The CLI displays questions and invokes `Command(resume=answers)` using the same thread ID and in-memory checkpointer. Answers are validated and appended to the clarification history before reinterpretation. Still-vague input stops after two rounds. Restart persistence is intentionally outside this first local version.

## Evidence and failure modes

Adzuna was selected because the assessment recommends it and live India/US search checks succeeded. Its 500-character descriptions limit skills recall. Extraction requires exact quotes containing each skill. Quote wrappers are normalized and unsupported skill claims are individually removed with a warning; A separate bounded model pass checks whether each retained claim describes the role rather than company branding; approval contexts and complete verdict sets are validated, then Python merges aliases and counts once per posting. Audit failure withholds skills without dropping relevance, and decisions are exported. Provider-ID deduplication cannot resolve every repost.

Salary predictions are excluded from advertised-pay statistics. Unknown periods/currencies remain unknown rather than becoming guessed annual salaries. The analysis handles explicit hourly/monthly/yearly inputs and calculates midpoint quartiles, but the live adapter may return no usable compensation sample because source metadata is incomplete. The brief exposes usable/total pay coverage and a source-ID audit of mutually exclusive primary exclusion reasons. Negative/non-finite bounds are excluded, and conversion assumptions appear only when converted pay contributes to the sample.

Insight confidence is Low below ten supporting records and Medium otherwise; High is withheld for snippet-only evidence. The required hiring outlook is explicitly provisional: postings measure observed demand, not candidate supply. The simple demand heuristic is explained in the README and is not a prediction of time to hire.

Transient jobs failures use bounded retries, malformed outputs get a bounded correction attempt, and failed batches lower analysis coverage. Completely failed API access stops without a fabricated brief. Summaries now use computed sample facts rather than model-authored trend claims. Semantic verdicts and role relevance remain fallible, so client-facing output needs review. The original 26-claim regression rejected five known branding errors and retained 21 labelled skills. A later 16-source evaluation exposed omitted explicit skills and broad-label errors despite matching all 27 curated relevance judgments. Development fixes and weaker confirmation retests are both preserved in evals/FRESH_REVIEW.md; no general-accuracy claim is made.

## Next work

Verify salary-period conventions with the provider or choose a source that supplies explicit units; improve semantic deduplication; evaluate extraction on a hand-labelled dataset; add a minimal pause-aware UI and persistent checkpoints if deployment warrants them. Complete and review both real sample runs and the recorded walkthrough before submission.
