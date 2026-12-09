"use client";

import { Loader2Icon, Trash2Icon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { Document } from "@/lib/api";
import { formatBytes, formatDate } from "@/lib/format";
import { strings } from "@/lib/strings";
import { cn } from "@/lib/utils";

const statusStyle: Record<Document["status"], string> = {
  processing: "border-transparent bg-secondary text-secondary-foreground",
  ready: "border-transparent bg-success/12 text-success",
  failed: "border-transparent bg-destructive/10 text-destructive",
};

function Status({ doc }: { doc: Document }) {
  return (
    <div className="flex flex-col items-start gap-1">
      <Badge className={cn("gap-1", statusStyle[doc.status])}>
        {doc.status === "processing" && <Loader2Icon className="animate-spin" />}
        {strings.documents.status[doc.status]}
      </Badge>
      {doc.status === "processing" && doc.progress && (
        <span className="text-xs text-muted-foreground">{doc.progress}</span>
      )}
      {doc.status === "failed" && doc.error && (
        <span className="text-xs text-destructive">{doc.error}</span>
      )}
      {doc.warning && <span className="text-xs text-warning">{doc.warning}</span>}
    </div>
  );
}

type Props = { documents: Document[]; onDelete: (doc: Document) => void };

export default function DocumentTable({ documents, onDelete }: Props) {
  if (documents.length === 0) {
    return <p className="py-10 text-center text-sm text-muted-foreground">{strings.documents.empty}</p>;
  }
  const c = strings.documents.columns;
  return (
    <div className="overflow-hidden rounded-lg border bg-card">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="pl-4">{c.name}</TableHead>
            <TableHead className="hidden sm:table-cell">{c.size}</TableHead>
            <TableHead className="hidden md:table-cell">{c.chunks}</TableHead>
            <TableHead>{c.status}</TableHead>
            <TableHead className="hidden lg:table-cell">{c.uploadedAt}</TableHead>
            <TableHead className="w-12 pr-4">
              <span className="sr-only">{c.actions}</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {documents.map((doc) => (
            <TableRow key={doc.id}>
              <TableCell className="max-w-0 pl-4 sm:max-w-none">
                <div className="flex min-w-0 items-center gap-2">
                  <span className="hidden shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground uppercase sm:inline">
                    {doc.file_type}
                  </span>
                  <span className="truncate font-medium" title={doc.filename}>
                    {doc.filename}
                  </span>
                </div>
              </TableCell>
              <TableCell className="hidden text-muted-foreground tabular-nums sm:table-cell">
                {formatBytes(doc.size_bytes)}
              </TableCell>
              <TableCell className="hidden text-muted-foreground tabular-nums md:table-cell">
                {doc.chunk_count}
              </TableCell>
              <TableCell className="whitespace-normal">
                <Status doc={doc} />
              </TableCell>
              <TableCell className="hidden text-muted-foreground lg:table-cell">
                {formatDate(doc.created_at)}
              </TableCell>
              <TableCell className="pr-4 text-right">
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-10 text-muted-foreground hover:text-destructive"
                  onClick={() => onDelete(doc)}
                  aria-label={`${strings.documents.delete}: ${doc.filename}`}
                >
                  <Trash2Icon />
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
