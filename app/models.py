"""Validated boundary models; all source text is untrusted synthetic data."""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Facility = Literal['north', 'south']


class Alert(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(pattern=r'^A-\d+$')
    facility: Facility
    patient: str = Field(pattern=r'^P-\d+$')
    label: str = Field(min_length=1, max_length=200)
    topic: Literal['respiration', 'motion']
    timestamp: datetime

    @field_validator('timestamp')
    @classmethod
    def timezone_required(cls, value):
        if value.tzinfo is None:
            raise ValueError('Timezone required')
        return value


class Claim(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    source_id: str
    quote: str


class Proposal(BaseModel):
    model_config = ConfigDict(extra='forbid')
    claims: list[Claim] = Field(max_length=100)


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    decision: Literal['acknowledged', 'needs_follow_up']


class Step(BaseModel):
    agent: str
    kind: Literal['deterministic', 'llm_optional']
    status: Literal['completed', 'failed', 'fallback']
    latency_ms: float
    detail: str


class Report(BaseModel):
    run_id: str
    alert: Alert
    mode: Literal['extractive', 'llm']
    notice: str | None
    status: str
    flags: list[str]
    evidence: list[dict]
    rejected_claims: int
    restored_sources: int
    review_required: Literal[True]
    freshness_hours: float
    summary: list[dict]
    rejected_details: list[dict]
    timeline: list[Step]
    latency_ms: float
    human_review_status: str
    verification_scope: str
