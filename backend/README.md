# Voice Complaint Desk — Backend

FastAPI and PostgreSQL backend for an online store complaint workflow. The customer supplies an order number and sends a complaint as text or a voice note. Processing is automatic: successful analysis creates a support ticket immediately; the customer does not review an AI draft.

## Architecture

The complaint process uses a custom LangGraph `StateGraph` with a supervisor node routing through fixed specialist steps: classification, detail extraction, English rewrite and summary, and priority assessment. The fixed sequence is explicit. LLM provider fallback validates each specialist's structured output before accepting a provider response.

## Local setup

Run commands from this `backend` directory.

1. Copy `.env.example` to `.env` if `.env` does not already exist.
2. Set `DATABASE_URL` and a private random `SUPPORT_JWT_SECRET` (at least 32 characters).
3. Set two fictional support-worker names, emails, and local passwords. The seeder stores password hashes in PostgreSQL. Replace the easy local passwords before any real deployment.
4. Create the PostgreSQL database, then start the API:

   ```powershell
   uv run fastapi dev --port 8001
   ```

5. Seed fictional orders and support users in separate terminals:

   ```powershell
   uv run python -m database.seed
   uv run python -m database.seed_support
   ```

API docs are available at `http://127.0.0.1:8001/docs`.

## Main endpoints

- `GET /health` and `GET /health/database`
- `GET /api/orders/{order_number}/lookup`
- `POST /api/complaints/text/progress` (streams workflow stages and returns a ticket)
- `POST /api/complaints/voice/progress` (streams transcription and workflow stages)
- `GET /api/complaints/tickets/{ticket_number}/status?order_number=...` (customer status lookup)
- `POST /api/support/login`
- `GET /api/support/workers`
- `GET /api/support/tickets`
- `GET /api/support/tickets/{ticket_number}`
- `PATCH /api/support/tickets/{ticket_number}`

The progress endpoints emit real processing stages while the complaint agents run and return the created ticket after successful processing. The customer can reopen the status page using the ticket number and verify with the linked order number. Support endpoints require a bearer token. Configure `FRONTEND_ORIGINS` for the deployed frontend. Configure provider keys only when ready to make real transcription or LLM requests; those requests may use provider credits.

## Scope and deployment notes

The included orders and worker accounts are fictional. Order-number-only verification is for this fictional store; before connecting real customer records, use the commerce system's customer-authentication/ownership check and add request rate limits. Confirm Gladia's uploaded-audio retention and deletion behavior before processing real customer audio. The current SQLModel `create_all()` setup creates missing tables but does not migrate existing schemas; schema migrations are intentionally deferred for this initial fake-data backend.
