// Backend client. The frontend calls FastAPI directly (spec section 6).
export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

export type ApiError = { code: string; message: string };

export class ApiRequestError extends Error {
  constructor(
    public status: number,
    public error: ApiError,
  ) {
    super(error.message);
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiRequestError(
      res.status,
      body?.error ?? { code: "HTTP_ERROR", message: res.statusText },
    );
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export function getHealth(): Promise<{ status: string }> {
  return request("/health", { cache: "no-store" });
}
