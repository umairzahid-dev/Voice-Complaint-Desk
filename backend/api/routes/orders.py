from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from database.session import get_session
from models.order import Order
from models.order_item import OrderItem
from schemas.order import OrderItemLookup, OrderLookupResponse


router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.get(
    "/{order_number}/lookup",
    response_model=OrderLookupResponse,
)
def lookup_order(
    order_number: str,
    session: Session = Depends(get_session),
) -> OrderLookupResponse:
    normalized_order_number = order_number.strip().upper()

    order = session.exec(
        select(Order).where(Order.order_number == normalized_order_number)
    ).first()

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found. Please check the order ID.",
        )

    if order.id is None:
        raise HTTPException(
            status_code=500,
            detail="The order record is invalid.",
        )

    order_items = session.exec(
        select(OrderItem).where(OrderItem.order_id == order.id)
    ).all()

    return OrderLookupResponse(
        order_number=order.order_number,
        customer_name=order.customer_name,
        order_status=order.order_status,
        items=[
            OrderItemLookup(
                product_name=item.product_name,
                variant=item.variant,
                quantity=item.quantity,
                unit_price=item.unit_price,
            )
            for item in order_items
        ],
    )