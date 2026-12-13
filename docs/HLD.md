# High-Level Design (HLD)
## Voice Complaint Desk

### 1. Purpose and scope
This document describes the implemented system boundary, runtime components, interactions, LangGraph workflow, persistence boundary, deployment topology and key security/reliability decisions.

Voice Complaint Desk is a complaint-intake and ticketing system for a fictional apparel storefront. A customer identifies an existing order by order number, then submits typed text or an Urdu/English voice note. Voice is transcribed by Gladia; both channels use the same complaint-analysis graph. FastAPI persists a ticket and its initial event in PostgreSQL. The customer receives a ticket number and can check status using ticket number plus order number. Support workers sign in separately to review and update tickets.

### 2. Goals and design principles
- Verify order existence before calling transcription or complaint-analysis providers.
- Keep voice and text on one analysis and ticket-creation path after transcription.
- Use a deterministic LangGraph supervisor to route specialist nodes; do not add an unnecessary manager LLM call.
- Validate every model result against structured Pydantic schemas.
- Keep AI recommendations advisory and expose uncertainty for human review.
- Keep database writes outside graph nodes; services own transactions.
- Return ticket success only after ticket and initial event commit.
- Keep provider and database secrets on the backend.

### 3. System context

~~~text
Customer browser/PWA ─┐
                      ├─ Next.js frontend ── HTTPS REST/SSE ── FastAPI
Support browser ──────┘                                      ├─ PostgreSQL
                                                             ├─ Gladia (voice)
                                                             ├─ LangGraph ── LLM providers
                                                             └─ optional Langfuse
~~~

Browsers are untrusted clients. PostgreSQL and provider credentials are backend-only. Complaint text/audio is sent to external AI services; deployment must consider their data-processing and retention terms.

### 4. Components and responsibilities
| Component | Responsibility | Current code area |
|---|---|---|
| Next.js frontend | Storefront, help flow, ticket status, support login/console, PWA | frontend/app |
| FastAPI composition root | Router registration, lifespan, CORS, request ID, health | backend/main.py |
| HTTP routes | Parse requests, validate, call services, return JSON/SSE | backend/api/routes |
| Complaint service | Order context, graph invocation, ticket and event transaction | backend/services/complaints.py |
| LangGraph workflow | State, supervisor routing, specialist nodes, finalize | backend/agents |
| LLM adapter | Provider configuration, schema calls, sequential fallback, Langfuse | backend/services/llm.py |
| Gladia adapter | Upload, create/poll transcription job, best-effort delete | backend/services/gladia.py |
| Support service | Queue scope, ticket details, row-locked updates and events | backend/services/support.py |
| Persistence/auth | SQLModel tables, sessions, Argon2, JWT | backend/models, backend/database, backend/core |

This is a modular monolith. Agent nodes are graph nodes in the API process, not separately deployed services or background workers.

### 5. LangGraph design
The graph is a compiled LangGraph StateGraph with START → supervisor, conditional routing from supervisor to one specialist, each specialist returning to supervisor, then finalize → END. The supervisor itself is deterministic: it inspects missing state fields and does not call a model.

Routing order:
1. Missing category → classify.
2. Missing issue description → extract.
3. Missing English complaint or summary → summarize.
4. Missing priority → assess_priority.
5. Otherwise → finalize.

The graph has MAX_SUPERVISOR_STEPS = 8. If that bound is exceeded, it marks the result for human review. The finalizer checks required analysis fields and flags missing information. Classification confidence below 0.6 forces human review.

Specialists:
- Classification: category, issue title, confidence.
- Detail extraction: factual issue description, affected item, requested resolution, missing information.
- English summary: English rendition plus concise support summary.
- Priority assessment: low/normal/high/urgent and human-review flag/reason.

Each node uses a Pydantic result model with extra fields forbidden. Prompts treat customer text as untrusted, forbid invented facts and avoid promises.

### 6. Main request/data flows
#### Text
Browser order lookup → FastAPI validates order and complaint → complaint service gets order/item context → LangGraph specialists run through configured LLM adapter → service creates ticket and created event in one transaction → JSON receipt or SSE result reaches browser.

#### Voice
Browser order lookup → API validates order, MIME type and <=4 MiB audio → Gladia upload and pre-recorded job → poll transcript with Urdu/English code switching → same graph and ticket service as text → receipt. Detected languages are passed into service but not persisted.

#### Support
Support login verifies Argon2 password and issues JWT → requests reload active user from database → queue/detail scope is checked → status/assignee update locks ticket row → change and event commit together → customer sees latest status on next lookup.

#### Progress streaming
Progress endpoints send SSE data frames for verifying_order, transcribing (voice), analyzing, creating_ticket and ticket_created, followed by result; failures send error. Streaming errors occur after HTTP response starts and therefore are SSE events, not HTTP status changes. Frontend treats a closed stream without a result as failure.

### 7. Persistence boundary
Tables are orders, order_items, support_users, tickets and ticket_events. Orders have multiple items and tickets; tickets have an order and optional assignee; tickets have many events. Foreign keys are explicit, while services use explicit joins rather than ORM relationship attributes.

Ticket stores order_id, not an immutable copy of all order/customer data. Queue and detail read customer/order information by joining the current order row. Graph receives an in-memory order/item context. Ticket plus initial event are atomic. Status/assignment changes plus event are atomic.

FastAPI startup runs SQLModel metadata create_all. This only creates missing tables; it does not migrate existing tables. Order and support seed scripts are run explicitly, not by the app lifespan. Alembic is not configured.

### 8. API surface
| Method/path | Access | Function |
|---|---|---|
| GET /health | Public | API liveness |
| GET /health/database | Public | Database SELECT 1 readiness |
| GET /api/orders/{order_number}/lookup | Public | Order and item lookup |
| POST /api/complaints/text | Public | Text complaint, JSON response |
| POST /api/complaints/text/progress | Public | Text with SSE progress |
| POST /api/complaints/voice | Public | Voice complaint, JSON response |
| POST /api/complaints/voice/progress | Public | Voice with SSE progress |
| GET /api/complaints/tickets/{ticket_number}/status?order_number=... | Public pair check | Limited status/timeline |
| POST /api/support/login | Public | Support JWT issuance |
| GET /api/support/me | JWT | Current user |
| GET /api/support/tickets | JWT | Filtered, paginated queue |
| GET /api/support/tickets/{ticket_number} | JWT | Detail and event history |
| PATCH /api/support/tickets/{ticket_number} | JWT | Status/assignment update |
| GET /api/support/workers | JWT | Assignment options |

Statuses: new, under_review, in_progress, waiting_for_customer, resolved, closed. Priorities: low, normal, high, urgent. Categories: delivery, damaged_item, wrong_item, size_or_variant, return_or_exchange, payment, other.

### 9. Reliability and limits
- Provider fallback is sequential; first valid structured result stops fallback for that node.
- Provider call has 120-second asyncio deadline and HTTP timeout 45 seconds; automatic HTTP retries are disabled.
- Graph analysis has a 600-second internal timeout, but each complaint API request is capped at 270 seconds to fit Vercel Hobby's 300-second function maximum. Multiple nodes and fallback attempts can still reach that request cap.
- Gladia polling interval is two seconds, maximum 150 seconds, with explicit HTTP client timeouts.
- Gladia job deletion is attempted in finally; cleanup failure is logged.
- External-provider or graph failure should not create a ticket receipt.
- Health endpoints separate API liveness from database reachability.
- SSE is not durable and has no resume token/job record.

### 10. Security and privacy
Implemented: support passwords are Argon2 hashed; support routes use HS256 bearer JWT and reload active user; CORS uses configured origins; audio MIME/size and complaint lengths are bounded; customer status lookup matches ticket and order; complaint prompts treat user content as untrusted; current Langfuse observations record outcomes/metadata without raw prompt text.

Limitations: order number is guessable and is weak identity verification; no API rate limiting is present; frontend stores support JWT in localStorage; provider retention review, CSP/security-header review and real-customer identity controls remain necessary before public real-data use. Request ID middleware generates a response header but is not consistently attached to logs.

### 11. Deployment topology
~~~text
Customer browser/PWA ──→ Vercel project (frontend/, Next.js)
Support browser ───────→ Vercel project (frontend/, Next.js)
                                  │ HTTPS API requests
                                  ▼
                         Vercel project (backend/, FastAPI)
                           ├──→ Neon Free PostgreSQL (pooled TLS URL)
                           ├──→ Gladia API (voice transcription)
                           ├──→ configured LLM providers
                           └──→ optional Langfuse tracing
~~~
Both Vercel projects connect to the same GitHub repository with different root directories. Frontend environment contains NEXT_PUBLIC_API_BASE_URL. Backend environment contains DATABASE_URL, provider credentials/models/order, Gladia settings, JWT secret/expiry, CORS origins, support seed values and optional Langfuse settings. Keep secrets in Vercel Environment Variables, never in GitHub. Local commands: backend uses uv run fastapi dev --port 8001; frontend uses npm run dev.

### 12. Decisions and future boundary
| Decision | Benefit | Cost/limitation |
|---|---|---|
| Modular monolith | Simple local/deployment model, clear code modules | Long provider requests occupy API requests |
| Deterministic graph supervisor | Transparent routing without extra LLM call | Specialist calls remain sequential |
| Shared text/voice graph | Consistent ticket semantics | Voice requires transcription first |
| SSE progress | Simple live progress UX | Not resumable or durable |
| PostgreSQL event history | Queryable relational state | Generic events are not a complete compliance audit |
| External providers | No self-hosted speech/LLM infrastructure | Network, quota, latency and privacy dependency |
| create_all | Easy initial local setup | Must add versioned migrations before schema evolution |

If volume grows, move provider work to durable jobs, add idempotency, queue state and reconnectable progress. Before production schema changes, introduce migrations. Add strong customer ownership verification, abuse throttling, retention policy, alerts and restore procedures before using real customer data.

## Appendix A — System Architecture Diagram

~~~mermaid
flowchart LR
    C[Customer Browser / PWA]
    S[Support Team Browser]

    subgraph FE[Next.js Frontend]
        STORE[Storefront]
        HELP[Complaint Portal]
        TRACK[Ticket Status]
        CONSOLE[Support Console]
    end

    subgraph API[FastAPI Backend]
        ROUTES[API Routes]
        AUTH[Support Authentication]
        CS[Complaint Service]
        SS[Support Service]
        GRAPH[LangGraph Workflow]
        LLM[LLM Provider Adapter]
        GLADIA[Gladia Transcription Adapter]
    end

    DB[(PostgreSQL)]
    PROVIDERS[Groq / OpenRouter]
    SPEECH[Gladia API]
    TRACE[Optional Langfuse]

    C --> FE
    S --> FE
    STORE --> HELP
    HELP --> ROUTES
    TRACK --> ROUTES
    CONSOLE --> AUTH
    CONSOLE --> ROUTES
    ROUTES --> CS
    ROUTES --> SS
    ROUTES --> DB
    AUTH --> DB
    CS --> DB
    CS --> GRAPH
    GRAPH --> LLM
    LLM --> PROVIDERS
    CS --> GLADIA
    GLADIA --> SPEECH
    GRAPH -. optional tracing .-> TRACE
    LLM -. optional tracing .-> TRACE
~~~
