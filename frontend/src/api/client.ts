import type { ApiErrorBody } from "./types";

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
