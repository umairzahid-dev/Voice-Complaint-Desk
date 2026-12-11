from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import case
from sqlmodel import Session, select

from models import Order, OrderItem, SupportUser, Ticket, TicketEvent
from schemas.support import (
    SupportTicketDetail,
    SupportWorkerResponse,
    TicketEventResponse,
    TicketOrderItemResponse,
    TicketQueueItem,
    TicketUpdateRequest,
)


VALID_STATUSES = {"new", "under_review", "in_progress", "waiting_for_customer", "resolved", "closed"}


def list_support_workers(session: Session) -> list[SupportWorkerResponse]:
    workers = session.exec(
        select(SupportUser)
        .where(SupportUser.is_active.is_(True))
        .where(SupportUser.role.in_(["agent", "supervisor"]))
        .order_by(SupportUser.display_name)
    ).all()
    return [
        SupportWorkerResponse(id=worker.id, display_name=worker.display_name, role=worker.role)
        for worker in workers
        if worker.id is not None
    ]


def list_tickets(
    session: Session,
    *,
    current_user: SupportUser,
    status: str | None,
    limit: int,
    offset: int,
) -> list[TicketQueueItem]:
    statement = (
        select(Ticket, Order, SupportUser)
        .join(Order, Ticket.order_id == Order.id)
        .outerjoin(SupportUser, Ticket.assigned_to == SupportUser.id)
    )
    if status:
        if status not in VALID_STATUSES:
            raise HTTPException(status_code=422, detail="Unsupported ticket status.")
        statement = statement.where(Ticket.status == status)
    if current_user.role == "agent":
        statement = statement.where(
            (Ticket.assigned_to == current_user.id) | (Ticket.assigned_to.is_(None))
        )
    priority_rank = case((Ticket.priority == "urgent", 0), (Ticket.priority == "high", 1), (Ticket.priority == "normal", 2), else_=3)
    statement = statement.order_by(
        priority_rank, Ticket.created_at.desc()
    ).offset(offset).limit(limit)
    rows = session.exec(statement).all()
    return [
        TicketQueueItem(
            ticket_number=ticket.ticket_number,
            order_number=order.order_number,
            customer_name=order.customer_name,
            summary=ticket.summary,
            category=ticket.category,
            priority=ticket.priority,
            status=ticket.status,
            source=ticket.source,
            needs_human_review=ticket.needs_human_review,
            created_at=ticket.created_at,
            assigned_to=assignee.id if assignee else None,
            assigned_name=assignee.display_name if assignee else None,
        )
        for ticket, order, assignee in rows
    ]


def get_ticket_detail(
    session: Session,
    ticket_number: str,
    current_user: SupportUser | None = None,
) -> SupportTicketDetail:
    row = session.exec(
        select(Ticket, Order, SupportUser)
        .join(Order, Ticket.order_id == Order.id)
        .outerjoin(SupportUser, Ticket.assigned_to == SupportUser.id)
        .where(Ticket.ticket_number == ticket_number)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    ticket, order, assignee = row
    if (
        current_user
        and current_user.role == "agent"
        and ticket.assigned_to not in {None, current_user.id}
    ):
        raise HTTPException(status_code=404, detail="Ticket not found.")

    items = session.exec(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    events = session.exec(
        select(TicketEvent, SupportUser)
        .outerjoin(SupportUser, TicketEvent.actor_user_id == SupportUser.id)
        .where(TicketEvent.ticket_id == ticket.id)
        .order_by(TicketEvent.created_at.asc())
    ).all()
    return SupportTicketDetail(
        ticket_number=ticket.ticket_number,
        order_number=order.order_number,
        customer_name=order.customer_name,
        summary=ticket.summary,
        category=ticket.category,
        priority=ticket.priority,
        status=ticket.status,
        source=ticket.source,
        needs_human_review=ticket.needs_human_review,
        created_at=ticket.created_at,
        assigned_to=assignee.id if assignee else None,
        assigned_name=assignee.display_name if assignee else None,
        original_text=ticket.original_text,
        english_complaint=ticket.english_complaint,
        review_reason=ticket.review_reason,
        updated_at=ticket.updated_at,
        items=[
            TicketOrderItemResponse(
                product_name=item.product_name,
                variant=item.variant,
                quantity=item.quantity,
                unit_price=str(item.unit_price),
            )
            for item in items
        ],
        events=[
            TicketEventResponse(
                event_type=event.event_type,
                old_value=event.old_value,
                new_value=event.new_value,
                actor_name=actor.display_name if actor else None,
                created_at=event.created_at,
            )
            for event, actor in events
        ],
    )


def update_ticket(
    session: Session,
    *,
    ticket_number: str,
    update: TicketUpdateRequest,
    actor: SupportUser,
) -> SupportTicketDetail:
    ticket = session.exec(
        select(Ticket).where(Ticket.ticket_number == ticket_number).with_for_update()
    ).first()
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    if actor.role == "agent" and ticket.assigned_to not in {None, actor.id}:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    if update.status is not None and update.status != ticket.status:
        previous = ticket.status
        ticket.status = update.status
        session.add(
            TicketEvent(
                ticket_id=ticket.id,
                actor_user_id=actor.id,
                event_type="status_changed",
                old_value=previous,
                new_value=update.status,
            )
        )

    if "assigned_to" in update.model_fields_set and update.assigned_to != ticket.assigned_to:
        if actor.role == "agent" and update.assigned_to not in {None, actor.id}:
            raise HTTPException(status_code=403, detail="Agents may only assign tickets to themselves.")
        assignee = None
        if update.assigned_to is not None:
            assignee = session.get(SupportUser, update.assigned_to)
            if assignee is None or not assignee.is_active or assignee.role not in {"agent", "supervisor"}:
                raise HTTPException(status_code=422, detail="Selected assignee is unavailable.")
        previous = str(ticket.assigned_to) if ticket.assigned_to is not None else None
        ticket.assigned_to = update.assigned_to
        session.add(
            TicketEvent(
                ticket_id=ticket.id,
                actor_user_id=actor.id,
                event_type="assignment_changed",
                old_value=previous,
                new_value=str(update.assigned_to) if update.assigned_to is not None else None,
            )
        )

    ticket.updated_at = datetime.now(timezone.utc)
    session.add(ticket)
    session.commit()
    return get_ticket_detail(session, ticket_number, current_user=actor)
