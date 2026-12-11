# Backend Schema
## Storage
PostgreSQL through SQLModel/SQLAlchemy and psycopg. Application startup calls SQLModel metadata create_all; it creates missing tables, but does not modify existing schema. Alembic is not currently used.

## Relationships
~~~text
orders 1—* order_items
orders 1—* tickets
support_users 1—* tickets (nullable assignee)
tickets 1—* ticket_events
support_users 1—* ticket_events (nullable actor/system)
~~~

## Tables
### orders
Integer primary key; unique normalized order number; customer name/email snapshot, order status/date and timestamps. Seed examples use VCD-ORD-1001 through VCD-ORD-1006.
### order_items
Integer key; order foreign key; product name, variant, quantity and unit price.
### support_users
Integer key; display name, unique email, Argon2 password hash, role (agent/supervisor) and active state. Two fictional accounts are configured/seeded; plaintext password is not stored.
### tickets
Integer key; unique public ticket number formatted VCD-year-six-hex; order foreign key; nullable assignee; original text/transcription, English complaint, summary, category, priority, source, status, review flag/reason, created/updated timestamps.
### ticket_events
Integer key; ticket foreign key; nullable support actor; event type, old/new values and timestamp. Records creation and assignment/status changes.
Intermediate extraction values such as affected item, requested resolution and missing information are not all stored as dedicated ticket fields.

## Enumerations
Status: new, under_review, in_progress, waiting_for_customer, resolved, closed.
Priority: low, normal, high, urgent.
Category: delivery, damaged_item, wrong_item, size_or_variant, return_or_exchange, payment, other.
Source: text, voice.

## Invariants
Complaint flow resolves order first; voice validates order/type/size before Gladia. Ticket and created event share a transaction. Public status lookup requires matching ticket and order number. Ticket changes use row locking and add history. Agents see unassigned and their own tickets; agents can self-assign. Role scope is enforced in support services.

## Inputs
Text order number is 4–40 characters and complaint text 5–5000; order number is trimmed/uppercased and blank text rejected. Voice is multipart with supported audio MIME types (WebM, Ogg, WAV, MPEG, MP4, M4A variants) and maximum 20 MB.

## API summary
GET /api/orders/{order_number}/lookup; POST /api/complaints/text and /voice; corresponding /progress routes stream SSE; GET /api/complaints/tickets/{ticket_number}/status?order_number=...; support login/me; support ticket queue/detail/PATCH; workers listing. Exact response fields live in backend schemas.

## Seed
Six fictional orders, two support accounts. Seeded data and order-number lookup are not production identity verification.
