import type { ApiErrorBody, JobEvent } from "./types";

const KEY = "h1explorer-token";

/** The server prints a URL with ?token=...; keep it for the tab and strip it from the address bar. */
export function getToken(): string {
  const url = new URL(window.location.href);
  const t = url.searchParams.get("token");
  if (t) {
    sessionStorage.setItem(KEY, t);
    url.searchParams.delete("token");
    window.history.replaceState({}, "", url.toString());
  }
  return sessionStorage.getItem(KEY) ?? "";
}

export class ApiFailure extends Error {
  constructor(public body: ApiErrorBody, public status: number) { super(body.message); }
}

export async function api<T>(method: string, path: string, body?: unknown, token = getToken()): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: { "X-HI-Token": token, ...(body !== undefined ? { "Content-Type": "application/json" } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const b: ApiErrorBody = data && data.error_code ? data : { error_code: `HTTP_${res.status}`, message: res.statusText, detail: null, step: null, target: null };
    throw new ApiFailure(b, res.status);
  }
  return data as T;
}

export const get = <T,>(p: string) => api<T>("GET", p);
export const post = <T,>(p: string, b?: unknown) => api<T>("POST", p, b ?? {});
export const patch = <T,>(p: string, b: unknown) => api<T>("PATCH", p, b);

/** Waits for a job's end and returns its result; progress is shown from the event stream. */
export async function finish<R>(job: JobEvent, seen?: (j: JobEvent) => void): Promise<R> {
  for (;;) {
    const j = await get<JobEvent>(`/jobs/${job.id}`);
    seen?.(j);
    if (j.state === "done") return j.result as R;
    if (j.state === "error") throw new ApiFailure({ error_code: "JOB_FAILED", message: j.error?.message ?? "the job failed", detail: j.error?.detail ?? null, step: j.step, target: null }, 500);
    if (j.state === "cancelled") throw new ApiFailure({ error_code: "CANCELLED", message: "Cancelled", detail: null, step: j.step, target: null }, 409);
    await new Promise((r) => setTimeout(r, 300));
  }
}

/** Binary GET (waterfall): returns the bytes and the response headers. */
export async function getBuffer(path: string): Promise<{ buf: ArrayBuffer; headers: Headers }> {
  const res = await fetch(`/api${path}`, { headers: { "X-HI-Token": getToken() } });
  if (!res.ok) {
    const text = await res.text();
    const data = text ? JSON.parse(text) : null;
    throw new ApiFailure(data && data.error_code ? data : { error_code: `HTTP_${res.status}`, message: res.statusText, detail: null, step: null, target: null }, res.status);
  }
  return { buf: await res.arrayBuffer(), headers: res.headers };
}

/** Server-Sent Events over fetch (EventSource cannot send the X-HI-Token header). Returns a stop function. */
export function streamJobEvents(onEvent: (ev: JobEvent) => void, token = getToken()): () => void {
  const ctl = new AbortController();
  (async () => {
    try {
      const res = await fetch("/api/events", { headers: { "X-HI-Token": token }, signal: ctl.signal });
      const reader = res.body!.getReader();
      const dec = new TextDecoder();
      let buf = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        let i: number;
        while ((i = buf.indexOf("\n\n")) >= 0) {
          const frame = buf.slice(0, i); buf = buf.slice(i + 2);
          const line = frame.split("\n").find((l) => l.startsWith("data: "));
          if (line) onEvent(JSON.parse(line.slice(6)) as JobEvent);
        }
      }
    } catch { /* aborted or server stopped */ }
  })();
  return () => ctl.abort();
}
