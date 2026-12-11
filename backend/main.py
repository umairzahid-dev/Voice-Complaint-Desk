from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlmodel import SQLModel
from starlette.middleware.cors import CORSMiddleware

import models
from api.routes.auth import router as support_auth_router
from api.routes.complaints import router as complaints_router
from api.routes.orders import router as orders_router
from api.routes.support import router as support_tickets_router
from api.routes.support import workers_router as support_workers_router
from core.config import settings
from core.middleware import RequestIdMiddleware
from database.session import engine
from services.llm import get_langfuse_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    try:
        yield
    finally:
        langfuse = get_langfuse_client()
        if langfuse is not None:
            langfuse.flush()


app = FastAPI(
    title="Voice Complaint Desk API",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_frontend_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

app.include_router(orders_router)
app.include_router(complaints_router)
app.include_router(support_auth_router)
app.include_router(support_tickets_router)
app.include_router(support_workers_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/database")
def database_health_check() -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        ) from exc

    return {"status": "ok", "database": "connected"}
