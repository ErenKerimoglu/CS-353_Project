// API client (Part A). All paths are relative to /api.
//
//   import { api } from "../../api/client";
//   const data = await api.get("/search", { origin_city: "Ankara", date: "2026-12-25" });
//   const created = await api.post("/bookings", body);
//
// Resolves with the JSON body (null for 204). Rejects with an ApiErrorObj:
//   { status: 409, code: "SEAT_TAKEN", message: "This seat has just been taken...", hint: null }

export class ApiErrorObj extends Error {
  constructor(status, code, message, hint = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.hint = hint;
  }
}

function buildQuery(params) {
  if (!params) return "";
  const usp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === null || v === undefined || v === "") continue;
    usp.append(k, Array.isArray(v) ? v.join(",") : String(v));
  }
  const s = usp.toString();
  return s ? `?${s}` : "";
}

async function request(method, path, { params, body } = {}) {
  let res;
  try {
    res = await fetch(`/api${path}${buildQuery(params)}`, {
      method,
      credentials: "same-origin",
      headers: body !== undefined ? { "Content-Type": "application/json" } : {},
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiErrorObj(0, "NETWORK", "Cannot reach the server. Is the back end running?");
  }
  if (res.status === 204) return null;
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* not JSON */
  }
  if (!res.ok) {
    const e = data?.error ?? {};
    throw new ApiErrorObj(res.status, e.code ?? "HTTP_ERROR", e.message ?? `Request failed (${res.status})`, e.hint ?? null);
  }
  return data;
}

export const api = {
  get: (path, params) => request("GET", path, { params }),
  post: (path, body = {}) => request("POST", path, { body }),
  put: (path, body = {}) => request("PUT", path, { body }),
  patch: (path, body = {}) => request("PATCH", path, { body }),
  del: (path, params) => request("DELETE", path, { params }),
};
