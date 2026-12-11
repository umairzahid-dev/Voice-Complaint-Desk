from __future__ import annotations

import secrets
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Literal

from sqlmodel import Session, select

from agents.graph import analyze_complaint
from models import Order, OrderItem, Ticket, TicketEvent
from schemas.complaint import ComplaintTicketResponse


class OrderNotFoundError(LookupError):
    pass


def find_order_snapshot(session: Session, order_number: str) -> dict[str, Any]:
    order = session.exec(
        select(Order).where(Order.order_number == order_number.strip().upper())
    ).first()
    if order is None:
        raise OrderNotFoundError("Order not found. Please check the order ID.")
    if order.id is None:
        raise RuntimeError("The order record has no database ID.")

    items = session.exec(
        select(OrderItem).where(OrderItem.order_id == order.id)
    ).all()
    snapshot = {
        "order_id": order.id,
        "order_number": order.order_number,
        "customer_name": order.customer_name,
        "order_status": order.order_status,
        "items": [
            {
                "product_name": item.product_name,
                "variant": item.variant,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
            }
            for item in items
        ],
    }
    # Release the read transaction before waiting for transcription or LLM calls.
    session.commit()
    return snapshot


async def process_complaint_to_ticket(
    session: Session,
    *,
    order_snapshot: dict[str, Any],
    source: Literal["text", "voice"],
    original_text: str,
    transcription_languages: list[str] | None = None,
    on_stage: Callable[[str], None] | None = None,
) -> ComplaintTicketResponse:
    complaint_text = original_text.strip()
    if not complaint_text:
        raise ValueError("Complaint text is empty.")

    graph_state = await analyze_complaint(
        {
            "order_number": order_snapshot["order_number"],
            "order_context": {
                "order_status": order_snapshot["order_status"],
                "items": order_snapshot["items"],
            },
            "source": source,
            "original_text": complaint_text,
        },
        on_stage=on_stage,
    )

    analysis = {
        "category": graph_state.get("category", "other"),
        "summary": graph_state.get("summary", complaint_text[:500]),
        "english_complaint": graph_state.get("english_complaint", complaint_text),
        "issue_description": graph_state.get("issue_description", complaint_text),
        "priority": graph_state.get("priority", "normal"),
        "needs_human_review": graph_state.get("needs_human_review", True),
        "review_reason": graph_state.get("review_reason"),
    }

    if on_stage:
        on_stage("creating_ticket")

    ticket_number = _new_ticket_number(session)
    ticket = Ticket(
        ticket_number=ticket_number,
        order_id=order_snapshot["order_id"],
        source=source,
        original_text=complaint_text,
        english_complaint=analysis["english_complaint"],
        summary=analysis["summary"],
        category=analysis["category"],
        priority=analysis["priority"],
        status="new",
        needs_human_review=analysis["needs_human_review"],
        review_reason=analysis["review_reason"],
    )
    session.add(ticket)
    session.flush()
    if ticket.id is None:
        session.rollback()
        raise RuntimeError("The ticket ID was not generated.")

    session.add(
        TicketEvent(
            ticket_id=ticket.id,
            actor_user_id=None,
            event_type="created",
            old_value=None,
            new_value="new",
        )
    )
    session.commit()
    session.refresh(ticket)

    return ComplaintTicketResponse(
        ticket_number=ticket.ticket_number,
        status=ticket.status,
        summary=ticket.summary,
        category=ticket.category,
        priority=ticket.priority,
        needs_human_review=ticket.needs_human_review,
        created_at=ticket.created_at,
        source=source,
    )


def _new_ticket_number(session: Session) -> str:
    year = datetime.now(timezone.utc).year
    for _ in range(5):
        candidate = f"VCD-{year}-{secrets.token_hex(3).upper()}"
        existing = session.exec(
            select(Ticket.id).where(Ticket.ticket_number == candidate)
        ).first()
        if existing is None:
            return candidate
    raise RuntimeError("Could not allocate a unique ticket number.")
