from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class Order(SQLModel, table=True):
    __tablename__ = "orders"

    id: int | None = Field(default=None, primary_key=True)
    order_number: str = Field(index=True, unique=True, max_length=40)
    customer_name: str = Field(max_length=150)
    customer_email: str | None = Field(default=None, max_length=255)
    order_status: str = Field(default="processing", max_length=30)
    ordered_at: datetime
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )