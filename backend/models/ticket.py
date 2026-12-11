from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class Ticket(SQLModel, table=True):
    __tablename__ = "tickets"

    id: int | None = Field(default=None, primary_key=True)
    ticket_number: str = Field(index=True, unique=True, max_length=30)
    order_id: int = Field(foreign_key="orders.id")
    assigned_to: int | None = Field(
        default=None,
        foreign_key="support_users.id",
    )

    source: str = Field(max_length=10)
    original_text: str
    english_complaint: str
    summary: str
    category: str = Field(max_length=50)
    priority: str = Field(default="normal", max_length=20)
    status: str = Field(default="new", max_length=30)

    needs_human_review: bool = Field(default=False)
    review_reason: str | None = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )