# Technical Requirement Document
## Purpose
Accept online apparel order complaints by text or Urdu/English voice, convert them into concise structured English support tickets using a supervised LangGraph workflow, and let customers and support staff see ticket progress.

## Scope
Included: fictional storefront and seeded orders; order number lookup; text and voice intake; Gladia transcription; LangGraph analysis; ticket creation and event history; customer ticket/status receipt; separate support login and console; optional Langfuse traces; responsive PWA.
Excluded: real checkout/payments, customer account login, live store/carrier integration, automated refunds or final resolution decisions, and Alembic migrations in current code.

## Stack
Python 3.12+, FastAPI, Pydantic, SQLModel/SQLAlchemy, psycopg, PostgreSQL; LangGraph StateGraph and LangChain ChatOpenAI-compatible client; configurable Groq/OpenRouter provider chain; Gladia speech transcription; optional Langfuse; pwdlib Argon2 and JWT; Next.js App Router, React, TypeScript and PWA assets.

## Functional requirements
1. Existing order must be looked up before complaint processing.
2. Customer can submit text or supported audio; audio size/type is validated before provider calls.
3. Voice is transcribed; both paths go through the same complaint analysis and ticket service.
4. Progress is shown (verification, transcription for voice, analysis, ticket creation).
5. Ticket includes order/customer context, source, original input, English complaint, summary, category, priority, status and review flags.
6. Customer receives ticket number and can look up status with ticket number plus order number.
7. Authenticated support workers can see permitted queue/ticket details and update status/assignment.
8. Each creation and update is persisted with event history; ticket and initial event commit atomically.
9. Provider failures are bounded and return a clear error; no false ticket receipt on failure.
10. Health endpoints report API and database readiness.

## Quality and security requirements
Responsive, accessible forms; input bounds; Argon2 password hashes; JWT-protected support API; server-only credentials; restricted CORS; transactional updates; bounded workflow and provider execution; uncertain/incomplete results flagged for human review; raw complaint text not sent to Langfuse observations in current implementation.

## Constraints
Order-number-only verification is guessable and not adequate for real public customer data. Free provider quotas and catalogs can change. PWA does not queue complaints offline. Startup SQLModel create_all creates missing tables but does not migrate existing schema. Provider fallback may increase latency.

## Deployment
Deploy the GitHub monorepo as two Vercel projects (frontend/ and backend/); run FastAPI as a Python Function; use Neon Free PostgreSQL through a pooled TLS connection restricted to the API; configure HTTPS, CORS allowlist, secure secrets, persistent JWT secret and backups. The free-tier build caps audio at 4 MiB and complaint processing at 270 seconds to fit Vercel Hobby limits.

## Acceptance
Valid seeded order can submit either text or supported voice and receive a ticket; invalid order is rejected before AI/transcription; ticket/order pair protects status lookup; support changes are recorded and visible to customer; structured output failures do not create partial tickets.
