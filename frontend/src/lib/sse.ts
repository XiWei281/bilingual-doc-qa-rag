// POST + Server-Sent Events. EventSource only does GET, so read the fetch body (spec 8).
import { API_URL, ApiRequestError, accessHeaders, type Citation } from "@/lib/api";
import { strings } from "@/lib/strings";

export type ChatEvent =
  | { event: "sources"; data: { sources: Citation[] } }
  | { event: "token"; data: { text: string } }
  | { event: "done"; data: { message_id: string; citations: Citation[] } }
  | { event: "error"; data: { code: string; message: string } };

export async function streamMessage(
  conversationId: string,
  content: string,
  onEvent: (e: ChatEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API_URL}/conversations/${conversationId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...accessHeaders() },
    body: JSON.stringify({ content }),
    signal,
  });
  if (!res.ok || !res.body) {
    const body = await res.json().catch(() => null);
    throw new ApiRequestError(
      res.status,
      body?.error ?? { code: "HTTP_ERROR", message: strings.errors.generic },
    );
  }

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      let event = "";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7);
        else if (line.startsWith("data: ")) data += line.slice(6);
      }
      if (event && data) onEvent({ event, data: JSON.parse(data) } as ChatEvent);
    }
  }
}

/** Same rule as the backend (FR-CITE-4): keep sources whose [n] appears in the text. */
export function citedSources(text: string, sources: Citation[]): Citation[] {
  const used = new Set([...text.matchAll(/\[(\d+)\]/g)].map((m) => Number(m[1])));
  return sources.filter((s) => used.has(s.n));
}
