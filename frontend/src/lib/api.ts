// Backend client. The frontend calls FastAPI directly (spec section 6).
import { strings } from "@/lib/strings";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

// Optional shared access code (spec 6.2), kept in this browser once entered.
const ACCESS_KEY = "accessKey";
export const ACCESS_REQUIRED = "access-required";

export function accessHeaders(): Record<string, string> {
  const key = typeof window === "undefined" ? null : localStorage.getItem(ACCESS_KEY);
  return key ? { "X-Access-Key": key } : {};
}

export function saveAccessKey(key: string) {
  localStorage.setItem(ACCESS_KEY, key);
}

export type ApiError = { code: string; message: string };

export class ApiRequestError extends Error {
  constructor(
    public status: number,
    public error: ApiError,
  ) {
    super(error.message);
    if (status === 401) window.dispatchEvent(new Event(ACCESS_REQUIRED));
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      cache: "no-store",
      ...init,
      headers: { ...accessHeaders(), ...init?.headers },
    });
  } catch {
    throw new ApiRequestError(0, { code: "NETWORK", message: strings.errors.network });
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiRequestError(
      res.status,
      body?.error ?? { code: "HTTP_ERROR", message: res.statusText },
    );
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export type DocumentStatus = "processing" | "ready" | "failed";

export type Document = {
  id: string;
  filename: string;
  file_type: string;
  size_bytes: number;
  status: DocumentStatus;
  error: string | null;
  warning: string | null;
  progress: string | null;
  chunk_count: number;
  created_at: string;
};

export function listDocuments(): Promise<Document[]> {
  return request("/documents");
}

/** Upload one file per request so each file gets its own error message. */
export function uploadDocument(file: File): Promise<Document[]> {
  const form = new FormData();
  form.append("files", file);
  return request("/documents", { method: "POST", body: form });
}

export function deleteDocument(id: string): Promise<void> {
  return request(`/documents/${id}`, { method: "DELETE" });
}

export type Citation = {
  n: number;
  document_id: string;
  filename: string;
  page: number | null;
  sheet: string | null;
  ocr: boolean;
  snippet: string;
  score: number;
  document_deleted?: boolean;
};

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[] | null;
  created_at: string;
};

export type Conversation = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

export type ConversationDetail = Conversation & { messages: Message[] };

export function listConversations(): Promise<Conversation[]> {
  return request("/conversations");
}

export function createConversation(): Promise<Conversation> {
  return request("/conversations", { method: "POST" });
}

export function getConversation(id: string): Promise<ConversationDetail> {
  return request(`/conversations/${id}`);
}

export function renameConversation(id: string, title: string): Promise<Conversation> {
  return request(`/conversations/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
}

export function deleteConversation(id: string): Promise<void> {
  return request(`/conversations/${id}`, { method: "DELETE" });
}
