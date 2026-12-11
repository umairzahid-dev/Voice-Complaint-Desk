# Voice Complaint Desk — Frontend

A custom Next.js App Router frontend for a fictional apparel storefront, customer complaint intake, ticket receipts and status lookup, and the support team's queue. The storefront brand name **FORME** is a temporary placeholder and can be replaced after the visual identity is finalized.

## Local development

From this folder:

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. `npm run dev` starts the Next.js development server. `npm run build` creates the Vercel production build, and `npm run start` serves a production build locally.

Set `NEXT_PUBLIC_API_BASE_URL` in `.env.local` to the FastAPI backend URL. Local default: `http://127.0.0.1:8001`. This is a public endpoint URL only. Never put provider keys, database credentials, or other backend secrets in this frontend project.

## Vercel deployment

Import this repository in Vercel and set the project Root Directory to `frontend`. Vercel detects Next.js automatically. Add `NEXT_PUBLIC_API_BASE_URL` to the Preview and Production environments using the deployed HTTPS FastAPI URL, then deploy. Add the Vercel site origin to the backend `FRONTEND_ORIGINS` setting so FastAPI CORS permits the browser requests.

The frontend is configured for Vercel. Live end-to-end complaint processing requires the FastAPI backend to be deployed and reachable over HTTPS.

## Current API integration

- Order lookup: `GET /api/orders/{order_number}/lookup`
- Text complaint with live processing stages: `POST /api/complaints/text/progress`
- Voice complaint with live processing stages: `POST /api/complaints/voice/progress`
- Customer status lookup: `GET /api/complaints/tickets/{ticket_number}/status?order_number=...`
- Support login: `POST /api/support/login`
- Support queue, ticket details, worker list, and ticket updates use the authenticated `/api/support` routes.
- After processing, the customer sees the created ticket number, current status, summary, category, and priority directly on the complaint page. The same ticket is available in the authenticated support queue. Customers can reopen the simple status page from their receipt link and verify with their order number.

The complaint submission UI makes an AI/transcription request only when the customer presses **Send complaint**. No provider calls are made by browsing the storefront, viewing the help form, or looking up an order.

## PWA

The app includes a web manifest, app icon, service worker, install prompt support, responsive layouts, and an offline storefront shell. Complaint submission, processing updates, and ticket status lookup require an internet connection.
