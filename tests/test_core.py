"""Synthetic fixtures test failure boundaries without spending API credits."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.types import Command

from talent_scout.analysis import aggregate, validate_batch
from talent_scout.graph import ScoutError, create_graph, structured
from talent_scout.jobs import AdzunaClient, JobsError, normalize
from talent_scout.reporting import export, markdown
from talent_scout.schemas import (
    Batch,
    Extraction,
    Narrative,
    PassageAudit,
    Posting,
    Recommendations,
    RelevanceBatch,
    Request,
    SearchArgs,
    SearchPlan,
    SkillAudit,
    SkillCandidates,
    SkillEvidence,
    SkillProposal,
)


def posting(i="1", **changes):
    values = dict(
        id=f"adzuna:{i}",
        title="Data Analyst",
        employer="Example Employer",
        location="Bangalore",
        description="SQL Python PostgreSQL Postgres",
        url=f"https://example.com/jobs/{i}",
        created=datetime.now(UTC),
        fetched=datetime.now(UTC),
        country="in",
        salary_min=100,
        salary_max=200,
        salary_predicted=False,
        currency="INR",
        period="year",
        query="synthetic fixture",
    )
    values.update(changes)
    return Posting(**values)


def extraction(p, **changes):
    values = dict(
        posting_id=p.id,
        relevant=True,
        reason="Matching role and location",
        skills=[
            SkillEvidence(name="SQL", quote="SQL"),
            SkillEvidence(name="Postgres", quote="Postgres"),
            SkillEvidence(name="PostgreSQL", quote="PostgreSQL"),
        ],
    )
    values.update(changes)
    return Extraction(**values)


def proposing_skill_batch(data, names=("SQL", "Postgres", "PostgreSQL")):
    return SkillCandidates(
        postings=[
            dict(
                posting_id=p["id"],
                skills=[
                    dict(
                        name=name,
                        passage_ids=[
                            next(
                                (
                                    span["passage_id"]
                                    for span in p["passages"]
                                    if name.casefold() in span["text"].casefold()
                                ),
                                p["passages"][0]["passage_id"],
                            )
                        ],
                    )
                    for name in names
                ],
            )
            for p in data["postings"]
        ]
    )


def approving_passage_audit(data):
    sources = {p["id"]: p["passages"] for p in data["postings"]}
    return PassageAudit(
        claims=[
            dict(
                claim_id=c["claim_id"],
                supported=True,
                passage_ids=[
                    next(
                        p["passage_id"]
                        for p in sources[c["posting_id"]]
                        if c["name"].casefold() in p["text"].casefold()
                    )
                ],
                reason="Synthetic role context",
            )
            for c in data["claims"]
        ]
    )


def test_salary_quantiles_and_aliases():
    rows = [posting(str(i), salary_min=v, salary_max=v) for i, v in enumerate([100, 200, 300, 400])]
    m = aggregate(rows, [extraction(p) for p in rows], "INR")
    assert (m.salary.median, m.salary.q1, m.salary.q3) == (250, 175, 325)
    skills = {f.key: f.value for f in m.facts}
    assert skills["skill:postgresql"] == 4


def test_salary_exclusions_and_hour_conversion():
    rows = [
        posting("1", salary_predicted=True),
        posting("2", period=None),
        posting("3", salary_min=500, salary_max=100),
        posting("4", currency="USD"),
        posting("5", salary_min=10, salary_max=20, period="hour"),
    ]
    m = aggregate(rows, [extraction(p) for p in rows], "INR")
    assert m.disclosed == 4
    assert m.salary.evidence_ids == ["adzuna:5"]
    assert m.salary.median == 15 * 2080


def test_empty_evidence_is_not_a_salary_guess():
    m = aggregate([], [], "INR")
    assert m.salary is None and m.relevant == 0


def test_extraction_rejects_fabricated_quotes_and_duplicate_ids():
    p = posting()
    with pytest.raises(ValueError):
        validate_batch([p], [extraction(p, skills=[SkillEvidence(name="Rust", quote="Rust")])])
    with pytest.raises(ValueError):
        validate_batch([p], [extraction(p), extraction(p)])


def test_evidence_quote_wrappers_do_not_discard_valid_batch():
    p = posting()
    e = extraction(p, skills=[SkillEvidence(name="SQL", quote='"SQL"')])
    validate_batch([p], [e])
    assert e.skills[0].quote == "SQL"


ARGS = SearchArgs(
    country="in", keywords="data analyst", location="Bangalore", max_days_old=30, page=1
)


@pytest.mark.parametrize("status,attempts", [(401, 1), (410, 1), (429, 3), (500, 3)])
def test_api_errors_are_bounded_and_do_not_leak_secrets(status, attempts):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, json={"message": "secret-key"})

    client = AdzunaClient(
        "secret-id", "secret-key", httpx.MockTransport(handler), sleep=lambda _: None
    )
    with pytest.raises(JobsError) as exc:
        client.search(ARGS)
    assert len(calls) == attempts
    assert "secret-key" not in str(exc.value)


@pytest.mark.parametrize("payload", [{}, {"results": "bad"}, []])
def test_malformed_api_is_not_empty_success(payload):
    client = AdzunaClient(
        "x", "y", httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    )
    with pytest.raises(JobsError):
        client.search(ARGS)


def test_api_empty_success_and_malformed_record():
    client = AdzunaClient(
        "x", "y", httpx.MockTransport(lambda _: httpx.Response(200, json={"results": [{}]}))
    )
    result = client.search(ARGS)
    assert result["postings"] == [] and result["skipped"] == 1


def test_normalizer_preserves_unknown_units_and_prediction():
    row = dict(
        id="1",
        title="<b>Analyst</b>",
        redirect_url="https://example.com/1",
        salary_min=100,
        salary_max=200,
        salary_is_predicted="0",
    )
    p = normalize(row, ARGS)
    assert p.period is None and p.currency is None and p.salary_predicted is False
    assert p.title == "Analyst"


def test_source_url_strips_account_tracking_and_rejects_userinfo():
    p = posting(url="https://example.com/job/1?utm_source=private-id&app_key=private-key&v=keep")
    assert p.url == "https://example.com/job/1?v=keep"
    with pytest.raises(ValueError):
        posting(url="https://user:password@example.com/job/1")


class FakeModel:
    model_name = "synthetic-test-model"

    def __init__(self, vague=False, forever=False):
        self.vague, self.forever = vague, forever
        self.batch_sizes = []

    def with_structured_output(self, schema):
        def invoke(messages):
            data = json.loads(messages[1].content)
            if schema is Request:
                unclear = self.vague and (self.forever or not data["questions_and_answers"])
                return Request(
                    role="Engineer" if unclear else "Data Analyst",
                    location="Bangalore",
                    country="in",
                    seniority=None,
                    work_mode=None,
                    currency=None,
                    questions=["Which discipline?"] if unclear else [],
                    assumptions=[],
                )
            if schema is SearchPlan:
                return SearchPlan(
                    title="data analyst",
                    location="Bangalore",
                    country="in",
                    max_days_old=30 + 30 * len(data["previous"]),
                    rationale="Synthetic test",
                )
            if schema is RelevanceBatch:
                return RelevanceBatch(
                    postings=[
                        dict(
                            posting_id=p["id"],
                            role_match=True,
                            location_match=True,
                            seniority_match=True,
                            work_mode_match=True,
                            reason="Synthetic role/location match",
                        )
                        for p in data["postings"]
                    ]
                )
            if schema is SkillCandidates:
                self.batch_sizes.append(len(data["postings"]))
                return proposing_skill_batch(data)
            if schema is Batch:
                self.batch_sizes.append(len(data["postings"]))
                return Batch(
                    postings=[extraction(Posting.model_validate(p)) for p in data["postings"]]
                )
            if schema is PassageAudit:
                return approving_passage_audit(data)
            if schema is Narrative:
                return Narrative(
                    summary="A synthetic sample is available. It does not measure candidate supply.",
                    insights=[
                        dict(
                            metric_key="volume",
                            finding="placeholder",
                            confidence="Low",
                            posting_count=0,
                            evidence_ids=[],
                        )
                    ],
                    recommendations=Recommendations(
                        title="Data Analyst", salary_band=None, skills=["SQL"]
                    ),
                    outlook="Competitive",
                    outlook_reason="Synthetic test",
                )
            raise AssertionError(schema)

        return SimpleNamespace(invoke=invoke)

    def bind_tools(self, tools, **kwargs):
        def invoke(messages):
            plan = json.loads(messages[-1].content)
            return AIMessage(
                content="",
                tool_calls=[
                    dict(
                        name=tools[0].name,
                        id="test-call",
                        args=dict(
                            country=plan["country"],
                            keywords=plan["title"],
                            location=plan["location"],
                            max_days_old=plan["max_days_old"],
                            page=1,
                        ),
                    )
                ],
            )

        return SimpleNamespace(invoke=invoke)


def fixture_tool(rows):
    calls = []

    @tool(args_schema=SearchArgs)
    def search_jobs(
        country: str, keywords: str, location: str, max_days_old: int, page: int
    ) -> dict:
        """Return synthetic test records; not live jobs."""
        calls.append(max_days_old)
        return {
            "postings": [p.model_dump(mode="json") for p in rows],
            "skipped": 0,
            "provider_count": len(rows),
        }

    return search_jobs, calls


def test_clear_graph_exports_and_deduplicates(tmp_path):
    p = posting()
    t, calls = fixture_tool([p, p])
    graph = create_graph(FakeModel(), t, target=1)
    result = graph.invoke(
        {"original": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "clear"}}
    )
    assert result["brief"].metrics.relevant == 1 and len(calls) == 1
    export(result["brief"], tmp_path / "run")
    assert json.loads((tmp_path / "run/brief.json").read_text())["metrics"]["relevant"] == 1
    assert "Adzuna" in markdown(result["brief"])
    assert result["brief"].narrative.recommendations.title == "Data Analyst"


def test_pause_resume_does_not_fetch_before_answers():
    t, calls = fixture_tool([posting()])
    graph = create_graph(FakeModel(vague=True), t, target=1)
    config = {"configurable": {"thread_id": "ambiguous"}}
    paused = graph.invoke({"original": "Engineer"}, config)
    assert paused["__interrupt__"] and calls == []
    final = graph.invoke(Command(resume=["Data Analyst, Bangalore"]), config)
    assert final["brief"].questions_and_answers[0]["answer"] == "Data Analyst, Bangalore"
    assert len(calls) == 1


def test_still_vague_answers_stop_after_two_rounds():
    t, calls = fixture_tool([])
    graph = create_graph(FakeModel(vague=True, forever=True), t)
    config = {"configurable": {"thread_id": "vague"}}
    graph.invoke({"original": "Engineer"}, config)
    graph.invoke(Command(resume=["anything"]), config)
    result = graph.invoke(Command(resume=["anything"]), config)
    assert "still ambiguous" in result["error"] and not calls


def test_sparse_search_stops_after_initial_plus_two_broadenings():
    t, calls = fixture_tool([posting()])
    result = create_graph(FakeModel(), t, target=30).invoke(
        {"original": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "sparse"}}
    )
    assert calls == [30, 60, 90] and result["attempts"] == 3
    assert result["brief"].metrics.relevant == 1


def test_more_than_200_postings_are_batched():
    model = FakeModel()
    rows = [posting(str(i)) for i in range(201)]
    t, _ = fixture_tool(rows)
    result = create_graph(model, t, target=200).invoke(
        {"original": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "large"}}
    )
    assert max(model.batch_sizes) <= 10 and sum(model.batch_sizes) == 201
    assert result["brief"].metrics.relevant == 201


def test_model_schema_failure_is_bounded():
    calls = []

    class InvalidModel:
        def with_structured_output(self, schema):
            def invoke(messages):
                calls.append(1)
                return None

            return SimpleNamespace(invoke=invoke)

    with pytest.raises(ScoutError):
        structured(InvalidModel(), Request, "test", {})
    assert len(calls) == 2


def test_timeout_retries_then_stops():
    calls = []

    def handler(request):
        calls.append(1)
        raise httpx.ReadTimeout("request failed", request=request)

    client = AdzunaClient("x", "y", httpx.MockTransport(handler), sleep=lambda _: None)
    with pytest.raises(JobsError, match="timed out"):
        client.search(ARGS)
    assert len(calls) == 3


def test_rate_limit_recovers_and_respects_retry_after():
    waits, calls = [], []

    def handler(request):
        calls.append(1)
        return (
            httpx.Response(429, headers={"Retry-After": "2"})
            if len(calls) == 1
            else httpx.Response(200, json={"results": []})
        )

    client = AdzunaClient("x", "y", httpx.MockTransport(handler), sleep=waits.append)
    assert client.search(ARGS)["postings"] == []
    assert waits == [2] and len(calls) == 2


def test_paused_threads_are_isolated():
    t, calls = fixture_tool([posting()])
    graph = create_graph(FakeModel(vague=True), t, target=1)
    first, second = ({"configurable": {"thread_id": name}} for name in ["one", "two"])
    graph.invoke({"original": "Engineer"}, first)
    graph.invoke({"original": "Engineer"}, second)
    graph.invoke(Command(resume=["Data Analyst, Bangalore"]), first)
    assert graph.get_state(second).interrupts
    assert len(calls) == 1


def test_failed_api_does_not_fabricate_brief():
    @tool(args_schema=SearchArgs)
    def search_jobs(
        country: str, keywords: str, location: str, max_days_old: int, page: int
    ) -> dict:
        """Simulate unavailable provider."""
        raise JobsError("Jobs API unavailable")

    result = create_graph(FakeModel(), search_jobs).invoke(
        {"original": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "failed"}}
    )
    assert "All jobs API calls failed" in result["error"] and "brief" not in result


def test_unknown_metric_cannot_become_a_report():
    class BadNarrativeModel(FakeModel):
        def with_structured_output(self, schema):
            original = super().with_structured_output(schema)

            def invoke(messages):
                result = original.invoke(messages)
                if schema is Narrative:
                    result.insights[0].metric_key = "invented"
                return result

            return SimpleNamespace(invoke=invoke)

    t, _ = fixture_tool([posting()])
    with pytest.raises(ScoutError):
        create_graph(BadNarrativeModel(), t, target=1).invoke(
            {"original": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "bad-metric"}}
        )


def test_one_bad_skill_does_not_discard_other_postings():
    class BadSkillModel(FakeModel):
        def with_structured_output(self, schema):
            original = super().with_structured_output(schema)

            def invoke(messages):
                result = original.invoke(messages)
                if schema is SkillCandidates:
                    result.postings[0].skills.append(SkillProposal(name="Rust", passage_ids=[]))
                return result

            return SimpleNamespace(invoke=invoke)

    t, _ = fixture_tool([posting("1"), posting("2")])
    result = create_graph(BadSkillModel(), t, target=1).invoke(
        {"original": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "bad-skill"}}
    )
    assert result["brief"].metrics.analysed == 2
    assert not any(f.key == "skill:rust" for f in result["brief"].metrics.facts)
    assert any("Discarded 1 skill" in warning for warning in result["warnings"])


def test_salary_exclusions_partition_relevant_evidence():
    rows = [
        posting("predicted", salary_predicted=True),
        posting("undisclosed", salary_predicted=None),
        posting("one-sided", salary_max=None),
        posting("reversed", salary_min=300),
        posting("negative", salary_min=-10),
        posting("infinite", salary_max=float("inf")),
        posting("nan", salary_min=float("nan")),
        posting("currency", currency=None),
        posting("foreign", currency="USD"),
        posting("period", period=None),
        posting("usable"),
        posting("irrelevant", period=None),
    ]
    entries = [extraction(p, relevant=p.id != "adzuna:irrelevant") for p in rows]
    m = aggregate(rows, entries, "INR")
    assert m.salary.evidence_ids == ["adzuna:usable"]
    assert m.salary_exclusions == {
        "predicted": ["adzuna:predicted"],
        "unknown_disclosure": ["adzuna:undisclosed"],
        "missing_bounds": ["adzuna:one-sided"],
        "invalid_bounds": ["adzuna:reversed", "adzuna:negative", "adzuna:infinite", "adzuna:nan"],
        "unknown_currency": ["adzuna:currency"],
        "other_currency": ["adzuna:foreign"],
        "unknown_period": ["adzuna:period"],
    }
    excluded = [i for ids in m.salary_exclusions.values() for i in ids]
    assert len(excluded) == len(set(excluded)) == m.relevant - 1


def test_monthly_salary_annualization_and_unused_conversion_warning():
    p = posting(salary_min=1000, salary_max=2000, period="month")
    m = aggregate([p], [extraction(p)], "INR")
    assert m.salary.median == 18000
    assert any("annualized" in w for w in m.warnings)
    p = posting(period="hour", salary_predicted=True)
    m = aggregate([p], [extraction(p)], "INR")
    assert m.salary is None
    assert not any("annualized" in w for w in m.warnings)


def test_missing_api_units_stay_unknown_through_graph_and_exports(tmp_path):
    p = normalize(
        dict(
            id="unlabelled",
            title="Data Analyst",
            description="SQL",
            redirect_url="https://example.com/job",
            salary_min=600000,
            salary_max=900000,
            salary_is_predicted=0,
        ),
        ARGS,
    )
    t, _ = fixture_tool([p])
    result = create_graph(FakeModel(), t, target=1).invoke(
        {"original": "Data Analyst, Bangalore"},
        {"configurable": {"thread_id": "unknown-pay"}},
    )
    brief = result["brief"]
    assert brief.metrics.disclosed == 1 and brief.metrics.salary is None
    assert brief.narrative.recommendations.salary_band is None
    export(brief, tmp_path / "unknown-pay")
    payload = json.loads((tmp_path / "unknown-pay/brief.json").read_text())
    assert payload["metrics"]["salary_exclusions"] == {"unknown_currency": [p.id]}
    rendered = (tmp_path / "unknown-pay/brief.md").read_text()
    assert "Comparable pay sample: 0/1" in rendered
    assert "unknown currency: 1" in rendered
    assert "midpoint median:" not in rendered


def test_semantic_review_rejects_branding_but_keeps_role_skill_and_relevance():
    from talent_scout.semantics import verify_skills

    p = posting(description="Legible AI builds platforms. In this role, use SQL.")
    e = extraction(
        p,
        skills=[
            SkillEvidence(name="AI", quote="Legible AI"),
            SkillEvidence(name="SQL", quote="SQL"),
        ],
    )

    def reviewer(model, schema, instruction, data, validator):
        audit = approving_passage_audit(data)
        audit.claims[0].supported = False
        audit.claims[0].passage_ids = []
        audit.claims[0].reason = "Employer name only"
        validator(audit)
        return audit

    reviews, warnings = verify_skills(None, [p], [e], reviewer)
    assert e.relevant and [s.name for s in e.skills] == ["SQL"]
    assert [r.supported for r in reviews] == [False, True]
    assert "Withheld 1" in warnings[0]
    assert reviews[1].context == p.description
    assert reviews[1].passage_ids


@pytest.mark.parametrize(
    "claims",
    [
        [],
        [dict(claim_id=99, supported=False, context="", reason="Wrong ID")],
        [
            dict(
                claim_id=0,
                supported=True,
                context="SQL is required but fabricated",
                reason="Invalid",
            )
        ],
        [dict(claim_id=0, supported=True, context="", reason="Missing context")],
        [dict(claim_id=0, supported=True, context="Python", reason="Wrong skill")],
        [dict(claim_id=0, supported=False, context="", reason="Duplicate")] * 2,
    ],
)
def test_semantic_audit_requires_complete_unique_verdicts_and_source_context(claims):
    from talent_scout.analysis import validate_skill_audit

    p = posting(description="This role uses SQL. Python powers our company website.")
    with pytest.raises(ValueError):
        validate_skill_audit(
            [p],
            [dict(claim_id=0, posting_id=p.id, name="SQL", quote="SQL")],
            SkillAudit(claims=claims),
        )


def test_semantic_failure_withholds_skills_without_losing_postings():
    from talent_scout.semantics import verify_skills

    p = posting()
    e = extraction(p)

    def unavailable(*args):
        raise ScoutError("Unavailable")

    reviews, warnings = verify_skills(None, [p], [e], unavailable)
    assert e.relevant and e.skills == []
    assert len(reviews) == 3 and not any(r.supported for r in reviews)
    assert any("verification failed" in w for w in warnings)
    metrics = aggregate([p], [e], "INR")
    assert metrics.relevant == 1 and not any(f.key.startswith("skill:") for f in metrics.facts)


def test_semantic_review_is_bounded_and_retains_successful_chunks():
    from talent_scout.semantics import verify_skills

    names = [f"Technology{i}" for i in range(31)]
    p = posting(description="This role uses " + ", ".join(names))
    e = extraction(p, skills=[SkillEvidence(name=n, quote=n) for n in names[:30]])
    second = posting("second", description="This role uses Technology30")
    e2 = extraction(second, skills=[SkillEvidence(name=names[-1], quote=names[-1])])
    sizes = []

    def reviewer(model, schema, instruction, data, validator):
        sizes.append(len(data["claims"]))
        if len(sizes) == 2:
            raise ScoutError("Second chunk failed")
        audit = approving_passage_audit(data)
        validator(audit)
        return audit

    reviews, _ = verify_skills(None, [p, second], [e, e2], reviewer)
    assert e2.skills == []
    assert sizes == [30, 1] and len(e.skills) == 30 and len(reviews) == 31


def test_graph_never_publishes_model_trend_claim_and_exports_audit(tmp_path):
    class TrendModel(FakeModel):
        def with_structured_output(self, schema):
            original = super().with_structured_output(schema)

            def invoke(messages):
                output = original.invoke(messages)
                if schema is Narrative:
                    output.summary = "Demand is rising rapidly and candidates are scarce."
                return output

            return SimpleNamespace(invoke=invoke)

    t, _ = fixture_tool([posting()])
    result = create_graph(TrendModel(), t, target=1).invoke(
        {"original": "Data Analyst, Bangalore"},
        {"configurable": {"thread_id": "grounded-summary"}},
    )
    brief = result["brief"]
    assert "rising rapidly" not in brief.narrative.summary
    assert "does not establish market-wide demand or trends" in brief.narrative.summary
    assert len(brief.skill_reviews) == 3
    export(brief, tmp_path / "audit")
    saved = json.loads((tmp_path / "audit/brief.json").read_text())
    assert saved["skill_reviews"][0]["supported"] is True


def test_graph_review_outage_preserves_volume_and_discloses_missing_skills():
    class AuditOutageModel(FakeModel):
        def with_structured_output(self, schema):
            original = super().with_structured_output(schema)

            def invoke(messages):
                if schema is PassageAudit:
                    raise RuntimeError("Simulated verifier outage")
                output = original.invoke(messages)
                if schema is Narrative:
                    output.recommendations.skills = []
                return output

            return SimpleNamespace(invoke=invoke)

    t, _ = fixture_tool([posting()])
    result = create_graph(AuditOutageModel(), t, target=1).invoke(
        {"original": "Data Analyst, Bangalore"},
        {"configurable": {"thread_id": "semantic-outage"}},
    )
    brief = result["brief"]
    assert brief.metrics.relevant == 1 and brief.metrics.analysed == 1
    assert brief.narrative.recommendations.skills == []
    assert len(brief.skill_reviews) == 3
    assert "0 claims retained; 3 withheld" in markdown(brief)
    assert any("verification failed" in warning for warning in brief.warnings)


def test_labelled_regression_claims_match_captured_sources():
    from pathlib import Path

    from talent_scout.analysis import skill_supported

    root = Path(__file__).resolve().parents[1]
    labels = json.loads((root / "evals/semantic_labels.json").read_text())
    seen = set()
    for label in labels:
        key = (label["sample"], label["posting_id"], label["name"], label["quote"])
        assert key not in seen
        seen.add(key)
        brief = json.loads((root / "samples" / label["sample"] / "brief.json").read_text())
        source = next(p for p in brief["sources"] if p["id"] == label["posting_id"])
        assert skill_supported(
            Posting.model_validate(source), SkillEvidence(name=label["name"], quote=label["quote"])
        )
    assert any(label["expected_supported"] for label in labels)
    assert any(not label["expected_supported"] for label in labels)


def test_skill_coverage_review_only_revisits_relevant_empty_records():
    from talent_scout.semantics import recover_empty_skills

    empty = posting("empty", description="This role uses SQL.")
    irrelevant = posting("irrelevant")
    populated = posting("populated")
    entries = [
        extraction(empty, skills=[]),
        extraction(irrelevant, relevant=False, skills=[]),
        extraction(populated),
    ]
    seen = []

    def reviewer(model, schema, instruction, data, validator):
        seen.extend(p["id"] for p in data["postings"])
        result = proposing_skill_batch(data, ["SQL"])
        validator(result)
        return result

    assert recover_empty_skills(None, [empty, irrelevant, populated], entries, reviewer) == []
    assert seen == [empty.id]
    assert [s.name for s in entries[0].skills] == ["SQL"]
    assert not entries[1].relevant and entries[1].skills == []
    assert len(entries[2].skills) == 3


def test_skill_coverage_outage_retains_relevance_and_empty_skills():
    from talent_scout.semantics import recover_empty_skills

    p = posting()
    e = extraction(p, skills=[])

    def unavailable(*args):
        raise ScoutError("Unavailable")

    warnings = recover_empty_skills(None, [p], [e], unavailable)
    assert e.relevant and e.skills == []
    assert "coverage review failed" in warnings[0]


def test_invalid_source_proposal_triggers_coverage_before_context_verification():
    class QuoteRecoveryModel(FakeModel):
        def __init__(self):
            super().__init__()
            self.extraction_calls = 0

        def with_structured_output(self, schema):
            original = super().with_structured_output(schema)

            def invoke(messages):
                if schema is SkillCandidates:
                    self.extraction_calls += 1
                    data = json.loads(messages[1].content)
                    name = "Rust" if self.extraction_calls == 1 else "SQL"
                    return proposing_skill_batch(data, [name])
                return original.invoke(messages)

            return SimpleNamespace(invoke=invoke)

    model = QuoteRecoveryModel()
    t, _ = fixture_tool([posting()])
    result = create_graph(model, t, target=1).invoke(
        {"original": "Data Analyst, Bangalore"},
        {"configurable": {"thread_id": "quote-recovery"}},
    )
    assert model.extraction_calls == 2
    assert [s.name for s in result["extractions"][0].skills] == ["SQL"]
    assert any(f.key == "skill:sql" for f in result["brief"].metrics.facts)
    assert any("Discarded 1" in warning for warning in result["brief"].warnings)


def test_one_invalid_passage_does_not_withhold_other_valid_claims():
    from talent_scout.semantics import verify_skills

    p = posting(description="This role uses SQL and Python.")
    e = extraction(
        p,
        skills=[
            SkillEvidence(name="SQL", quote="SQL"),
            SkillEvidence(name="Python", quote="Python"),
        ],
    )

    def reviewer(model, schema, instruction, data, validator):
        audit = approving_passage_audit(data)
        audit.claims[1].passage_ids = ["fabricated-passage"]
        validator(audit)
        return audit

    reviews, _ = verify_skills(None, [p], [e], reviewer)
    assert [s.name for s in e.skills] == ["SQL"]
    assert [r.supported for r in reviews] == [True, False]
    assert "invalid source-passage" in reviews[1].reason


@pytest.mark.parametrize("extraction_outage", [False, True])
def test_skill_extraction_cannot_override_independent_relevance(extraction_outage):
    class SeparateModel(FakeModel):
        def with_structured_output(self, schema):
            original = super().with_structured_output(schema)

            def invoke(messages):
                if schema is SkillCandidates:
                    if extraction_outage:
                        raise RuntimeError("Simulated extraction outage")
                    data = json.loads(messages[1].content)
                    return Batch(
                        postings=[
                            dict(
                                posting_id=p["id"],
                                relevant=False,
                                reason="No skills in snippet",
                                skills=[],
                            )
                            for p in data["postings"]
                        ]
                    )
                output = original.invoke(messages)
                if schema is Narrative:
                    output.recommendations.skills = []
                return output

            return SimpleNamespace(invoke=invoke)

    t, _ = fixture_tool([posting(description="Company introduction only.")])
    result = create_graph(SeparateModel(), t, target=1).invoke(
        {"original": "Data Analyst, Bangalore"},
        {"configurable": {"thread_id": f"separate-{extraction_outage}"}},
    )
    assert result["brief"].metrics.relevant == 1
    assert result["brief"].metrics.analysed == 1
    assert "Synthetic role/location match" in result["extractions"][0].reason
    assert result["extractions"][0].skills == []


@pytest.mark.parametrize(
    "title,location_match,seniority,mode,expected",
    [
        ("Senior Data Analyst", True, None, None, 1),
        ("Principal Data Analyst", True, None, None, 1),
        ("Data Analyst II", True, None, None, 1),
        ("Senior Data Analyst", False, None, None, 0),
        ("Data Analyst Instructor", True, None, None, 0),
        ("Senior Data Analyst", True, "Junior", None, 0),
        ("Senior Data Analyst", True, None, "Remote", 0),
    ],
)
def test_unrestricted_levels_are_enforced_without_overriding_location_or_user_scope(
    title,
    location_match,
    seniority,
    mode,
    expected,
):
    class CriteriaModel(FakeModel):
        def with_structured_output(self, schema):
            original = super().with_structured_output(schema)

            def invoke(messages):
                if schema is RelevanceBatch:
                    data = json.loads(messages[1].content)
                    return RelevanceBatch(
                        postings=[
                            dict(
                                posting_id=p["id"],
                                role_match=False,
                                location_match=location_match,
                                seniority_match=False,
                                work_mode_match=False,
                                reason="Synthetic erroneous level mismatch",
                            )
                            for p in data["postings"]
                        ]
                    )
                output = original.invoke(messages)
                if schema is Request:
                    output.seniority, output.work_mode = seniority, mode
                if schema is Narrative:
                    output.recommendations.skills = []
                return output

            return SimpleNamespace(invoke=invoke)

    t, _ = fixture_tool([posting(title=title)])
    result = create_graph(CriteriaModel(), t, target=1).invoke(
        {"original": "Data Analyst, Bangalore"},
        {"configurable": {"thread_id": f"criteria-{title}-{expected}-{mode}-{seniority}"}},
    )
    assert result["brief"].metrics.relevant == expected
