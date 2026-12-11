from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ComplaintCategory = Literal[
    "delivery",
    "damaged_item",
    "wrong_item",
    "size_or_variant",
    "return_or_exchange",
    "payment",
    "other",
]

TicketPriority = Literal["low", "normal", "high", "urgent"]


class ClassificationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: ComplaintCategory
    issue_title: str = Field(min_length=3, max_length=120)
    confidence: float = Field(ge=0, le=1)


class DetailsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue_description: str = Field(min_length=3, max_length=1200)
    affected_item: str | None = Field(max_length=200)
    requested_resolution: str | None = Field(max_length=300)
    missing_information: list[str]


class SummaryOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    english_complaint: str = Field(min_length=3, max_length=2000)
    summary: str = Field(min_length=3, max_length=500)


class PriorityOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    priority: TicketPriority
    needs_human_review: bool
    review_reason: str | None = Field(max_length=500)
