# Voice Complaint Desk

Voice Complaint Desk is a complaint intake and ticketing system for an apparel store. Customers can submit a complaint by text or Urdu/English voice note. The system checks the order, transcribes voice complaints when needed, analyzes the complaint through a supervisor-led LangGraph workflow, and creates a structured ticket for human support.

Customers receive a ticket number and can check its status. Support workers use a separate, protected console to review and manage tickets.

## Live Links

- **Frontend Live Link:** https://voice-complaint-desk.vercel.app/
- **Backend API Live Link:** https://voice-complaint-desk-backend.vercel.app/docs
- **Database:** PostgreSQL

The frontend can be deployed to Vercel. Live complaint processing also requires the FastAPI backend and PostgreSQL to be deployed and configured.

## What it is for

- Accepting customer complaints as typed text or voice notes.
- Handling Roman Urdu, Urdu, English and mixed Urdu/English voice through Gladia transcription configuration.
- Turning the complaint into a concise English support ticket with category, priority and human-review indicators.
- Giving the customer a ticket number and status view.
- Helping support staff review and update tickets without having to listen to every voice note.

The apparel storefront and orders use fictional data. Checkout, payments and live commerce-platform integration are not implemented. AI processing runs when a complaint is submitted; browsing the storefront or looking up an order does not call the transcription or LLM providers.

## Try the Deployed Project

### Check the deployment without using AI provider credits

These checks do not submit a complaint or call Gladia, Groq, or OpenRouter.

1. Open the [API documentation](https://voice-complaint-desk-backend.vercel.app/docs) and confirm the Swagger page loads.
2. Open the API health endpoint: https://voice-complaint-desk-backend.vercel.app/health
3. Open the database health endpoint: https://voice-complaint-desk-backend.vercel.app/health/database
4. In Swagger, expand **GET /api/orders/{order_number}/lookup**, select **Try it out**, enter `VCD-ORD-1001`, and select **Execute**. The API should return the sample order and its items.

The seeded sample orders are `VCD-ORD-1001` through `VCD-ORD-1006`.


### Try submitting a complaint

1. Open the storefront and select **Help**.
2. Enter one of these sample order numbers: `VCD-ORD-1001`, `VCD-ORD-1002`, `VCD-ORD-1003`, `VCD-ORD-1004`, `VCD-ORD-1005`, or `VCD-ORD-1006`.
3. After the order is found, submit a complaint by text or voice.
4. Follow the processing stages shown on the page. For a voice complaint, the system transcribes the recording; then the complaint analysis workflow prepares the ticket.
5. When processing finishes, note the ticket number shown to the customer.
6. Open the ticket status page and enter the ticket number and the same order number to view its current status.

**Provider usage:** submitting a text complaint calls a configured LLM provider. Submitting a voice complaint calls Gladia for transcription and then an LLM provider. These actions may use provider quota or credits. Use the health and order lookup steps above if you only want to check that the deployment and database are reachable.

### View the Support Workflow

1. Open the support login page.
2. Sign in with the dedicated showcase support account.
3. Open a ticket to inspect its complaint summary, order details, priority, and event history.
4. Change the ticket status or assignment and save. The customer can then see the updated status on the ticket status page.

The showcase account should only be used with this project’s fictional data. Its login details should be provided separately or added here only after creating a dedicated account for public review. Do not publish a real support account password or any API keys.

## Why it is built this way

| Choice | Reason |
|---|---|
| Separate customer and support experiences | Customers submit and view their own ticket status; workers use a protected operational console |
| Order-number lookup before intake | Only orders present in the application database can proceed through the complaint workflow |
| Text and voice converge on one workflow | Transcription is the only extra step for voice; ticket analysis remains consistent |
| LangGraph StateGraph with a supervisor node | The supervisor routes to whichever analysis stage is missing and bounds the workflow |
| Four specialist AI nodes | Classification, detail extraction, English rewriting/summarization and priority assessment have distinct output schemas |
| Pydantic structured outputs | Each model result is checked against a defined schema before being used |
| FastAPI service owns ticket persistence | Graph analysis stays separate from PostgreSQL writes; ticket and initial event are committed together |
| PostgreSQL event history | Support status and assignment changes are recorded for the ticket timeline |
| Server-sent events | The complaint page can show processing stages during longer transcription and analysis requests |
| Provider adapter and fallback | A configured second LLM provider can be tried when an eligible provider failure occurs |
| Gladia transcription adapter | Avoids hosting a speech model in the backend and supports configured Urdu/English transcription |
| Optional Langfuse | Provides workflow and model-attempt traces when configured |
| PWA shell caching | Provides install support and a basic offline storefront shell; complaint APIs remain online-only |

## High-level design (HLD)

~~~mermaid
flowchart LR
    C[Customer Browser / PWA]
    W[Support Worker Browser]

    subgraph FE[Next.js Frontend]
        SHOP[Storefront]
        HELP[Complaint Portal]
        TRACK[Ticket Status]
        CONSOLE[Support Console]
    end

    subgraph API[FastAPI Backend]
        ROUTES[API Routes]
        ORDER[Order Lookup]
        COMPLAINT[Complaint Service]
        GRAPH[LangGraph Workflow]
        SUPPORT[Support Service]
        AUTH[Support Authentication]
        GLADIA[Gladia Adapter]
        LLM[LLM Provider Adapter]
    end

    DB[(PostgreSQL)]
    SPEECH[Gladia API]
    MODELS[Groq / OpenRouter]
    LF[Optional Langfuse]

    C --> SHOP --> HELP
    HELP --> ROUTES
    HELP --> TRACK
    TRACK --> ROUTES
    W --> CONSOLE --> AUTH
    CONSOLE --> ROUTES
    ROUTES --> ORDER
    ROUTES --> COMPLAINT
    ROUTES --> SUPPORT
    AUTH --> DB
    ORDER --> DB
    COMPLAINT --> GRAPH
    COMPLAINT --> GLADIA
    COMPLAINT --> DB
    GRAPH --> LLM --> MODELS
    GLADIA --> SPEECH
    SUPPORT --> DB
    GRAPH -. optional traces .-> LF
    LLM -. optional traces .-> LF
~~~

### Complaint agent workflow

~~~mermaid
flowchart LR
    IN[Verified order + complaint text] --> SUP[Supervisor]
    SUP -->|Category missing| CLASSIFY[Classify issue]
    CLASSIFY --> SUP
    SUP -->|Details missing| EXTRACT[Extract details]
    EXTRACT --> SUP
    SUP -->|English text or summary missing| SUMMARY[English rewrite + summary]
    SUMMARY --> SUP
    SUP -->|Priority missing| PRIORITY[Assess priority + human review]
    PRIORITY --> SUP
    SUP -->|Required fields ready| FINAL[Finalize analysis]
    FINAL --> CREATE[Create ticket + initial event]
    CREATE --> DB[(PostgreSQL)]
    DB --> RECEIPT[Ticket number + status]
~~~

The supervisor is a deterministic LangGraph node, not another LLM call. It checks graph state and routes to the first missing stage. Each specialist returns to the supervisor. Graph execution is bounded; incomplete or uncertain results are flagged for human review. The complaint service creates the ticket after analysis; agents do not write to the database.

## Low-level design (LLD)

### Backend files

| File or folder | Responsibility |
|---|---|
| backend/main.py | FastAPI setup, startup table creation, router registration, CORS, request ID middleware and health endpoints |
| backend/api/routes/orders.py | Order-number lookup API |
| backend/api/routes/complaints.py | Text/voice submission, audio validation, progress SSE and customer ticket status |
| backend/api/routes/auth.py | Support login and current-user endpoint |
| backend/api/routes/support.py | Authenticated ticket queue, details, worker list and updates |
| backend/agents/state.py | Typed LangGraph complaint state |
| backend/agents/schemas.py | Pydantic output contracts for specialist nodes |
| backend/agents/graph.py | Supervisor routing, specialist nodes, finalization and graph timeout |
| backend/services/complaints.py | Order context, graph call, ticket number creation and ticket/event transaction |
| backend/services/llm.py | Groq/OpenRouter configuration, structured output, fallback and optional Langfuse tracing |
| backend/services/gladia.py | Audio upload, transcription polling and best-effort job cleanup |
| backend/services/support.py | Queue visibility rules, ticket detail, row-locked updates and history events |
| backend/core/config.py | Environment-backed settings and secret fields |
| backend/core/security.py | Argon2 password checks, JWT creation and bearer-token validation |
| backend/core/middleware.py | X-Request-ID response header |
| backend/database/session.py | PostgreSQL engine and request-scoped database session |
| backend/database/seed.py | Explicit seed command for fictional orders and items |
| backend/database/seed_support.py | Explicit seed command for two support users |
| backend/models/ | SQLModel table definitions |
| backend/schemas/ | API request and response validation |

### Agents and tools

| Agent/node | Type | Responsibility |
|---|---|---|
| classify_issue | LLM specialist | Selects complaint category, issue title and confidence |
| extract_details | LLM specialist | Extracts issue description, affected item, requested resolution and missing information |
| summarize_complaint | LLM specialist | Produces neutral English complaint text and a short summary |
| assess_priority | LLM specialist | Recommends priority and whether human review is needed |
| supervisor | Deterministic graph node | Routes to the next missing specialist stage; does not call an LLM |
| finalize | Deterministic graph node | Checks required outputs and marks incomplete analysis for human review |

There are **four AI specialists** and **six LangGraph nodes total** including the supervisor and finalizer. The graph does not currently use LangGraph ToolNode or agent tool-calling. External integrations are called through backend service adapters:

| Integration | Use |
|---|---|
| Groq | Configurable LLM provider |
| OpenRouter | Configurable fallback/alternate LLM provider |
| Gladia | Urdu/English voice transcription |
| Langfuse | Optional traces for graph and model attempts |
| PostgreSQL | Application database; not an AI tool |

The provider order is controlled by LLM_PROVIDER_ORDER. The default in backend settings is Groq followed by OpenRouter; backend/.env can override it. Only configured providers with keys are attempted. Provider/model availability and free quotas can change.

### API

| Method and path | Purpose |
|---|---|
| GET /health | API liveness |
| GET /health/database | Database connectivity check |
| GET /api/orders/{order_number}/lookup | Find an order and return its item summary |
| POST /api/complaints/text | Submit text and return the created ticket |
| POST /api/complaints/text/progress | Submit text with SSE processing stages |
| POST /api/complaints/voice | Submit voice and return the created ticket |
| POST /api/complaints/voice/progress | Submit voice with SSE processing stages |
| GET /api/complaints/tickets/{ticket_number}/status?order_number=... | Customer ticket status lookup |
| POST /api/support/login | Authenticate a support worker |
| GET /api/support/me | Return the authenticated support identity |
| GET /api/support/tickets | List permitted tickets with status/pagination filters |
| GET /api/support/tickets/{ticket_number} | Load ticket, order items and event history |
| PATCH /api/support/tickets/{ticket_number} | Update ticket status or assignee |
| GET /api/support/workers | List active support assignment options |

The progress routes stream stages such as order verification, transcription (voice only), analysis and ticket creation. Status lookup requires both ticket number and order number.

### Data model

~~~text
orders 1 ── many order_items
orders 1 ── many tickets
support_users 1 ── many assigned tickets
tickets 1 ── many ticket_events
support_users 1 ── many ticket_events
~~~

| Table | Stores |
|---|---|
| orders | Unique order number, customer name/email, order status and order dates |
| order_items | Product, variant, quantity and unit price for an order |
| support_users | Support name/email, Argon2 password hash, role and active state |
| tickets | Ticket number, order reference, complaint/transcript, English text, summary, category, priority, status, review flag/reason, assignee and timestamps |
| ticket_events | Creation/status/assignment events, previous/new values, actor and timestamp |

Statuses: new, under_review, in_progress, waiting_for_customer, resolved, closed.  
Priorities: low, normal, high, urgent.  
Categories: delivery, damaged_item, wrong_item, size_or_variant, return_or_exchange, payment, other.  
Ticket number format: VCD-year-six-random-hex-characters.

Ticket records link to an order; order/customer/item details are read through database joins rather than copied as an immutable snapshot. Ticket and initial event are committed together. Support changes and corresponding events are also saved together.

### Frontend routes

| Route | Responsibility |
|---|---|
| / | Fictional apparel storefront |
| /help | Order lookup and text/voice complaint intake |
| /track | Ticket and order number status lookup |
| /support/login | Support-team login |
| /support | Authenticated support queue and ticket panel |

The FORME storefront identity is a placeholder. Product presentation and cart affordances are visual/local; checkout and payment are not implemented.

## Setup

### Requirements

- Python 3.12 or newer and [uv](https://docs.astral.sh/uv/)
- Node.js and npm
- A PostgreSQL database
- At least one LLM provider key for complaint analysis
- A Gladia key to test voice transcription
- Optional Langfuse keys for traces

### 1. Backend

Run from the project root:

~~~powershell
cd backend
uv sync --link-mode=copy
Copy-Item .env.example .env
~~~

Edit backend/.env and set a valid DATABASE_URL and a private SUPPORT_JWT_SECRET of at least 32 characters. Set support-worker names, unique emails and passwords. Add provider keys only when ready to send complaints to those external services. Voice processing also needs GLADIA_API_KEY. Langfuse values are optional.

Create the PostgreSQL database before starting the API. Run the API:

~~~powershell
uv run fastapi dev --port 8001
~~~

Open http://127.0.0.1:8001/docs for Swagger UI.

In another backend terminal, load the fictional orders and support accounts:

~~~powershell
uv run python -m database.seed
uv run python -m database.seed_support
~~~

The application startup creates missing tables, but it does not run seed scripts automatically and does not migrate an existing schema.

### 2. Frontend

In a second terminal:

~~~powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
~~~

Open http://localhost:3000. frontend/.env.local should point NEXT_PUBLIC_API_BASE_URL to the FastAPI API, normally http://127.0.0.1:8001. Never put LLM, Gladia, database or JWT secrets in the frontend environment.

Available frontend scripts: npm run dev, npm run build, npm run start and npm run lint.

## Deployment through GitHub and Vercel

The repository can be connected to Vercel as two projects:

1. Import the GitHub repository and set the frontend project Root Directory to frontend/.
2. Import the same repository again and set the backend project Root Directory to backend/. Vercel detects the FastAPI app from backend/main.py; backend/vercel.json caps the function at 300 seconds.
3. Create a Neon Free PostgreSQL project. Use its pooled connection string for the serverless backend and set it as DATABASE_URL in the backend Vercel project. The application expects the SQLAlchemy URL scheme postgresql+psycopg://.
4. Set NEXT_PUBLIC_API_BASE_URL in the frontend Vercel project to the backend deployment URL.
5. Set FRONTEND_ORIGINS in the backend Vercel project to the frontend deployment origin. Add the remaining backend settings/secrets in Vercel Environment Variables, never in GitHub.

Free-tier deployment limits are reflected in the app: audio uploads are limited to 4 MiB and complaint processing has a 270-second application timeout within Vercel Hobby's 300-second function limit. Neon Free can scale its database compute to zero after idle time, so the first database-backed request after a pause may be slower. Free-plan quotas and provider credits are limited and may change.

## Security and current limitations

- The included customer orders and support accounts are fictional.
- Order-number-only lookup is guessable and is not sufficient customer identity verification for real orders. Add account ownership verification or OTP and rate limiting before connecting a real store.
- Startup uses SQLModel create_all; Alembic migrations are not configured.
- PWA caching supports a basic shell/fallback only. Complaint submission and ticket status require an internet connection.
- Support JWT is currently held by the frontend in localStorage; review token/XSS protections before public production use.
- Provider fallback can increase response time. API keys, model availability, quotas and data-retention terms depend on external providers.
- Confirm Gladia audio retention/deletion behavior and provider data policies before processing real customer complaints.
- There is no durable background job or complaint idempotency key; a dropped connection during submission may need manual status lookup before retrying.

## Project documentation

- [Technical Requirements](docs/TRD.md)
- [Product Requirements](docs/PRD.md)
- [UI/UX Brief](docs/UI-UX-BRIEF.md)
- [Backend Schema](docs/BACKEND-SCHEMA.md)
- [High-Level Design](docs/HLD.md)
- [Low-Level Design](docs/LLD.md)
