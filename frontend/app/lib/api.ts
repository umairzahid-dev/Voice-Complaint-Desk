const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8001").replace(/\/$/, "");
export function apiUrl(path: string) { return API_BASE + path; }
export async function apiRequest<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", "Bearer " + token);
  let response: Response;
  try { response = await fetch(apiUrl(path), { ...options, headers, cache: "no-store" }); }
  catch { throw new Error("We could not reach the help desk. Please try again shortly."); }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : "Request failed (" + response.status + "). Please try again.");
  return payload as T;
}
export type OrderLookup = { order_number:string; customer_name:string; order_status:string; items:{product_name:string;variant:string;quantity:number;unit_price:string|number}[] };
export type TicketReceipt = { ticket_number:string; status:string; summary:string; category:string; priority:string; needs_human_review:boolean; created_at:string; source:"text"|"voice" };
export type TicketRow = { ticket_number:string; order_number:string; customer_name:string; summary:string; category:string; priority:string; status:string; source:string; needs_human_review:boolean; created_at:string; assigned_to:number|null; assigned_name:string|null };
export type TicketDetail = TicketRow & { original_text:string; english_complaint:string; review_reason:string|null; updated_at:string; items:{product_name:string;variant:string;quantity:number;unit_price:string}[]; events:{event_type:string;old_value:string|null;new_value:string|null;actor_name:string|null;created_at:string}[] };
export type Worker = {id:number;display_name:string;role:"agent"|"supervisor"};


export async function streamRequest<T>(
  path: string,
  options: RequestInit,
  onStage: (stage: string) => void,
): Promise<T> {
  let response: Response;
  const headers = new Headers(options.headers);
  headers.set("Accept", "text/event-stream");
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  try {
    response = await fetch(apiUrl(path), { ...options, headers, cache: "no-store" });
  } catch {
    throw new Error("We could not reach the help desk. Please try again shortly.");
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(typeof payload.detail === "string" ? payload.detail : "Your complaint could not be sent.");
  }
  if (!response.body) throw new Error("The help desk did not return processing updates.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result: T | undefined;
  const consume = (frame: string) => {
    const data = frame.split(/\r?\n/).find((line) => line.startsWith("data: "));
    if (!data) return;
    const event = JSON.parse(data.slice(6)) as { type: string; stage?: string; message?: string; ticket?: T };
    if (event.type === "stage" && event.stage) onStage(event.stage);
    if (event.type === "error") throw new Error(event.message || "Your complaint could not be processed.");
    if (event.type === "result" && event.ticket) result = event.ticket;
  };
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const frames = buffer.split(/\r?\n\r?\n/);
    buffer = frames.pop() || "";
    for (const frame of frames) consume(frame);
    if (done) break;
  }
  if (buffer.trim()) consume(buffer);
  if (!result) throw new Error("The help desk closed the request before creating a ticket.");
  return result;
}
