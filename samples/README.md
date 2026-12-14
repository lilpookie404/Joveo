# Reviewed live sample runs

**Latest reviewed outputs:** [current/README.md](current/README.md). The root folders below remain historical captures for regression provenance; they predate the current relevance/skill checks.

These are captured assessment demonstrations using real Adzuna searches and `gpt-5.4-mini`, collected on 14 December 2026. They are not synthetic fixtures or exhaustive market surveys. Live reruns can return different records and model decisions.

- `clear-bangalore/`: `Data Analyst, Bangalore`; no clarification expected.
- `clarified-texas/`: `Engineer, Texas`; an actual LangGraph interrupt is answered with Software Engineer, Austin including nearby towns in the Austin metro area, any seniority/work mode, USD. The answer is a scripted demonstration choice, not a saved personal hiring preference. Execution resumes the same checkpointed thread.

Each folder contains:

- `brief.json`: validated final brief, normalized source evidence, dates, warnings and salary exclusions.
- `brief.md`: Markdown rendered from that JSON.
- `run.json`: original input, actual clarification questions/answers, target, attempts, and per-posting relevance/skill extractions retained for review.
- `tool_trace.json`: actual model-generated search arguments and tool receipts, with no credentials.

See `REVIEW.md` for outcomes, checks, and remaining quality limits. No salaries are inferred when currency or pay period is unverified. A missing salary recommendation is an intentional evidence limitation.

Vacancy and salary source: [The Adzuna API](https://www.adzuna.com/). Source records link through Adzuna. These captures demonstrate evaluation of coverage and usability; they are not an ongoing commercial analytics dataset. [Provider terms](https://developer.adzuna.com/docs/terms_of_service) were reviewed on the capture date. Listing availability, employer accuracy and original full descriptions have not been independently verified.
