from decimal import Decimal

from sqlmodel import Field, SQLModel


class OrderItem(SQLModel, table=True):
    __tablename__ = "order_items"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="orders.id")
    product_name: str = Field(max_length=150)
    variant: str = Field(max_length=100)
    quantity: int = Field(gt=0)
    unit_price: Decimal