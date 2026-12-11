# Voice Complaint Desk

Voice Complaint Desk is a customer complaint intake and ticketing product for a fictional online apparel store. Customers verify an order number, submit a written complaint or Urdu/English voice note, and receive a ticket number and status. A LangGraph workflow prepares a structured English ticket for human support staff.

## Project structure
- backend/ — FastAPI, PostgreSQL persistence, complaint workflow, authentication and provider integrations.
- frontend/ — Next.js storefront, complaint portal, status view, support console and PWA.
- docs/ — requirements, product, UI/UX, schema, architecture and implementation design.

## User journeys
Customer: storefront → Help → order-number lookup → submit text/voice → view processing stages → receive ticket and status. Ticket status lookup needs ticket number and order number. No customer account is required.
Support: separate Support sign-in → queue → ticket/order/complaint detail → update status or assignment.

## Agent workflow
The backend uses a custom LangGraph StateGraph with an explicit supervisor node and four specialist nodes:
1. classify_issue — category, issue title and confidence.
2. extract_details — description, affected item, requested resolution and missing information.
3. summarize_complaint — English complaint and concise support summary.
4. assess_priority — priority and human-review decision/reason.
5. supervisor — routes to the next missing stage and caps graph steps.
6. finalize — validates completeness and returns ticket-ready output.
These are graph nodes, not separately deployed services. Pydantic structured outputs are validated. The graph does not create the database ticket; the complaint service does that after successful analysis.

## Tools and services
| Purpose | Implementation |
|---|---|
| API | FastAPI, Uvicorn, Pydantic |
| Database | PostgreSQL, SQLModel/SQLAlchemy, psycopg |
| Agent orchestration | LangGraph StateGraph with supervisor routing |
| Text LLMs | LangChain ChatOpenAI-compatible adapter; provider chain configured for Groq and OpenRouter |
| Speech-to-text | Gladia pre-recorded transcription configured for Urdu/English code-switching |
| Observability | Optional Langfuse traces |
| Support auth | pwdlib Argon2 hashes and JWT bearer tokens |
| Web/PWA | Next.js App Router, React, TypeScript, manifest and service worker |

## Data model
orders → order_items; orders → tickets; support_users → assigned tickets and ticket events; tickets → ticket_events. Tables are orders, order_items, support_users, tickets and ticket_events.
Statuses: new, under_review, in_progress, waiting_for_customer, resolved, closed.
Priorities: low, normal, high, urgent.
Categories: delivery, damaged_item, wrong_item, size_or_variant, return_or_exchange, payment, other.
Ticket number format: VCD-year-six-hex characters.

## Local commands
Backend (Python 3.12+ and uv):
~~~powershell
cd backend
uv sync --link-mode=copy
uv run fastapi dev --port 8001
~~~
Interactive API docs: http://127.0.0.1:8001/docs

Frontend:
~~~powershell
cd frontend
npm install
npm run dev
~~~
Set the frontend API base URL in frontend/.env.local. Put backend secrets in backend/.env; commit only example placeholders. Do not expose provider keys through NEXT_PUBLIC variables.

## API outline
- GET /health and /health/database
- GET /api/orders/{order_number}/lookup
- POST /api/complaints/text and /text/progress
- POST /api/complaints/voice and /voice/progress
- GET /api/complaints/tickets/{ticket_number}/status?order_number=...
- POST /api/support/login; GET /api/support/me
- GET /api/support/tickets and /{ticket_number}
- PATCH /api/support/tickets/{ticket_number}
- GET /api/support/workers
Progress endpoints stream stage, error and result SSE events.

## Deployment and boundaries
Deploy Next.js to Vercel, FastAPI to a separate Python ASGI host, and use managed PostgreSQL. Configure HTTPS, CORS, secrets, backups and frontend API URL.
Storefront/products/orders are fictional seed data; checkout/payment is not implemented. Current order-number-only verification is guessable and insufficient for public real customer data; a real integration needs ownership verification or OTP, rate limiting and privacy controls. Startup uses SQLModel create_all, not Alembic migrations. PWA offline behavior is limited to shell/fallback assets; complaint submission and status lookup require connectivity. Confirm provider quotas, availability and retention terms before public use.

## Documents
- [Technical Requirements](docs/TRD.md)
- [Product Requirements](docs/PRD.md)
- [UI/UX Brief](docs/UI-UX-BRIEF.md)
- [Backend Schema](docs/BACKEND-SCHEMA.md)
- [High-Level Design](docs/HLD.md)
- [Low-Level Design](docs/LLD.md)
- [Documentation index](docs/README.md)
