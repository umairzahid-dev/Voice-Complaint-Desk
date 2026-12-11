from decimal import Decimal

from pydantic import BaseModel


class OrderItemLookup(BaseModel):
    product_name: str
    variant: str
    quantity: int
    unit_price: Decimal


class OrderLookupResponse(BaseModel):
    order_number: str
    customer_name: str
    order_status: str
    items: list[OrderItemLookup]