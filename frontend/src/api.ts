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
  if (init.body instanceof FormData) {
    headers.delete("Content-Type");
  } else if (!headers.has("Content-Type") && init.body && typeof init.body === "string") {
    headers.set("Content-Type", "application/json");
  }
  return fetch(url, { ...init, headers });
}

/** Thông điệp thân thiện theo mã HTTP (tiếng Việt). */
function friendlyHttpStatus(status: number): string {
  switch (status) {
    case 400:
      return "Yêu cầu không hợp lệ (400).";
    case 401:
      return "Chưa xác thực hoặc API key sai (401).";
    case 403:
      return "Không có quyền truy cập (403).";
    case 404:
      return "Không tìm thấy tài nguyên hoặc không có đoạn phù hợp (404).";
    case 413:
      return "File quá lớn (413).";
    case 422:
      return "Dữ liệu gửi lên không đúng định dạng (422).";
    case 429:
      return "Quá nhiều yêu cầu — thử lại sau (429).";
    case 503:
      return "Dịch vụ tạm không sẵn sàng — kiểm tra GEMINI_API_KEY hoặc backend (503).";
    default:
      return `Lỗi HTTP ${status}`;
  }
}

/**
 * Đọc body lỗi: FastAPI thường trả `{"detail": "..."}` hoặc mảng validation.
 */
export async function getApiErrorMessage(r: Response): Promise<string> {
  const raw = await r.text();
  if (raw) {
    try {
      const j = JSON.parse(raw) as { detail?: unknown };
      if (typeof j.detail === "string") return j.detail;
      if (Array.isArray(j.detail)) {
        const parts = j.detail
          .map((x: { msg?: string; loc?: unknown }) => x.msg)
          .filter(Boolean);
        if (parts.length) return parts.join(" · ");
      }
      if (j.detail != null && typeof j.detail === "object") {
        const d = j.detail as Record<string, unknown>;
        if (typeof d.message === "string") return d.message;
      }
    } catch {
      return raw.slice(0, 500);
    }
    return raw.slice(0, 500);
  }
  return friendlyHttpStatus(r.status);
}

export async function parseJson<T>(r: Response): Promise<T> {
  if (!r.ok) {
    const msg = await getApiErrorMessage(r);
    throw new Error(msg);
  }
  return r.json() as Promise<T>;
}
