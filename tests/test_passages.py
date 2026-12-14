"""Passage provenance checks are deterministic and spend no API credits."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from talent_scout.passages import PASSAGE_SIZE, resolve_skill_passages, source_passages
from talent_scout.schemas import PassageDecision, Posting


def posting(identifier="one", title="Software Engineer", description="This role uses Python."):
    return Posting(
        id=identifier,
        title=title,
        employer="Example",
        location="Example",
        description=description,
        url="https://example.com/job",
        created=None,
        fetched=datetime.now(UTC),
        country="in",
        salary_min=None,
        salary_max=None,
        salary_predicted=None,
        currency=None,
        period=None,
        query="Synthetic test",
    )


def test_passages_are_stable_exact_source_slices_with_unicode_and_punctuation():
    p = posting(description=("🙂 Node.js, C++, SQL and Python.\n" * 80))
    spans = source_passages(p)
    assert spans == source_passages(p)
    assert len({span.passage_id for span in spans}) == len(spans)
    for span in spans:
        assert span.text == getattr(p, span.field)[span.start : span.end]
        assert 0 < len(span.text) <= PASSAGE_SIZE
    for name in ["Node.js", "C++", "SQL", "Python"]:
        assert any(name in span.text for span in spans)


def test_overlap_preserves_evidence_crossing_window_boundary():
    quote = "Python and SQL " * 10
    p = posting(description="x" * 550 + quote + "z" * 700)
    assert any(quote in span.text for span in source_passages(p))


@pytest.mark.parametrize("selection", ["empty", "unknown", "foreign", "duplicate", "no-skill"])
def test_invalid_passage_selections_cannot_approve_a_skill(selection):
    p, other = posting(), posting(identifier="other")
    spans = source_passages(p)
    description = next(span.passage_id for span in spans if span.field == "description")
    ids = {
        "empty": [],
        "unknown": ["made-up"],
        "foreign": [source_passages(other)[-1].passage_id],
        "duplicate": [description, description],
        "no-skill": [next(span.passage_id for span in spans if span.field == "title")],
    }[selection]
    with pytest.raises(ValueError):
        resolve_skill_passages(p, "Python", ids)


def test_source_order_is_canonical_and_context_never_comes_from_model_text():
    p = posting(title="Python Software Engineer")
    spans = source_passages(p)
    selected = resolve_skill_passages(p, "Python", [span.passage_id for span in reversed(spans)])
    assert [span.field for span in selected] == ["title", "description"]
    assert "\n".join(span.text for span in selected) == p.title + "\n" + p.description
    with pytest.raises(ValidationError):
        PassageDecision(
            claim_id=0,
            supported=True,
            passage_ids=[spans[0].passage_id],
            reason="Role skill",
            context="Invented quotation",
        )


def test_empty_fields_do_not_create_passages():
    assert source_passages(posting(title="", description="")) == []


@pytest.mark.parametrize("claim_ids", [[0], [0, 0], [0, 99]])
def test_malformed_claim_attribution_fails_closed_after_bounded_correction(claim_ids):
    from types import SimpleNamespace

    from talent_scout.graph import structured
    from talent_scout.schemas import Extraction, PassageAudit, SkillEvidence
    from talent_scout.semantics import verify_skills

    p = posting(description="This role uses SQL and Python.")
    entry = Extraction(
        posting_id=p.id,
        relevant=True,
        reason="Role match",
        skills=[SkillEvidence(name=n, quote=n) for n in ["SQL", "Python"]],
    )
    calls = []

    class MalformedReviewer:
        def with_structured_output(self, schema):
            def invoke(messages):
                calls.append(1)
                return PassageAudit(
                    claims=[
                        dict(
                            claim_id=i,
                            supported=True,
                            passage_ids=[source_passages(p)[-1].passage_id],
                            reason="Synthetic",
                        )
                        for i in claim_ids
                    ]
                )

            return SimpleNamespace(invoke=invoke)

    reviews, warnings = verify_skills(MalformedReviewer(), [p], [entry], structured)
    assert len(calls) == 2
    assert entry.relevant and entry.skills == []
    assert len(reviews) == 2 and not any(r.supported for r in reviews)
    assert any("verification failed" in w for w in warnings)


def test_extractor_selects_ids_and_code_builds_exact_quotes():
    from talent_scout.schemas import SkillCandidates
    from talent_scout.semantics import extract_skill_candidates

    p = posting(description="Required expertise in Java, Python, Spring Boot and Oracle Database.")
    span_id = source_passages(p)[-1].passage_id

    def model_call(model, schema, instruction, data, validator):
        assert schema is SkillCandidates
        result = SkillCandidates(
            postings=[
                dict(
                    posting_id=p.id,
                    skills=[
                        dict(name=name, passage_ids=[span_id])
                        for name in ["Java", "python", "Spring Boot", "Oracle Database"]
                    ],
                )
            ]
        )
        validator(result)
        return result

    skills, warnings = extract_skill_candidates(None, [p], model_call)
    assert warnings == []
    assert [s.quote for s in skills[p.id]] == ["Java", "Python", "Spring Boot", "Oracle Database"]
    with pytest.raises(ValidationError):
        SkillCandidates(
            postings=[
                dict(
                    posting_id=p.id,
                    skills=[
                        dict(name="Python", passage_ids=[span_id], quote="expertise in Python")
                    ],
                )
            ]
        )


def test_foreign_extraction_reference_withholds_only_its_candidate():
    from talent_scout.schemas import SkillCandidates
    from talent_scout.semantics import extract_skill_candidates

    p, foreign = (
        posting(description="This role uses SQL and Python."),
        posting(identifier="foreign"),
    )
    own_id, other_id = source_passages(p)[-1].passage_id, source_passages(foreign)[-1].passage_id

    def model_call(model, schema, instruction, data, validator):
        result = SkillCandidates(
            postings=[
                dict(
                    posting_id=p.id,
                    skills=[
                        dict(name="SQL", passage_ids=[own_id]),
                        dict(name="Python", passage_ids=[other_id]),
                    ],
                ),
                dict(posting_id=foreign.id, skills=[]),
            ]
        )
        validator(result)
        return result

    skills, warnings = extract_skill_candidates(None, [p, foreign], model_call)
    assert [s.name for s in skills[p.id]] == ["SQL"]
    assert skills[foreign.id] == []
    assert "Discarded 1" in warnings[0]
