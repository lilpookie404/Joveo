"""Validated boundaries for user requests, evidence, and generated reports."""

from datetime import datetime
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

Country = Literal["in", "us", "gb"]
Confidence = Literal["High", "Medium", "Low"]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Request(Schema):
    role: str = Field(max_length=200)
    location: str = Field(max_length=200)
    country: Country | None
    seniority: str | None
    work_mode: str | None
    currency: str | None
    questions: list[str] = Field(max_length=3)
    assumptions: list[str]

    @model_validator(mode="after")
    def complete_or_ask(self):
        if not self.questions and (
            not self.role.strip() or not self.location.strip() or not self.country
        ):
            raise ValueError("Ask for missing role, location, or supported country")
        return self


class SearchPlan(Schema):
    title: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=200)
    country: Country
    max_days_old: int = Field(ge=1, le=90)
    rationale: str


class SearchArgs(Schema):
    country: Country
    keywords: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=200)
    max_days_old: int = Field(ge=1, le=90)
    page: int = Field(ge=1, le=2)


class Posting(Schema):
    id: str
    title: str
    employer: str
    location: str
    description: str
    url: str
    created: datetime | None
    fetched: datetime
    country: Country
    salary_min: float | None
    salary_max: float | None
    salary_predicted: bool | None
    currency: str | None
    period: Literal["hour", "month", "year"] | None
    query: str

    @field_validator("url")
    @classmethod
    def http_url(cls, value: str) -> str:
        # Store a validated string so LangGraph checkpoints need no custom URL serializer.
        parts = urlsplit(str(HttpUrl(value)))
        if parts.username or parts.password:
            raise ValueError("Source URL must not contain credentials")
        private = {"app_id", "app_key", "api_key", "token", "utm_source"}
        query = urlencode(
            [
                (k, v)
                for k, v in parse_qsl(parts.query, keep_blank_values=True)
                if k.casefold() not in private
            ]
        )
        return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


class SkillEvidence(Schema):
    name: str = Field(min_length=1, max_length=80)
    quote: str = Field(min_length=1, max_length=200)

    @field_validator("quote")
    @classmethod
    def remove_quote_wrapper(cls, value: str) -> str:
        value = value.strip()
        if len(value) >= 2 and (value[0], value[-1]) in {('"', '"'), ("'", "'"), ("“", "”")}:
            value = value[1:-1].strip()
        if not value:
            raise ValueError("Evidence quote cannot be empty")
        return value


class Extraction(Schema):
    posting_id: str
    relevant: bool
    reason: str
    skills: list[SkillEvidence] = Field(max_length=30)


class Relevance(Schema):
    posting_id: str
    role_match: bool
    location_match: bool
    seniority_match: bool
    work_mode_match: bool
    reason: str


class RelevanceBatch(Schema):
    postings: list[Relevance]


class Batch(Schema):
    postings: list[Extraction]


class SkillDecision(Schema):
    claim_id: int = Field(ge=0)
    supported: bool
    context: str = Field(max_length=1200)
    reason: str = Field(min_length=1, max_length=400)


class SourcePassage(Schema):
    passage_id: str
    posting_id: str
    field: Literal["title", "description"]
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str


class PassageDecision(Schema):
    claim_id: int = Field(ge=0)
    supported: bool
    passage_ids: list[str] = Field(max_length=3)
    reason: str = Field(min_length=1, max_length=400)


class PassageAudit(Schema):
    claims: list[PassageDecision]


class SkillProposal(Schema):
    name: str = Field(min_length=1, max_length=80)
    passage_ids: list[str] = Field(max_length=3)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Skill name cannot be blank")
        return value


class PostingSkillCandidates(Schema):
    posting_id: str
    skills: list[SkillProposal] = Field(max_length=30)


class SkillCandidates(Schema):
    postings: list[PostingSkillCandidates]


class SkillReview(Schema):
    posting_id: str
    name: str
    quote: str
    supported: bool
    context: str
    reason: str
    passage_ids: list[str] = Field(default_factory=list)


class SkillAudit(Schema):
    claims: list[SkillDecision]


class Metric(Schema):
    key: str
    label: str
    value: float
    unit: str
    evidence_ids: list[str]
    confidence: Confidence


class Salary(Schema):
    currency: str
    period: Literal["year"] = "year"
    median: float
    q1: float
    q3: float
    evidence_ids: list[str]


class Metrics(Schema):
    collected: int
    analysed: int
    relevant: int
    disclosed: int
    salary: Salary | None
    salary_exclusions: dict[str, list[str]] = Field(default_factory=dict)
    facts: list[Metric]
    warnings: list[str]


class Insight(Schema):
    metric_key: str
    finding: str
    confidence: Confidence
    posting_count: int = Field(ge=0)
    evidence_ids: list[str]


class Recommendations(Schema):
    title: str
    salary_band: str | None
    skills: list[str]


class Narrative(Schema):
    summary: str
    insights: list[Insight] = Field(min_length=1, max_length=8)
    recommendations: Recommendations
    outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str


class Brief(Schema):
    request: Request
    narrative: Narrative
    metrics: Metrics
    questions_and_answers: list[dict[str, str]]
    search_history: list[SearchPlan]
    sources: list[Posting]
    warnings: list[str]
    skill_reviews: list[SkillReview] = Field(default_factory=list)
    model: str
    generated_at: datetime
