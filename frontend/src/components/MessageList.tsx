"use client";

import Link from "next/link";
import { Fragment } from "react";
import CitationPopover from "@/components/CitationPopover";
import { Button } from "@/components/ui/button";
import type { Citation } from "@/lib/api";
import { strings } from "@/lib/strings";
import { cn } from "@/lib/utils";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  /** Sources the answer may cite: from the "sources" event while streaming. */
  sources?: Citation[];
  /** Sources actually cited (FR-CITE-4). */
  citations: Citation[];
  streaming?: boolean;
  stopped?: boolean;
  error?: { code: string; message: string };
};

/** Turn "[n]" into clickable markers; unknown numbers are dropped (FR-CITE-4). */
function AnswerText({ text, sources }: { text: string; sources: Citation[] }) {
  const byN = new Map(sources.map((s) => [s.n, s]));
  const parts = text.split(/(\[\d+\])/g);
  return (
    <>
      {parts.map((part, i) => {
        const match = /^\[(\d+)\]$/.exec(part);
        if (!match) return <Fragment key={i}>{part}</Fragment>;
        const citation = byN.get(Number(match[1]));
        return citation ? <CitationPopover key={i} citation={citation} /> : null;
      })}
    </>
  );
}

export default function MessageList({ messages }: { messages: ChatMessage[] }) {
  return (
    <ol className="flex flex-col gap-8">
      {messages.map((m) =>
        m.role === "user" ? (
          <li key={m.id} className="flex justify-end">
            <p className="max-w-[85%] rounded-lg bg-secondary px-4 py-2.5 leading-relaxed whitespace-pre-wrap">
              <span className="sr-only">{strings.chat.you}: </span>
              {m.content}
            </p>
          </li>
        ) : (
          <li key={m.id} className="flex flex-col gap-3">
            {m.content && (
              <div
                className={cn(
                  "leading-relaxed whitespace-pre-wrap",
                  m.streaming && "after:ml-0.5 after:inline-block after:h-4 after:w-1.5 after:translate-y-0.5 after:animate-pulse after:bg-foreground/60",
                )}
              >
                <AnswerText text={m.content} sources={m.sources ?? m.citations} />
              </div>
            )}
            {m.streaming && !m.content && (
              <div className="flex gap-1" aria-hidden>
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    className="size-1.5 animate-pulse rounded-full bg-muted-foreground"
                    style={{ animationDelay: `${i * 150}ms` }}
                  />
                ))}
              </div>
            )}
            {m.stopped && <p className="text-xs text-muted-foreground">{strings.chat.stopped}</p>}
            {m.error && (
              <div role="alert" className="flex flex-wrap items-center gap-3">
                <p className="text-sm text-destructive">{m.error.message}</p>
                {m.error.code === "NO_DOCUMENTS" && (
                  <Button asChild size="sm" variant="outline">
                    <Link href="/documents">{strings.chat.goToDocuments}</Link>
                  </Button>
                )}
              </div>
            )}
            {m.citations.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <p className="text-xs font-medium text-muted-foreground">{strings.chat.sources}</p>
                <div className="flex flex-wrap gap-1.5">
                  {m.citations.map((c) => (
                    <CitationPopover key={c.n} citation={c} variant="chip" />
                  ))}
                </div>
              </div>
            )}
          </li>
        ),
      )}
    </ol>
  );
}
