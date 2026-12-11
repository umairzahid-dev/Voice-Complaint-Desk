from datetime import datetime, timezone
from sqlmodel import Field, SQLModel


class SupportUser(SQLModel, table=True):
    __tablename__ = "support_users"

    id: int | None = Field(default=None, primary_key=True)
    display_name: str = Field(max_length=150)
    email: str = Field(index=True, unique=True, max_length=255)
    password_hash: str = Field(max_length=255)
    role: str = Field(default="agent", max_length=20)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )