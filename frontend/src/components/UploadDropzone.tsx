"use client";

import { UploadIcon } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { ApiRequestError, uploadDocument } from "@/lib/api";
import { format, strings } from "@/lib/strings";
import { cn } from "@/lib/utils";

const ACCEPT = ".pdf,.txt,.md,.docx,.xlsx";
const MAX_UPLOAD_MB = 20; // matches the backend default MAX_UPLOAD_MB

export default function UploadDropzone({ onUploaded }: { onUploaded: () => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [current, setCurrent] = useState<string | null>(null);

  // One request per file, so each file gets its own error message.
  async function uploadAll(files: FileList | null) {
    if (!files?.length) return;
    for (const file of Array.from(files)) {
      setCurrent(file.name);
      try {
        await uploadDocument(file);
        toast.success(format(strings.documents.uploaded, { name: file.name }));
        onUploaded();
      } catch (err) {
        const message =
          err instanceof ApiRequestError ? err.error.message : strings.errors.network;
        toast.error(file.name, { description: message });
      }
    }
    setCurrent(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        uploadAll(e.dataTransfer.files);
      }}
      className={cn(
        "flex flex-col items-center gap-3 rounded-lg border border-dashed bg-card px-6 py-8 text-center transition-colors",
        dragging && "border-brand bg-brand-soft",
      )}
    >
      <UploadIcon className="size-5 text-muted-foreground" aria-hidden />
      {current ? (
        <p className="text-sm" aria-live="polite">
          {format(strings.documents.uploading, { name: current })}
        </p>
      ) : (
        <div className="flex flex-wrap items-center justify-center gap-x-2 gap-y-2 text-sm">
          <span className="hidden sm:inline">{strings.documents.dropzone}</span>
          <span className="hidden text-muted-foreground sm:inline">{strings.documents.dropzoneOr}</span>
          <Button size="sm" className="h-9" onClick={() => inputRef.current?.click()}>
            {strings.documents.choose}
          </Button>
        </div>
      )}
      <p className="text-xs text-muted-foreground">
        {format(strings.documents.dropzoneHint, { mb: MAX_UPLOAD_MB })}
      </p>
      <input
        ref={inputRef}
        type="file"
        multiple
        accept={ACCEPT}
        hidden
        onChange={(e) => uploadAll(e.target.files)}
      />
    </div>
  );
}
