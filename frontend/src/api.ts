/** Gọi FastAPI — dev dùng proxy Vite (`/api/...`), production dùng `VITE_API_BASE`. */

const STORAGE_KEY = "rag_api_key";

export function getApiBase(): string {
  const v = import.meta.env.VITE_API_BASE;
  if (v != null && String(v).trim() !== "") {
    return String(v).replace(/\/$/, "");
  }
  return "";
}

export function getStoredApiKey(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredApiKey(key: string | null): void {
  try {
    if (key === null || key === "") localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, key);
  } catch {
    /* ignore */
  }
}

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const base = getApiBase();
  const url = path.startsWith("http") ? path : `${base || ""}${path}`;
  const headers = new Headers(init.headers);
  const k = getStoredApiKey();
  if (k) headers.set("X-API-Key", k);
  // FormData: không set Content-Type — trình duyệt tự thêm boundary multipart
  if (init.body instanceof FormData) {
    headers.delete("Content-Type");
  } else if (!headers.has("Content-Type") && init.body && typeof init.body === "string") {
    headers.set("Content-Type", "application/json");
  }
  return fetch(url, { ...init, headers });
}

export async function parseJson<T>(r: Response): Promise<T> {
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}
