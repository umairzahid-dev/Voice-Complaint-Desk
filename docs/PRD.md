# Product Requirements
## Product
Voice Complaint Desk turns text and Urdu/English voice complaints about an apparel order into a readable support ticket, reducing the need for staff to listen to each voice note. Human support remains responsible for handling and resolving complaints.

## Users
- Customer: has an order number; no account login in this version.
- Support agent: reviews queue and ticket context, assigns or changes status.
- Supervisor: role supported by backend; current seed accounts are agents.

## Journeys
Customer: storefront/Help → enter order number → see matched order snapshot → choose text or voice → submit → observe processing → receive ticket number, summary and status. Customer need not approve AI draft.
Status: enter ticket number and order number → view current status.
Support: Support login → permitted queue → open ticket → inspect order and complaint → update status/assignment → history records change.

## Requirements
Order lookup gates submission. Preserve original complaint and separate English representation. Produce summary/category/priority and human-review reason when uncertain or missing information exists. Never invent facts or promise refunds/resolution. Give customer ticket receipt/status without account creation. Keep support access separate. Use fictional sample data until authorized store integration.

## Ticket content
Ticket number, order number, customer snapshot, order items, source, original text/transcription, English complaint, summary, category, priority, status, human review fields, assignee, timestamps and event history. Some intermediate extracted values are not dedicated persisted fields.

## Success indicators
Reliable single ticket per successful submission; invalid order rejected before external AI; support staff can triage without replaying most notes; uncertainty visible; provider latency/failure observable; customer sees current status.

## Out of scope
Real checkout/payment, real store synchronization, customer accounts, automated refund/return decisions, offline submission.
