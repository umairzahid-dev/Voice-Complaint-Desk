from typing import Any, Literal, TypedDict


class ComplaintState(TypedDict, total=False):
    order_number: str
    order_context: dict[str, Any]
    source: Literal["text", "voice"]
    original_text: str

    category: str
    issue_title: str
    classification_confidence: float

    issue_description: str
    affected_item: str | None
    requested_resolution: str | None
    missing_information: list[str]

    english_complaint: str
    summary: str
    priority: str
    needs_human_review: bool
    review_reason: str | None

    supervisor_steps: int
    provider_by_agent: dict[str, str]
    model_by_agent: dict[str, str]
