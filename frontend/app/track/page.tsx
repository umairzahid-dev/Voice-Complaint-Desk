"use client";
import Link from "next/link";
import { Suspense, useState, type FormEvent } from "react";
import { useSearchParams } from "next/navigation";
import { apiRequest } from "../lib/api";

type TicketStatus = {
  ticket_number: string;
  order_number: string;
  status: string;
  summary: string;
  category: string;
  priority: string;
  created_at: string;
  updated_at: string;
  events: { event_type: string; new_value: string | null; created_at: string }[];
};

const statusLabels: Record<string, string> = {
  new: "Received",
  under_review: "Under review",
  in_progress: "In progress",
  waiting_for_customer: "Waiting for you",
  resolved: "Resolved",
  closed: "Closed",
};
const statusDescriptions: Record<string, string> = {
  new: "Your complaint is in our support queue.",
  under_review: "A support specialist is reviewing your request.",
  in_progress: "Our team is working on a resolution.",
  waiting_for_customer: "We need a little more information from you.",
  resolved: "Our team marked your issue as resolved.",
  closed: "This ticket has been closed.",
};
const stages = ["new", "under_review", "in_progress", "waiting_for_customer", "resolved", "closed"];
const dateLabel = (value: string) => new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

function TicketStatusPage() {
  const params = useSearchParams();
  const [ticket, setTicket] = useState(params.get("ticket") || "");
  const [order, setOrder] = useState("");
  const [result, setResult] = useState<TicketStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function lookup(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setResult(await apiRequest<TicketStatus>(
        "/api/complaints/tickets/" + encodeURIComponent(ticket.trim()) + "/status?order_number=" + encodeURIComponent(order.trim()),
      ));
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : "We couldn't find that ticket.");
    } finally {
      setBusy(false);
    }
  }

  const current = Math.max(0, stages.indexOf(result?.status || "new"));
  return (
    <main className="track-page">
      <div className="announcement">CUSTOMER CARE · SUPPORT DESK<span className="announcement-right">FORME®</span></div>
      <header className="sub-header">
        <Link href="/" className="wordmark">FORME<span>®</span></Link>
        <Link href="/help" className="back-link">← Customer care</Link>
      </header>
      <section className="track-card">
        <p className="eyebrow">CUSTOMER CARE / TICKET STATUS</p>
        <h1>Where things<br />stand.</h1>
        <p className="track-intro">Enter the ticket and order numbers to see the latest update from our support team.</p>
        <form onSubmit={lookup} className="track-form">
          <label>Ticket number<input value={ticket} onChange={e => setTicket(e.target.value)} placeholder="e.g. VCD-2026-A1B2C3" required /></label>
          <label>Order number<input value={order} onChange={e => setOrder(e.target.value)} placeholder="e.g. VCD-ORD-1004" required /></label>
          <button className="button button-dark full-width" disabled={busy}>{busy ? "Checking…" : "Track complaint →"}</button>
          {error && <p className="form-error" role="alert">{error}</p>}
        </form>
        {result && <div className="tracking-result" aria-live="polite">
          <div className="track-result-head">
            <span className="ticket-label">TICKET {result.ticket_number}</span>
            <span className="status-pill">{statusLabels[result.status] || result.status.replaceAll("_", " ")}</span>
          </div>
          <div className="track-current-status">
            <p className="eyebrow">CURRENT STATUS</p>
            <h2>{statusLabels[result.status] || result.status.replaceAll("_", " ")}</h2>
            <p>{result.summary}</p>
            <span>Updated {dateLabel(result.updated_at)}</span>
          </div>
          <div className="track-result-meta">
            <div><span>ORDER</span><strong>{result.order_number}</strong></div>
            <div><span>COMPLAINT</span><strong>{result.category.replaceAll("_", " ")}</strong></div>
            <div><span>PRIORITY</span><strong>{result.priority}</strong></div>
          </div>
          <div className="timeline-heading"><p className="eyebrow">YOUR COMPLAINT JOURNEY</p><span>Updates from our team</span></div>
          <div className="status-timeline">
            {stages.map((stage, index) => {
              const event = result.events.find(item => item.new_value === stage);
              const stateClass = index < current ? "done" : index === current ? "current" : "pending";
              return <div className={`timeline-step ${stateClass}`} key={stage}>
                <span className="timeline-dot">{index < current ? "✓" : index + 1}</span>
                <div>
                  <strong>{statusLabels[stage]}</strong>
                  <small>{statusDescriptions[stage]}</small>
                  {event && <time>{dateLabel(event.created_at)}</time>}
                </div>
              </div>;
            })}
          </div>
        </div>}
      </section>
      <footer className="simple-footer"><span>FORME CUSTOMER CARE</span><Link href="/help">Submit a complaint →</Link><span>© 2026 FORME STUDIO</span></footer>
    </main>
  );
}

export default function TrackPage() {
  return <Suspense fallback={<main className="track-page">Loading ticket status…</main>}><TicketStatusPage /></Suspense>;
}
