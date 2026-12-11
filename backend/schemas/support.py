from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SupportLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class SupportUserResponse(BaseModel):
    id: int
    display_name: str
    email: EmailStr
    role: str

    model_config = ConfigDict(from_attributes=True)


class SupportLoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: SupportUserResponse


class SupportWorkerResponse(BaseModel):
    id: int
    display_name: str
    role: Literal["agent", "supervisor"]


class TicketQueueItem(BaseModel):
    ticket_number: str
    order_number: str
    customer_name: str
    summary: str
    category: str
    priority: str
    status: str
    source: str
    needs_human_review: bool
    created_at: datetime
    assigned_to: int | None
    assigned_name: str | None


class TicketEventResponse(BaseModel):
    event_type: str
    old_value: str | None
    new_value: str | None
    actor_name: str | None
    created_at: datetime


class TicketOrderItemResponse(BaseModel):
    product_name: str
    variant: str
    quantity: int
    unit_price: str


class SupportTicketDetail(TicketQueueItem):
    original_text: str
    english_complaint: str
    review_reason: str | None
    updated_at: datetime
    items: list[TicketOrderItemResponse]
    events: list[TicketEventResponse]


class TicketUpdateRequest(BaseModel):
    status: Literal[
        "new",
        "under_review",
        "in_progress",
        "waiting_for_customer",
        "resolved",
        "closed",
    ] | None = None
    assigned_to: int | None = None
