from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from core.security import get_current_support_user
from database.session import get_session
from models import SupportUser
from schemas.support import (
    SupportTicketDetail,
    SupportWorkerResponse,
    TicketQueueItem,
    TicketUpdateRequest,
)
from services.support import (
    get_ticket_detail,
    list_support_workers,
    list_tickets,
    update_ticket,
)


router = APIRouter(prefix="/api/support/tickets", tags=["support-tickets"])
workers_router = APIRouter(prefix="/api/support", tags=["support"])


@router.get("", response_model=list[TicketQueueItem])
def get_ticket_queue(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    user: SupportUser = Depends(get_current_support_user),
) -> list[TicketQueueItem]:
    return list_tickets(
        session,
        current_user=user,
        status=status,
        limit=limit,
        offset=offset,
    )


@workers_router.get("/workers", response_model=list[SupportWorkerResponse])
def get_support_workers(
    session: Session = Depends(get_session),
    _user: SupportUser = Depends(get_current_support_user),
) -> list[SupportWorkerResponse]:
    return list_support_workers(session)


@router.get("/{ticket_number}", response_model=SupportTicketDetail)
def read_ticket(
    ticket_number: str,
    session: Session = Depends(get_session),
    _user: SupportUser = Depends(get_current_support_user),
) -> SupportTicketDetail:
    return get_ticket_detail(session, ticket_number, current_user=_user)


@router.patch("/{ticket_number}", response_model=SupportTicketDetail)
def change_ticket(
    ticket_number: str,
    update: TicketUpdateRequest,
    session: Session = Depends(get_session),
    user: SupportUser = Depends(get_current_support_user),
) -> SupportTicketDetail:
    return update_ticket(
        session,
        ticket_number=ticket_number,
        update=update,
        actor=user,
    )
