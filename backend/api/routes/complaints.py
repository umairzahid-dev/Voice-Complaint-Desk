import asyncio
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from database.session import get_session
from models import Order, Ticket, TicketEvent
from schemas.complaint import ComplaintTextRequest, ComplaintTicketResponse
from services.complaints import (
    OrderNotFoundError,
    find_order_snapshot,
    process_complaint_to_ticket,
)
from services.gladia import GladiaError, transcribe_urdu_english
from services.llm import LLMProviderError


router = APIRouter(prefix="/api/complaints", tags=["complaints"])
# Keep audio below Vercel Hobby's default function request-body limit (4.5 MB),
# allowing room for multipart/form-data framing.
MAX_AUDIO_BYTES = 4 * 1024 * 1024
# Vercel Hobby functions have a 300-second maximum; keep processing under that cap.
MAX_PROCESSING_SECONDS = 270
ALLOWED_AUDIO_TYPES = {
    "audio/webm",
    "audio/ogg",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp4",
    "audio/x-m4a",
    "video/mp4",
}


def _raise_processing_error(exc: Exception) -> None:
    if isinstance(exc, OrderNotFoundError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, (LLMProviderError, GladiaError)):
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if isinstance(exc, TimeoutError):
        raise HTTPException(
            status_code=503,
            detail="Complaint processing exceeded the deployment time limit. Please try again.",
        ) from exc
    raise exc


@router.post("/text", response_model=ComplaintTicketResponse)
async def submit_text_complaint(
    request: ComplaintTextRequest,
    session: Session = Depends(get_session),
) -> ComplaintTicketResponse:
    try:
        async with asyncio.timeout(MAX_PROCESSING_SECONDS):
            order_snapshot = find_order_snapshot(session, request.order_number)
            return await process_complaint_to_ticket(
                session,
                order_snapshot=order_snapshot,
                source="text",
                original_text=request.complaint_text,
            )
    except (OrderNotFoundError, LLMProviderError, TimeoutError) as exc:
        _raise_processing_error(exc)


@router.post("/voice", response_model=ComplaintTicketResponse)
async def submit_voice_complaint(
    order_number: str = Form(min_length=4, max_length=40),
    audio: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> ComplaintTicketResponse:
    try:
        async with asyncio.timeout(MAX_PROCESSING_SECONDS):
            # Check the order before spending transcription credits.
            order_snapshot = find_order_snapshot(session, order_number)

            media_type = (audio.content_type or "").split(";", maxsplit=1)[0].lower()
            if media_type not in ALLOWED_AUDIO_TYPES:
                raise HTTPException(
                    status_code=415,
                    detail="Unsupported audio format. Upload WAV, MP3, M4A, OGG, or WebM audio.",
                )

            audio_bytes = await audio.read(MAX_AUDIO_BYTES + 1)
            if not audio_bytes:
                raise HTTPException(status_code=400, detail="The audio file is empty.")
            if len(audio_bytes) > MAX_AUDIO_BYTES:
                raise HTTPException(status_code=413, detail="Audio files must be 4 MB or smaller.")

            transcript, languages = await transcribe_urdu_english(
                filename=audio.filename or "complaint-audio",
                content_type=media_type,
                audio_bytes=audio_bytes,
            )
            return await process_complaint_to_ticket(
                session,
                order_snapshot=order_snapshot,
                source="voice",
                original_text=transcript,
                transcription_languages=languages,
            )
    except (OrderNotFoundError, GladiaError, LLMProviderError, TimeoutError) as exc:
        _raise_processing_error(exc)
    finally:
        await audio.close()


def _sse(message: dict) -> str:
    return "data: " + json.dumps(message, default=lambda value: value.isoformat()) + "\n\n"


async def _stream_pipeline(
    session: Session,
    *,
    order_number: str,
    source: str,
    complaint_text: str | None = None,
    audio_filename: str | None = None,
    audio_content_type: str | None = None,
    audio_bytes: bytes | None = None,
) -> StreamingResponse:
    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    def report(stage: str) -> None:
        queue.put_nowait({"type": "stage", "stage": stage})

    async def run() -> None:
        try:
            async with asyncio.timeout(MAX_PROCESSING_SECONDS):
                report("verifying_order")
                order_snapshot = find_order_snapshot(session, order_number)
                original_text = complaint_text or ""
                languages: list[str] | None = None
                if source == "voice":
                    report("transcribing")
                    original_text, languages = await transcribe_urdu_english(
                        filename=audio_filename or "complaint-audio",
                        content_type=audio_content_type or "application/octet-stream",
                        audio_bytes=audio_bytes or b"",
                    )
                report("analyzing")
                receipt = await process_complaint_to_ticket(
                    session,
                    order_snapshot=order_snapshot,
                    source=source,
                    original_text=original_text,
                    transcription_languages=languages,
                    on_stage=report,
                )
                report("ticket_created")
                queue.put_nowait(
                    {"type": "result", "ticket": receipt.model_dump(mode="json")}
                )
        except OrderNotFoundError as exc:
            queue.put_nowait({"type": "error", "message": str(exc)})
        except (GladiaError, LLMProviderError) as exc:
            queue.put_nowait({"type": "error", "message": str(exc)})
        except TimeoutError:
            queue.put_nowait(
                {
                    "type": "error",
                    "message": "Complaint processing exceeded the deployment time limit. Please try again.",
                }
            )
        except Exception:
            queue.put_nowait(
                {
                    "type": "error",
                    "message": "We could not finish creating your ticket. Please try again.",
                }
            )
        finally:
            queue.put_nowait(None)

    async def events():
        task = asyncio.create_task(run())
        try:
            while True:
                message = await queue.get()
                if message is None:
                    break
                yield _sse(message)
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/text/progress")
async def submit_text_complaint_with_progress(
    request: ComplaintTextRequest,
    session: Session = Depends(get_session),
) -> StreamingResponse:
    return await _stream_pipeline(
        session,
        order_number=request.order_number,
        source="text",
        complaint_text=request.complaint_text,
    )


@router.post("/voice/progress")
async def submit_voice_complaint_with_progress(
    order_number: str = Form(min_length=4, max_length=40),
    audio: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> StreamingResponse:
    media_type = (audio.content_type or "").split(";", maxsplit=1)[0].lower()
    if media_type not in ALLOWED_AUDIO_TYPES:
        await audio.close()
        raise HTTPException(
            status_code=415,
            detail="Unsupported audio format. Upload WAV, MP3, M4A, OGG, or WebM audio.",
        )
    audio_bytes = await audio.read(MAX_AUDIO_BYTES + 1)
    await audio.close()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="The audio file is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio files must be 4 MB or smaller.")
    return await _stream_pipeline(
        session,
        order_number=order_number,
        source="voice",
        audio_filename=audio.filename or "complaint-audio",
        audio_content_type=media_type,
        audio_bytes=audio_bytes,
    )


@router.get("/tickets/{ticket_number}/status")
def get_customer_ticket_status(
    ticket_number: str,
    order_number: str = Query(min_length=4, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    """Return a small status view after matching the ticket with its order number."""
    row = session.exec(
        select(Ticket, Order)
        .join(Order, Ticket.order_id == Order.id)
        .where(Ticket.ticket_number == ticket_number.strip().upper())
        .where(Order.order_number == order_number.strip().upper())
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket or order number was not found.")

    ticket, order = row
    events = session.exec(
        select(TicketEvent)
        .where(TicketEvent.ticket_id == ticket.id)
        .order_by(TicketEvent.created_at.asc())
    ).all()
    return {
        "ticket_number": ticket.ticket_number,
        "order_number": order.order_number,
        "status": ticket.status,
        "summary": ticket.summary,
        "category": ticket.category,
        "priority": ticket.priority,
        "created_at": ticket.created_at,
        "updated_at": ticket.updated_at,
        "events": [
            {"event_type": event.event_type, "new_value": event.new_value, "created_at": event.created_at}
            for event in events
            if event.event_type in {"created", "status_changed"}
        ],
    }
