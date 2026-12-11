from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ComplaintTextRequest(BaseModel):
    order_number: str = Field(min_length=4, max_length=40)
    complaint_text: str = Field(min_length=5, max_length=5000)

    @field_validator("order_number")
    @classmethod
    def normalize_order_number(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("complaint_text")
    @classmethod
    def require_nonblank_complaint(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Complaint text cannot be blank.")
        return cleaned


class ComplaintTicketResponse(BaseModel):
    ticket_number: str
    status: str
    summary: str
    category: str
    priority: str
    needs_human_review: bool
    created_at: datetime
    source: Literal["text", "voice"]
