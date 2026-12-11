from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class TicketEvent(SQLModel, table=True):
    __tablename__ = "ticket_events"

    id: int | None = Field(default=None, primary_key=True)
    ticket_id: int = Field(foreign_key="tickets.id")
    actor_user_id: int | None = Field(
        default=None,
        foreign_key="support_users.id",
    )

    event_type: str = Field(max_length=40)
    old_value: str | None = None
    new_value: str | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    