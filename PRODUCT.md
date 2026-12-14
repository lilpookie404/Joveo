# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The assignment author and assignment reviewers are the primary users, confirmed during setup. They need to demonstrate and evaluate the agent's behavior, evidence, limitations, and outputs. This is a prototype demonstration, not a production hiring service.

## Product Purpose

Talent Market Scout Agent turns a role/location request into an evidence-backed hiring-market brief. A successful demonstration accepts a request, asks targeted clarification when necessary, retrieves real postings, analyses the collected sample, and produces matching readable and structured reports.

## Positioning

The prototype makes the research process inspectable: checkpointed clarification, bounded searches, source-linked statistics, and code-owned evidence passages. Models select source references instead of inventing supporting quotations. Source provenance does not guarantee semantic accuracy or complete skill extraction.

## Operating Context

The current implementation runs locally through a Python command-line interface. The planned web interface should expose the same backend workflow: request, clarification, progress, report, evidence inspection, and downloads. Reviewers should be able to understand the actual behavior and distinguish observed sample evidence from broader market claims.

## Capabilities and Constraints

- Existing backend: Python, LangGraph, LangChain, Pydantic, Adzuna job search, and an OpenAI model.
- Supported job markets: India, the United States, and the United Kingdom.
- Role and location are required; seniority and work mode are optional. Missing material details trigger clarification rather than silent substitution.
- Clarification pauses and resumes the same thread. Current in-memory checkpoints do not survive a process restart.
- Searches are bounded to one initial attempt and at most two broadenings. Postings are deduplicated by provider ID.
- Python calculates statistics; report insights use validated evidence references. JSON and Markdown exports derive from the same brief.
- Skill proposals and reviews select posting-owned passage IDs. Code derives quotations and context from captured source text; uncertain or invalid claims are withheld with warnings.
- Adzuna descriptions may be snippets. Missing skills are not proof of absence, and remaining extraction/classification errors require review.
- Salary statistics require comparable, non-predicted pay evidence with verified units. Missing salary evidence must remain visibly unavailable rather than being guessed.
- Hiring outlook is a provisional demand-only heuristic. Candidate supply and time to hire are not measured.
- API credentials remain on the backend and outside version control. Confidential assessment material and private planning files must not enter public artifacts.
- No web UI has been implemented or deployed. Frontend framework, hosting, and final visual direction remain open decisions.
- The user requested image previews and explicit selection before UI implementation. No concept has been approved, and setup does not authorize UI coding.

## Brand Commitments

The existing working product name is Talent Market Scout Agent. The user requested cute, creative, innovative visual concepts. Three unapproved previews exist in the setup conversation; none establishes a chosen identity or design system.

## Evidence on Hand

- README.md documents setup, execution, contracts, and limitations.
- talent_scout/ contains the working backend and CLI.
- tests/ contains offline checks; these do not establish general model accuracy.
- samples/ and samples/current/ retain historical real-data demonstrations and their review notes. They must not be represented as newly generated current-code outputs.
- evals/FRESH_REVIEW.md and evals/PASSAGE_REVIEW.md document measured experiments, known errors, and their limits. Frozen development results are not independent accuracy guarantees.
- There are no validated testimonials, production adoption figures, demonstrated time savings, or deployed-UI claims to publish.

## Product Principles

1. Demonstrate real behavior and preserve evidence that a reviewer can inspect.
2. Keep arithmetic, scope constraints, and source binding under code control.
3. Show missing evidence, withheld claims, and failures honestly.
4. Describe collected postings as a sample rather than the whole market.
5. Preserve the user's visual-approval gate before implementing the interface.
