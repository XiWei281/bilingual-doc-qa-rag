"use client";

import { Badge } from "@/components/ui/badge";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import type { Citation } from "@/lib/api";
import { format, strings } from "@/lib/strings";
import { cn } from "@/lib/utils";

export function citationLocation(c: Citation): string | null {
  if (c.page !== null) return format(strings.chat.page, { page: c.page });
  if (c.sheet !== null) return format(strings.chat.sheet, { sheet: c.sheet });
  return null;
}

type Props = {
  citation: Citation;
  /** "marker": the inline [n]; "chip": an entry in the source list under the answer. */
  variant?: "marker" | "chip";
};

export default function CitationPopover({ citation: c, variant = "marker" }: Props) {
  const location = citationLocation(c);
  return (
    <Popover>
      <PopoverTrigger asChild>
        {variant === "marker" ? (
          <button
            type="button"
            aria-label={`${strings.chat.sources} ${c.n}: ${c.filename}`}
            className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded bg-brand-soft px-1 align-text-top text-[11px] font-semibold text-brand tabular-nums transition-colors hover:bg-brand hover:text-brand-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          >
            {c.n}
          </button>
        ) : (
          <button
            type="button"
            className={cn(
              "inline-flex h-8 max-w-full items-center gap-1.5 rounded-md border bg-card px-2 text-xs transition-colors hover:border-brand/40 hover:bg-brand-soft focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
              c.document_deleted && "text-muted-foreground",
            )}
          >
            <span className="font-semibold text-brand tabular-nums">{c.n}</span>
            <span className="truncate">{c.filename}</span>
            {location && <span className="shrink-0 text-muted-foreground">· {location}</span>}
          </button>
        )}
      </PopoverTrigger>
      <PopoverContent className="w-[min(24rem,calc(100vw-2rem))] p-0" align="start">
        <div className="flex flex-wrap items-center gap-1.5 border-b px-3 py-2.5">
          <span className="text-xs font-semibold text-brand tabular-nums">[{c.n}]</span>
          <span className="min-w-0 truncate text-sm font-medium">{c.filename}</span>
          {location && <span className="text-xs text-muted-foreground">{location}</span>}
          {c.ocr && <Badge variant="secondary">{strings.chat.ocr}</Badge>}
          {c.document_deleted && <Badge variant="outline">{strings.chat.deletedDoc}</Badge>}
        </div>
        <p className="max-h-64 overflow-y-auto px-3 py-2.5 text-sm leading-relaxed whitespace-pre-wrap">
          {c.snippet}
        </p>
      </PopoverContent>
    </Popover>
  );
}
