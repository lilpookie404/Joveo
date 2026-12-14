"""Independent, bounded review of role-specific skills before aggregation."""

import re

from .analysis import validate_posting_ids, validate_skill_audit_ids
from .errors import ScoutError
from .passages import resolve_skill_passages, source_passages
from .schemas import Extraction, PassageAudit, Posting, SkillCandidates, SkillEvidence, SkillReview

AUDIT_BATCH_SIZE = 30
SKILL_SCOPE = (
    "Skills mean concrete tools, technologies, technical methods, clinical care methods, "
    "or technical specialities explicitly attached to the role. A technical speciality "
    "in a role title is allowed, but the full job title is not itself a skill. "
    "Clinical methods such as holistic care and specialities such as civil design or "
    "land development count even without a named software tool. Do not treat project "
    "sectors (municipal, transportation, residential, water/wastewater) alone as skills; "
    "require an explicit method, tool or technical speciality rather than just the type "
    "of project served. A care-home category, patient population or medical condition "
    "alone is also a setting, not evidence that this role requires that skill. "
    "Exclude qualifications/licences and generic soft skills. "
)
AUDIT_INSTRUCTION = (
    SKILL_SCOPE + "Independently verify each proposed skill against its source posting. "
    "Return exactly one verdict per claim_id. Approve only when the source "
    "ties the skill to this role's duties, requirements, team work or technologies. "
    "Reject employer names (AI in Legible AI), branding (Search AI Platform), "
    "product advertising, and corporate boilerplate unless a separate explicit "
    "role context establishes use of that skill. A word appearing is insufficient. "
    "Do not infer skill requirements from an employer's industry. For an approval "
    "select one to three supplied passage_ids from that posting which establish "
    "the skill in role context. IDs must be copied exactly; never generate quotes or "
    "new IDs. At least one selected passage must contain the exact skill name. "
    "Seeing a word is not enough: reject branding even when a passage contains it. "
    "If unclear, reject with an empty passage_ids list. Explain each verdict briefly. "
    "Do not change role relevance."
)


def extract_skill_candidates(model, postings: list[Posting], invoke):
    """Select source IDs for proposals; derive the legacy quote from captured text."""
    result = invoke(
        model,
        SkillCandidates,
        SKILL_SCOPE + "Extract every explicit role skill from these already-relevant postings. "
        "Return every supplied posting_id exactly once. Read the full title and description "
        "passages. Copy the exact skill name and select one to three supplied passage_ids "
        "from that posting. At least one must contain the name literally. Do not write quotes "
        "or invent IDs. Empty skills is allowed; never infer requirements from branding. "
        "Do not decide relevance; it is already fixed. A separate semantic review follows.",
        {
            "postings": [
                {"id": p.id, "passages": [s.model_dump() for s in source_passages(p)]}
                for p in postings
            ]
        },
        lambda r: validate_posting_ids(postings, [entry.posting_id for entry in r.postings]),
    )
    by_id = {p.id: p for p in postings}
    skills, removed = {}, 0
    for entry in result.postings:
        accepted = []
        for proposal in entry.skills:
            try:
                spans = resolve_skill_passages(
                    by_id[entry.posting_id], proposal.name, proposal.passage_ids
                )
                match = next(
                    (
                        match
                        for span in spans
                        if (match := re.search(re.escape(proposal.name), span.text, re.I))
                    ),
                    None,
                )
                if match is None:
                    raise ValueError("No literal skill occurrence")
                accepted.append(SkillEvidence(name=proposal.name, quote=match.group(0)))
            except ValueError:
                removed += 1
        skills[entry.posting_id] = accepted
    warnings = (
        [
            f"Discarded {removed} skill proposals without valid source passages; "
            "skill coverage may be incomplete."
        ]
        if removed
        else []
    )
    return skills, warnings


def recover_empty_skills(model, postings: list[Posting], entries: list[Extraction], invoke):
    """Revisit only already-relevant records whose valid candidate list is empty."""
    by_id = {p.id: p for p in postings}
    empty = [entry for entry in entries if entry.relevant and not entry.skills]
    if not empty:
        return []
    sources = [by_id[entry.posting_id] for entry in empty]
    try:
        recovered, warnings = extract_skill_candidates(model, sources, invoke)
        for entry in empty:
            entry.skills = recovered[entry.posting_id]
        return warnings
    except ScoutError:
        return [
            f"Skill coverage review failed for {len(empty)} relevant postings; "
            "their skills remain unavailable, while relevance was retained."
        ]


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
                PassageAudit,
                AUDIT_INSTRUCTION,
                {
                    "postings": [
                        {"id": p.id, "passages": [span.model_dump() for span in source_passages(p)]}
                        for p in sources
                    ],
                    "claims": chunk,
                },
                lambda audit, chunk=chunk: validate_skill_audit_ids(chunk, audit),
            )
            decisions = {decision.claim_id: decision for decision in audit.claims}
            for claim in chunk:
                decision = decisions[claim["claim_id"]]
                context, passage_ids = "", []
                if decision.supported:
                    try:
                        posting = next(p for p in sources if p.id == claim["posting_id"])
                        selected = resolve_skill_passages(
                            posting, claim["name"], decision.passage_ids
                        )
                        context = "\n".join(span.text for span in selected)
                        passage_ids = [span.passage_id for span in selected]
                    except ValueError:
                        decision = decision.model_copy(
                            update={
                                "supported": False,
                                "reason": "Approval withheld: invalid source-passage selection for this skill.",
                            }
                        )
                reviews.append(
                    SkillReview(
                        **{k: v for k, v in claim.items() if k != "claim_id"},
                        supported=decision.supported,
                        context=context,
                        reason=decision.reason,
                        passage_ids=passage_ids,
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
