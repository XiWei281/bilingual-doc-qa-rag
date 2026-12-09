"use client";

import { ArrowUpIcon, SquareIcon } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import MessageList, { type ChatMessage } from "@/components/MessageList";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { ApiRequestError, createConversation, getConversation } from "@/lib/api";
import { notifyConversationsChanged } from "@/lib/events";
import { citedSources, streamMessage } from "@/lib/sse";
import { format, strings } from "@/lib/strings";

const MAX_QUESTION = 2000;

export default function ChatWindow() {
  const router = useRouter();
  const conversationId = useSearchParams().get("c");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const createdHere = useRef<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Load the conversation from the URL, unless this window just created it.
  useEffect(() => {
    if (!conversationId) {
      abortRef.current?.abort();
      setMessages([]); // eslint-disable-line react-hooks/set-state-in-effect
      return;
    }
    if (conversationId === createdHere.current) return;
    let cancelled = false;
    getConversation(conversationId)
      .then((detail) => {
        if (cancelled) return;
        setMessages(
          detail.messages.map((m) => ({ ...m, citations: m.citations ?? [] })),
        );
      })
      .catch(() => {
        if (!cancelled) toast.error(strings.chat.loadFailed);
      });
    return () => {
      cancelled = true;
    };
  }, [conversationId]);

  // Follow the answer as it streams.
  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages]);

  function updateAnswer(id: string, change: (m: ChatMessage) => ChatMessage) {
    setMessages((all) => all.map((m) => (m.id === id ? change(m) : m)));
  }

  async function send() {
    const question = input.trim();
    if (!question || busy) return;
    if (question.length > MAX_QUESTION) {
      toast.error(format(strings.chat.tooLong, { max: MAX_QUESTION }));
      return;
    }
    setBusy(true);
    setInput("");

    let id = conversationId;
    try {
      if (!id) {
        id = (await createConversation()).id;
        createdHere.current = id;
        router.replace(`/?c=${id}`);
      }
    } catch {
      toast.error(strings.errors.network);
      setBusy(false);
      setInput(question);
      return;
    }

    const answerId = `answer-${Date.now()}`;
    setMessages((all) => [
      ...all,
      { id: `question-${Date.now()}`, role: "user", content: question, citations: [] },
      { id: answerId, role: "assistant", content: "", citations: [], sources: [], streaming: true },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await streamMessage(
        id,
        question,
        ({ event, data }) => {
          if (event === "sources") updateAnswer(answerId, (m) => ({ ...m, sources: data.sources }));
          else if (event === "token")
            updateAnswer(answerId, (m) => ({ ...m, content: m.content + data.text }));
          else if (event === "done")
            updateAnswer(answerId, (m) => ({ ...m, citations: data.citations }));
          else if (event === "error") updateAnswer(answerId, (m) => ({ ...m, error: data }));
        },
        controller.signal,
      );
    } catch (err) {
      if (controller.signal.aborted) {
        // Stopped by the user: the backend keeps the partial answer (FR-CHAT-8).
        updateAnswer(answerId, (m) => ({
          ...m,
          stopped: true,
          citations: citedSources(m.content, m.sources ?? []),
        }));
      } else {
        const error =
          err instanceof ApiRequestError
            ? err.error
            : { code: "NETWORK", message: strings.errors.network };
        updateAnswer(answerId, (m) => ({ ...m, error }));
      }
    } finally {
      updateAnswer(answerId, (m) => ({ ...m, streaming: false }));
      abortRef.current = null;
      setBusy(false);
      notifyConversationsChanged();
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-3xl px-4 py-8 md:px-6">
          {messages.length === 0 ? (
            <div className="pt-[12vh]">
              <h1 className="text-2xl font-semibold tracking-tight">{strings.chat.emptyTitle}</h1>
              <p className="mt-2 max-w-prose text-muted-foreground">{strings.chat.emptyBody}</p>
            </div>
          ) : (
            <MessageList messages={messages} />
          )}
        </div>
      </div>

      <div className="border-t bg-background">
        <form
          className="mx-auto flex w-full max-w-3xl items-end gap-2 px-4 py-3 md:px-6 md:py-4"
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
        >
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                send();
              }
            }}
            placeholder={strings.chat.placeholder}
            aria-label={strings.chat.placeholder}
            rows={1}
            className="max-h-48 min-h-11 resize-none py-2.5 text-base md:text-sm"
          />
          {busy ? (
            <Button
              type="button"
              size="icon"
              variant="outline"
              className="size-11 shrink-0"
              onClick={() => abortRef.current?.abort()}
              aria-label={strings.chat.stop}
            >
              <SquareIcon className="fill-current" />
            </Button>
          ) : (
            <Button
              type="submit"
              size="icon"
              className="size-11 shrink-0"
              disabled={!input.trim()}
              aria-label={strings.chat.send}
            >
              <ArrowUpIcon />
            </Button>
          )}
        </form>
      </div>
    </div>
  );
}
