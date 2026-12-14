"""Render one validated report to matching JSON and Markdown."""

import html
from pathlib import Path

from .schemas import Brief


def text(value) -> str:
    value = html.escape(str(value), quote=False).replace("\n", " ")
    for character in "\\`*_[]|":
        value = value.replace(character, "\\" + character)
    return value


def markdown(brief: Brief) -> str:
    n, m = brief.narrative, brief.metrics
    lines = [
        f"# Talent market brief: {text(brief.request.role)}",
        "",
        f"**Location:** {text(brief.request.location)}",
        "",
        text(n.summary),
        "",
        "## Insights",
        "",
    ]
    for insight in n.insights:
        lines.append(
            f"- **{insight.confidence}** — {text(insight.finding)} "
            f"(supporting postings: {insight.posting_count}; "
            f"IDs: {text(', '.join(insight.evidence_ids)) or 'none'})."
        )
    lines += [
        "",
        "## Recommendations",
        "",
        f"- Title: {text(n.recommendations.title)}",
        f"- Salary band: {text(n.recommendations.salary_band or 'Unavailable: insufficient comparable evidence')}",
        f"- Skills: {text(', '.join(n.recommendations.skills)) or 'Insufficient evidence'}",
        "",
        "## Hiring outlook",
        "",
        f"**{n.outlook}** — {text(n.outlook_reason)}",
        "",
        "## Evidence and pay coverage",
        "",
        f"- Collected: {m.collected}; analysed: {m.analysed}; relevant: {m.relevant}.",
        f"- Non-predicted pay bounds: {m.disclosed}/{m.relevant} relevant postings.",
    ]
    if brief.skill_reviews:
        retained = sum(review.supported for review in brief.skill_reviews)
        withheld = len(brief.skill_reviews) - retained
        lines.append(
            f"- Semantic skill review: {retained} claims retained; {withheld} withheld. "
            "These are model judgments about source context, not guaranteed correctness; "
            "per-claim verdicts and context are in the JSON skill_reviews field."
        )
    usable = len(m.salary.evidence_ids) if m.salary else 0
    lines.append(f"- Comparable pay sample: {usable}/{m.relevant} relevant postings.")
    for reason, ids in m.salary_exclusions.items():
        lines.append(
            f"- Salary excluded — {text(reason.replace('_', ' '))}: {len(ids)} "
            f"(IDs: {text(', '.join(ids))})."
        )
    if m.salary:
        s = m.salary
        lines.append(
            f"- {s.currency}/year midpoint median: {s.median:,.2f}; middle 50%: "
            f"{s.q1:,.2f}–{s.q3:,.2f}; usable sample: {len(s.evidence_ids)}."
        )
    lines += [
        "",
        "## Run notes",
        "",
        f"- Generated: {brief.generated_at.isoformat()}",
        f"- Model: {text(brief.model)}",
    ]
    for qa in brief.questions_and_answers:
        lines.append(f"- Question: {text(qa['question'])} Answer: {text(qa['answer'])}")
    for plan in brief.search_history:
        lines.append(
            f"- Search: {text(plan.title)} | {text(plan.location)} | "
            f"{plan.country} | last {plan.max_days_old} days. {text(plan.rationale)}"
        )
    for warning in dict.fromkeys(brief.request.assumptions + brief.warnings + m.warnings):
        lines.append(f"- {text(warning)}")
    lines += ["", "## Sources", "", "Source: [The Adzuna API](https://www.adzuna.com/).", ""]
    for p in brief.sources:
        lines.append(
            f"- **Adzuna** [{text(p.id)}]({p.url}): {text(p.title)} — "
            f"{text(p.employer)}; fetched {p.fetched.isoformat()}."
        )
    return "\n".join(lines) + "\n"


def export(brief: Brief, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "brief.json").write_text(brief.model_dump_json(indent=2) + "\n")
    (directory / "brief.md").write_text(markdown(brief))
