"""Independent, bounded review of role-specific skills before aggregation."""

from .analysis import validate_skill_audit
from .errors import ScoutError
from .schemas import Extraction, Posting, SkillAudit, SkillReview

AUDIT_BATCH_SIZE = 30
AUDIT_INSTRUCTION = (
    "Independently verify each proposed skill against its source posting. "
    "Return exactly one verdict per claim_id. Approve only when the source "
    "ties the skill to this role's duties, requirements, team work or technologies. "
    "Reject employer names (AI in Legible AI), branding (Search AI Platform), "
    "product advertising, and corporate boilerplate unless a separate explicit "
    "role context establishes use of that skill. A word appearing is insufficient. "
    "Do not infer skill requirements from an employer's industry. For an approval "
    "copy a verbatim sentence or contiguous role-title context containing the skill "
    "that establishes its use for this job. If unclear, reject. For rejections use "
    "empty context. Explain each verdict briefly. Do not change role relevance."
)


def verify_skills(model, postings: list[Posting], entries: list[Extraction], invoke):
    """Mutate only skills; failed review withholds claims, never relevance evidence.

    ``invoke`` supplies the graph's bounded structured-output/error policy without
    coupling this module to the graph. Verdicts remain model judgments, not proof.
    """
    candidates = [
        {
            "claim_id": index,
            "posting_id": entry.posting_id,
            "name": skill.name,
            "quote": skill.quote,
        }
        for index, (entry, skill) in enumerate(
            (entry, skill) for entry in entries if entry.relevant for skill in entry.skills
        )
    ]
    reviews, warnings = [], []
    for offset in range(0, len(candidates), AUDIT_BATCH_SIZE):
        chunk = candidates[offset : offset + AUDIT_BATCH_SIZE]
        ids = {claim["posting_id"] for claim in chunk}
        sources = [p for p in postings if p.id in ids]
        try:
            audit = invoke(
                model,
                SkillAudit,
                AUDIT_INSTRUCTION,
                {
                    "postings": [
                        {"id": p.id, "title": p.title, "description": p.description}
                        for p in sources
                    ],
                    "claims": chunk,
                },
                lambda audit, sources=sources, chunk=chunk: validate_skill_audit(
                    sources, chunk, audit
                ),
            )
            decisions = {decision.claim_id: decision for decision in audit.claims}
            for claim in chunk:
                decision = decisions[claim["claim_id"]]
                reviews.append(
                    SkillReview(
                        **{k: v for k, v in claim.items() if k != "claim_id"},
                        supported=decision.supported,
                        context=decision.context,
                        reason=decision.reason,
                    )
                )
        except ScoutError:
            reviews.extend(
                SkillReview(
                    **{k: v for k, v in claim.items() if k != "claim_id"},
                    supported=False,
                    context="",
                    reason="Semantic verification unavailable or invalid.",
                )
                for claim in chunk
            )
            warnings.append(
                f"Semantic skill verification failed for {len(chunk)} claims; these skills "
                "were withheld, while relevance results were retained."
            )
    allowed = {(r.posting_id, r.name, r.quote) for r in reviews if r.supported}
    for entry in entries:
        entry.skills = [
            skill
            for skill in entry.skills
            if (entry.posting_id, skill.name, skill.quote) in allowed
        ]
    rejected = sum(not review.supported for review in reviews)
    if rejected:
        warnings.append(
            f"Withheld {rejected} skill claims without verified role context; "
            "skill coverage may be incomplete."
        )
    return reviews, warnings
