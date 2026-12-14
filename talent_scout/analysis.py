"""Evidence accounting; the model extracts text, Python calculates the numbers."""

import re
from collections import defaultdict
from datetime import UTC, datetime
from math import isfinite
from statistics import median

from .schemas import Extraction, Metric, Metrics, PassageAudit, Posting, Salary, SkillAudit

ALIASES = {
    "postgres": "postgresql",
    "postgres sql": "postgresql",
    "js": "javascript",
    "node.js": "nodejs",
    "node.js development": "nodejs",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "powerbi": "power bi",
    "python programming": "python",
}


def canonical(skill: str) -> str:
    value = " ".join(skill.casefold().split())
    return ALIASES.get(value, value)


def confidence(count: int) -> str:
    # Snippet-only evidence cannot establish high-confidence full-description coverage.
    return "Medium" if count >= 10 else "Low"


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = (len(ordered) - 1) * fraction
    lo = int(index)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (index - lo)


def salary_exclusion(posting: Posting, currency: str) -> str | None:
    """Return one primary exclusion reason, in a stable audit order."""
    if posting.salary_predicted is True:
        return "predicted"
    if posting.salary_predicted is None:
        return "unknown_disclosure"
    bounds = (posting.salary_min, posting.salary_max)
    if any(value is None for value in bounds):
        return "missing_bounds"
    if any(not isfinite(value) or value <= 0 for value in bounds):
        return "invalid_bounds"
    if posting.salary_min > posting.salary_max:
        return "invalid_bounds"
    if not posting.currency:
        return "unknown_currency"
    if posting.currency != currency:
        return "other_currency"
    if not posting.period:
        return "unknown_period"
    return None


def aggregate(postings: list[Posting], extractions: list[Extraction], currency: str) -> Metrics:
    by_id = {p.id: p for p in postings}
    analysed = {e.posting_id: e for e in extractions if e.posting_id in by_id}
    accepted = {i: by_id[i] for i, e in analysed.items() if e.relevant}
    all_ids = list(accepted)
    facts = [
        Metric(
            key="volume",
            label="Unique relevant postings collected",
            value=len(all_ids),
            unit="postings",
            evidence_ids=all_ids,
            confidence=confidence(len(all_ids)),
        )
    ]
    employers, skills = defaultdict(list), defaultdict(list)
    disclosed, usable, midpoints = [], [], []
    exclusions = defaultdict(list)
    converted_periods = set()
    recent, dated = [], []
    now = datetime.now(UTC)
    for i, p in accepted.items():
        if p.employer != "Unknown employer":
            employers[p.employer].append(i)
        seen = {canonical(s.name) for s in analysed[i].skills}
        for skill in seen:
            skills[skill].append(i)
        if p.created:
            dated.append(i)
            age = (now - p.created).total_seconds() / 86400
            if 0 <= age <= 30:
                recent.append(i)
        if p.salary_predicted is False and any(
            value is not None for value in (p.salary_min, p.salary_max)
        ):
            disclosed.append(i)
        exclusion = salary_exclusion(p, currency)
        if exclusion:
            exclusions[exclusion].append(i)
        else:
            factor = {"hour": 2080, "month": 12, "year": 1}[p.period]
            midpoints.append((p.salary_min + p.salary_max) / 2 * factor)
            usable.append(i)
            converted_periods.add(p.period)
    for prefix, groups in [("employer", employers), ("skill", skills)]:
        ranked = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))[:10]
        for name, ids in ranked:
            facts.append(
                Metric(
                    key=f"{prefix}:{name}",
                    label=f"{prefix.title()}: {name}",
                    value=len(ids),
                    unit="postings",
                    evidence_ids=ids,
                    confidence=confidence(len(ids)),
                )
            )
    facts.extend(
        [
            Metric(
                key="recent",
                label="Provider-dated within the last 30 days",
                value=len(recent),
                unit="postings",
                evidence_ids=recent,
                confidence=confidence(len(recent)),
            ),
            Metric(
                key="disclosed",
                label="Postings with non-predicted salary bounds",
                value=len(disclosed),
                unit="postings",
                evidence_ids=disclosed,
                confidence=confidence(len(disclosed)),
            ),
        ]
    )
    salary = None
    if usable:
        salary = Salary(
            currency=currency,
            median=round(median(midpoints), 2),
            q1=round(percentile(midpoints, 0.25), 2),
            q3=round(percentile(midpoints, 0.75), 2),
            evidence_ids=usable,
        )
        for key, label, value in [
            ("median", "Median advertised-range midpoint", salary.median),
            ("q1", "25th percentile midpoint", salary.q1),
            ("q3", "75th percentile midpoint", salary.q3),
        ]:
            facts.append(
                Metric(
                    key=f"salary:{key}",
                    label=label,
                    value=value,
                    unit=f"{currency}/year",
                    evidence_ids=usable,
                    confidence=confidence(len(usable)),
                )
            )
    warnings = [
        "Adzuna descriptions may be 500-character snippets: missing skills are not evidence of absence.",
        "Collected postings are a search sample, not the total market or confirmed currently open vacancies.",
        "Job advertisements measure employer demand, not candidate supply or time to hire.",
        "Pay statistics use advertised-range midpoints, not actual worker earnings; predictions are excluded.",
    ]
    if converted_periods & {"hour", "month"}:
        warnings.append("Hourly pay is annualized at 40 hours/week x 52 weeks; monthly pay x12.")
    if len(analysed) < len(by_id):
        warnings.append(
            "Some collected postings could not be analysed; relevance/skill coverage is partial."
        )
    if len(dated) < len(accepted):
        warnings.append("Some relevant postings lack a usable date.")
    if len(usable) < len(disclosed):
        warnings.append(
            "Salary bounds with unknown currency/period, invalid ranges, or other currencies were excluded."
        )
    if not usable:
        warnings.append(
            "No comparable advertised salary sample: salary statistics and recommendation are unavailable."
        )
    return Metrics(
        collected=len(by_id),
        analysed=len(analysed),
        relevant=len(accepted),
        disclosed=len(disclosed),
        salary=salary,
        salary_exclusions=dict(exclusions),
        facts=facts,
        warnings=warnings,
    )


def skill_supported(posting: Posting, skill) -> bool:
    text = (posting.title + " " + posting.description).casefold()
    return skill.quote.casefold() in text and skill.name.casefold() in skill.quote.casefold()


def validate_posting_ids(postings: list[Posting], ids: list[str]) -> None:
    if len(ids) != len(set(ids)) or set(ids) != {p.id for p in postings}:
        raise ValueError("Batch must contain exactly one analysis per supplied posting.")


def validate_batch(postings: list[Posting], entries: list[Extraction], check_quotes=True) -> None:
    by_id = {p.id: p for p in postings}
    validate_posting_ids(postings, [e.posting_id for e in entries])
    if not check_quotes:
        return
    for entry in entries:
        for skill in entry.skills:
            if not skill_supported(by_id[entry.posting_id], skill):
                raise ValueError("Skill name and supporting quote must occur in the supplied text.")


def validate_skill_audit_ids(claims: list[dict], audit: SkillAudit | PassageAudit) -> None:
    ids = [decision.claim_id for decision in audit.claims]
    if len(ids) != len(set(ids)) or set(ids) != {claim["claim_id"] for claim in claims}:
        raise ValueError("Audit must return exactly one verdict per supplied claim")


def validate_skill_audit(postings: list[Posting], claims: list[dict], audit: SkillAudit) -> None:
    """Require a complete verdict set and verbatim context for every approval."""
    validate_skill_audit_ids(claims, audit)
    expected = {claim["claim_id"]: claim for claim in claims}
    by_id = {posting.id: posting for posting in postings}
    for decision in audit.claims:
        if not decision.supported:
            continue
        claim = expected[decision.claim_id]
        posting = by_id[claim["posting_id"]]
        context = decision.context.strip().casefold()
        if (
            not context
            or claim["name"].casefold() not in context
            or not any(context in text.casefold() for text in (posting.title, posting.description))
        ):
            raise ValueError("Approved skills require verbatim source context containing the skill")


def grounded_summary(metrics: Metrics) -> str:
    """A snapshot supports sample observations, never a demand trend."""
    if not metrics.relevant:
        return (
            "No relevant postings were established in this search sample. "
            "The evidence is insufficient for market or salary conclusions."
        )
    summary = (
        f"This search sample contains {metrics.relevant} relevant postings among "
        f"{metrics.analysed} analysed records; it does not establish market-wide demand or trends. "
    )
    if metrics.salary:
        return summary + (
            f"Comparable advertised pay is available for {len(metrics.salary.evidence_ids)} "
            "postings; salary statistics use their range midpoints."
        )
    return summary + "No comparable advertised salary sample is available."


def retain_supported_quotes(postings: list[Posting], entries: list[Extraction]) -> int:
    """Discard textually unsupported candidates before deciding coverage is missing."""
    by_id = {posting.id: posting for posting in postings}
    removed = 0
    for entry in entries:
        supported = [
            skill for skill in entry.skills if skill_supported(by_id[entry.posting_id], skill)
        ]
        removed += len(entry.skills) - len(supported)
        entry.skills = supported
    return removed


def compatible_role_title(role: str, title: str) -> bool:
    """Recognize only exact role titles with optional seniority/level affixes.

    This can establish a role match, never a location match or a specific level.
    Other title variants still require model assessment.
    """
    title = " ".join(title.casefold().split())
    title = re.sub(r"^(?:(?:senior|sr\.?|principal|lead|staff|junior|jr\.?)\s+)+", "", title)
    title = re.sub(r"\s+(?:i|ii|iii|iv|[1-5])$", "", title)
    return title == " ".join(role.casefold().split())
