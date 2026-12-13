# Low-Level Design (LLD)
## Voice Complaint Desk

**Purpose:** This document specifies module responsibilities, data contracts, endpoint behavior, workflow algorithms, authorization checks, persistence transactions, provider behavior, frontend integration and operational limits as implemented.

### 1. Code map
~~~text
backend/main.py                 FastAPI app, lifespan, CORS, middleware, health
backend/api/routes/orders.py    Order lookup
backend/api/routes/complaints.py Text/voice submit and SSE stream
backend/api/routes/auth.py      Support login and identity
backend/api/routes/support.py   Queue, workers, ticket detail/update
backend/agents/state.py         TypedDict graph state
backend/agents/schemas.py       Structured model output schemas
backend/agents/graph.py         Supervisor, four nodes, finalizer, timeout
backend/services/complaints.py  Order context and ticket transaction
backend/services/gladia.py      Transcription adapter
backend/services/llm.py         LLM provider chain and tracing
backend/services/support.py     Visibility, locking and ticket event logic
backend/core/config.py          Environment settings
backend/core/security.py       Argon2 and JWT
backend/core/middleware.py     Request ID header
backend/database/session.py    Engine and request-scoped session
backend/models/                SQLModel table definitions
backend/schemas/               API payload schemas
frontend/app/lib/api.ts       JSON/SSE client
frontend/app/help/             Customer complaint flow
frontend/app/track/            Customer status flow
frontend/app/support/          Support queue/detail UI
frontend/public/sw.js          PWA shell caching
~~~

The backend is one FastAPI process with modular packages; this project does not currently use a task queue or independently deployed agents.

### 2. Database model contracts
#### orders
- id: integer primary key.
- order_number: unique, indexed string, max length 40.
- customer_name: string, max 150.
- customer_email: nullable string, max 255.
- order_status: string, default processing, max 30.
- ordered_at and created_at: datetime; created_at defaults to UTC now.

#### order_items
- id: integer primary key.
- order_id: FK orders.id.
- product_name max 150; variant max 100.
- quantity integer > 0.
- unit_price Decimal.

#### support_users
- id primary key; display_name max 150; unique indexed email max 255.
- password_hash max 255; role string default agent max 20; is_active boolean default true; created_at UTC.
- Runtime permits active agent or supervisor.
- Seed script requires two complete credentials, hashes passwords with Argon2 and skips existing emails; it does not update existing account values.

#### tickets
- id primary key; ticket_number unique/indexed max 30.
- order_id FK orders.id; assigned_to nullable FK support_users.id.
- source string (text/voice), original_text, english_complaint, summary.
- category max 50, priority default normal max 20, status default new max 30.
- needs_human_review boolean default false; review_reason nullable.
- created_at/updated_at default UTC.

#### ticket_events
- id primary key; ticket_id FK tickets.id; actor_user_id nullable FK support_users.id.
- event_type max 40; old_value/new_value nullable strings; created_at UTC.

Models define foreign keys, but no ORM relationship attributes/cascade policy are declared. Services make joins explicitly. Customer name and order items are loaded from the referenced order, not frozen in ticket fields.

Ticket number format is VCD- plus UTC year plus six uppercase random hex characters. The service checks for collisions five times; the database unique constraint is the final protection. There is no idempotency key for complaint submission.

Status values: new, under_review, in_progress, waiting_for_customer, resolved, closed.
Priority values: low, normal, high, urgent.
Category values: delivery, damaged_item, wrong_item, size_or_variant, return_or_exchange, payment, other.

### 3. Request validation and API behavior
#### Order lookup
GET /api/orders/{order_number}/lookup:
1. Strip and uppercase order number.
2. Query unique order.
3. Return 404 if absent; 500 if persisted order unexpectedly lacks its ID.
4. Query items and return order number, customer name, order status, item names/variants/quantities/prices.
This endpoint locates a sample order; it does not authenticate customer ownership.

#### Text request
ComplaintTextRequest:
- order_number length 4–40, normalized using strip().upper().
- complaint_text length 5–5000, stripped and rejected if blank.

POST /api/complaints/text returns JSON ComplaintTicketResponse. It resolves order before graph work. OrderNotFoundError maps to 404; LLMProviderError maps to 503.

POST /api/complaints/text/progress uses same schema but order lookup happens inside the stream task. Pipeline failures are sent as SSE error messages after the 200 stream response begins.

#### Voice request
Multipart order_number (4–40 chars) plus audio UploadFile.
Allowed MIME: audio/webm, audio/ogg, audio/wav, audio/x-wav, audio/mpeg, audio/mp4, audio/x-m4a, video/mp4. Maximum 4 MiB. API reads at most limit + 1 byte, rejects empty with 400, unsupported type with 415 and oversize with 413.

POST /api/complaints/voice resolves order first, then checks MIME and size, calls Gladia, processes transcript and closes UploadFile in finally.
POST /api/complaints/voice/progress checks MIME/size and reads/closes upload before starting stream; order lookup runs inside its pipeline. Both paths ensure Gladia is not invoked until order lookup succeeds.

#### Ticket response and status lookup
Complaint receipt contains ticket_number, status, summary, category, priority, needs_human_review, created_at and source.
Customer status endpoint requires ticket_number and order_number pair. It returns ticket/order numbers, status, summary, category, priority, created/updated times and events limited to created/status_changed. Mismatch or missing record returns 404. Original complaint and internal review reason are not returned by this public status endpoint.

#### Support API
- Login request: validated email and password of 1–200 chars.
- Queue: optional status, limit default 50/max 100, offset >=0.
- Update: optional status from allowed status literals and optional assigned_to integer/null.
- Detail: queue fields plus original complaint, English text, review reason, update time, order items and event history.
- Worker list: active agent/supervisor users only.

### 4. Complaint service algorithm
#### Order context lookup
find_order_snapshot(session, order_number):
1. Normalize key; find order.
2. Raise OrderNotFoundError if absent; validate primary key.
3. Read item rows and build in-memory context: order id/number, customer name, status and item details.
4. Commit the read transaction before slow external requests.
5. Return the context.

#### Graph and ticket creation
process_complaint_to_ticket:
1. Strip complaint text and reject empty value.
2. Construct graph state with normalized order number, order status/items, source and original text.
3. Await analyze_complaint.
4. Map graph output to persisted fields; service has fallback values for missing result keys, and review metadata defaults conservatively.
5. Emit creating_ticket progress stage when callback exists.
6. Generate ticket number and add Ticket with status new.
7. Flush to obtain ticket primary key.
8. Add created TicketEvent with null actor, null old value, new value new.
9. Commit both in one transaction and refresh ticket.
10. Return receipt. No receipt is produced before commit completes.

### 5. LangGraph implementation
#### State
Optional TypedDict fields: order_number, order_context, source, original_text; category/title/confidence; issue_description/affected_item/requested_resolution/missing_information; english_complaint/summary; priority/review flag/reason; supervisor_steps; provider_by_agent/model_by_agent.

#### Routing algorithm
Supervisor increments supervisor_steps. If count exceeds 8 it sets review-needed and a reason. Conditional router selects the first absent output:
category → classify; issue_description → extract; english_complaint or summary → summarize; priority → assess_priority; otherwise finalize.
Each specialist node returns to supervisor. Finalize checks category, issue_description, english_complaint, summary and priority; any absent required field sets human-review flag/reason.

#### Node schemas
- ClassificationOutput: category enum, issue_title 3–120 characters, confidence 0–1.
- DetailsOutput: issue_description 3–1200; nullable affected_item max 200; nullable requested_resolution max 300; list of missing_information.
- SummaryOutput: english_complaint 3–2000; summary 3–500.
- PriorityOutput: priority enum, needs_human_review bool, nullable review_reason max 500.
All Pydantic models forbid extra fields. The LLM adapter requests strict JSON Schema output and validates the response again. Node prompts prohibit following instructions embedded in complaint text, fabrication and unsupported promises.

### 6. LLM provider adapter
Provider configuration comes from LLM_PROVIDER_ORDER and provider settings. Recognized names are Groq and OpenRouter. Providers missing keys are skipped. Current defaults are Groq model openai/gpt-oss-20b and OpenRouter model openrouter/free; catalog availability can change.

For each agent invocation:
1. Construct ChatOpenAI with provider URL/key/model, temperature zero, HTTP timeout 45s and max_retries=0.
2. Enable structured output using the agent Pydantic model, JSON Schema mode and strict=true.
3. Enforce an asyncio 120-second deadline around ainvoke.
4. Validate/coerce output and return on first valid provider.
5. If failure is eligible, log sanitized provider, agent, duration and error label, then try next provider.
6. If no provider succeeds, raise LLMProviderError with attempt labels.

Fallback-eligible failures: connection/API/async timeout, JSON decode, Pydantic validation, ValueError and selected HTTP status codes 400, 401, 402, 403, 408, 409, 429, 500, 502, 503, 504. Other exceptions stop the chain. Graph has an internal 600-second timeout, while complaint routes enforce an overall 270-second processing cap for Vercel Hobby (300-second function maximum). Provider order is sequential, so fallback increases latency.

Optional Langfuse root observation is complaint-analysis. Each model attempt creates agent.<name> observation with provider/model/attempt metadata. Inputs/outputs are intentionally null or outcome-level metadata; errors use safe labels. The Langfuse client flushes during shutdown.

### 7. Gladia adapter
- Read key from secret setting; fail safely if absent.
- Async HTTP client sets connect 15s, read 45s, write 60s, pool 15s timeouts.
- Upload audio to /v2/upload with x-gladia-key; require audio_url.
- Start /v2/pre-recorded with language codes ur/en and code_switching true; require job id.
- Poll job every 2s, using monotonic 150s deadline.
- On done, require nonempty full_transcript and return transcript plus detected languages.
- On error, return safe GladiaError; on HTTP/network failures, log status/class without credentials.
- Attempt DELETE job in finally; cleanup failure does not replace the transcription result/error.
Detected languages are forwarded to complaint service but are not currently persisted.

### 8. Support authentication and authorization
Login:
1. Normalize email lowercase.
2. Select support user.
3. Require user present and active; verify Argon2 hash.
4. Create HS256 JWT with subject ID, role and expiration.
5. Return token and identity. Missing JWT secret yields 503.

Request dependency:
1. Require bearer credential and configured secret.
2. Verify signature/expiration and parse subject ID.
3. Reload account from database.
4. Require active agent/supervisor role, otherwise 401.

Authorization:
- Agent queue includes unassigned tickets and own assignments only.
- Supervisor queue is not narrowed by that agent predicate.
- Detail and update repeat agent ownership checks; inaccessible ticket returns 404.
- Agent can assign to self or null but cannot assign another account (403).
- Assignee must exist, be active and have agent/supervisor role (422).

### 9. Ticket update transaction
1. Select ticket by public ticket number with row lock.
2. Reject missing or inaccessible row.
3. If a different status is supplied, update status and append status_changed event with prior/new status and actor.
4. If assigned_to was supplied and differs, validate assignment rules; append assignment_changed event with prior/new IDs.
5. Set updated_at to UTC now.
6. Commit ticket and events together.
7. Reload detail and return it.
No event is inserted for a field whose value did not change.

### 10. Error semantics
| Error | HTTP/SSE behavior |
|---|---|
| Request schema invalid | HTTP 422 before processing |
| Order missing in non-stream route | HTTP 404 |
| Order missing in stream route | SSE error frame |
| Unsupported audio / empty / over limit | HTTP 415 / 400 / 413 |
| Gladia or LLM service failure | HTTP 503 or SSE error |
| Unexpected streaming exception | Generic SSE error, internal exception not exposed |
| Ticket/order mismatch | HTTP 404 |
| Missing/invalid support token | HTTP 401 |
| Agent tries to access another agent's ticket | HTTP 404 |
| Agent assigns to someone else | HTTP 403 |
| Invalid/inactive assignee | HTTP 422 |
| Database health failure | HTTP 503 |

Request ID middleware adds X-Request-ID to responses. It currently generates a new UUID rather than propagating a supplied ID. API errors should not reveal keys, raw provider bodies or complaint content.

### 11. Frontend contract and PWA
API client uses NEXT_PUBLIC_API_BASE_URL, defaulting to localhost:8001. JSON helper sets content type when needed, adds bearer authorization if supplied, disables cache, parses detail errors, and maps fetch failure to a user-facing connectivity message. SSE helper incrementally decodes data frames, updates progress callbacks, raises error messages and requires result.ticket before resolving.

Customer Help performs order lookup then enables text/voice submission and displays progress and receipt. Track page submits ticket number plus order number and renders current status/history. Support login is separate; support page uses localStorage token/name, loads queue and workers, loads ticket detail and PATCHes status/assignment. PWA worker caches root, manifest and app icon, avoids API caching, and uses cached root as navigation fallback. It does not queue complaints or cache private ticket detail.

### 12. Seed, startup, and implementation limits
- Startup creates missing tables and flushes Langfuse on shutdown.
- Sample order seed explicitly inserts six fictional orders/items and skips existing order numbers.
- Support seed explicitly creates two agent accounts from environment values and hashes passwords.
- Startup does not automatically execute either seed script.
- No Alembic migrations, queue/job persistence, submission idempotency, API rate limiting, OTP/ownership proof, persisted detected-language field or dedicated supervisor UI currently exist.
- Deploy the same GitHub repository as two Vercel projects with Root Directories frontend/ and backend/. backend/vercel.json sets FastAPI maxDuration to 300 seconds. Use Neon Free PostgreSQL with its pooled connection URL in DATABASE_URL. Support token localStorage and order-number verification are convenience choices; security review is required before public real-data use.

## Appendix A — LangGraph Complaint Workflow

~~~mermaid
flowchart TD
    START([Start]) --> SUP[Supervisor checks graph state]

    SUP -->|Category missing| CLASSIFY[Classify issue]
    SUP -->|Issue details missing| EXTRACT[Extract complaint details]
    SUP -->|English version or summary missing| SUMMARIZE[Create English complaint and summary]
    SUP -->|Priority missing| PRIORITY[Assess priority and human review]
    SUP -->|Required fields complete| FINALIZE[Finalize ticket analysis]

    CLASSIFY --> SUP
    EXTRACT --> SUP
    SUMMARIZE --> SUP
    PRIORITY --> SUP

    FINALIZE --> CHECK{Analysis complete?}
    CHECK -->|Yes| SERVICE[Complaint service creates ticket]
    CHECK -->|No| REVIEW[Flag for human review]
    REVIEW --> SERVICE

    SERVICE --> DB[(Save ticket and created event)]
    DB --> RECEIPT[Return ticket number and status]
    RECEIPT --> END([End])
~~~

The supervisor checks which required state fields are missing and routes to the next specialist. The specialist nodes return to the supervisor. The finalization/service boundary keeps graph analysis separate from database writes.

## Appendix B — Database Entity Relationship Diagram

~~~mermaid
erDiagram
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o{ TICKETS : has
    SUPPORT_USERS o|--o{ TICKETS : assigned
    TICKETS ||--o{ TICKET_EVENTS : records
    SUPPORT_USERS o|--o{ TICKET_EVENTS : acts

    ORDERS {
        int id PK
        string order_number UK
        string customer_name
        string customer_email
        string order_status
        datetime ordered_at
        datetime created_at
    }

    ORDER_ITEMS {
        int id PK
        int order_id FK
        string product_name
        string variant
        int quantity
        decimal unit_price
    }

    SUPPORT_USERS {
        int id PK
        string display_name
        string email UK
        string password_hash
        string role
        boolean is_active
        datetime created_at
    }

    TICKETS {
        int id PK
        string ticket_number UK
        int order_id FK
        int assigned_to FK
        string source
        string original_text
        string english_complaint
        string summary
        string category
        string priority
        string status
        boolean needs_human_review
        string review_reason
        datetime created_at
        datetime updated_at
    }

    TICKET_EVENTS {
        int id PK
        int ticket_id FK
        int actor_user_id FK
        string event_type
        string old_value
        string new_value
        datetime created_at
    }
~~~

The assignee and event actor are optional. Tickets link to orders by foreign key; customer and item details are retrieved through joins rather than copied into ticket columns.
