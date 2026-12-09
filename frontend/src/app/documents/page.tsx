"use client";

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import DocumentTable from "@/components/DocumentTable";
import UploadDropzone from "@/components/UploadDropzone";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { deleteDocument, listDocuments, type Document } from "@/lib/api";
import { format, strings } from "@/lib/strings";

const POLL_MS = 2000; // FR-DOC-5

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [deleting, setDeleting] = useState<Document | null>(null);

  const refresh = useCallback(async () => {
    try {
      setDocuments(await listDocuments());
    } catch {
      toast.error(strings.documents.loadFailed, { id: "documents-load" });
    }
  }, []);

  useEffect(() => {
    refresh(); // eslint-disable-line react-hooks/set-state-in-effect
  }, [refresh]);

  // Poll only while something is still processing.
  const processing = documents.some((d) => d.status === "processing");
  useEffect(() => {
    if (!processing) return;
    const timer = setInterval(refresh, POLL_MS);
    return () => clearInterval(timer);
  }, [processing, refresh]);

  async function confirmDelete() {
    if (!deleting) return;
    try {
      await deleteDocument(deleting.id);
      toast.success(format(strings.documents.deleted, { name: deleting.filename }));
    } catch {
      toast.error(strings.documents.deleteFailed);
    }
    setDeleting(null);
    refresh();
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8 md:px-6">
        <header>
          <h1 className="text-2xl font-semibold tracking-tight">{strings.documents.title}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{strings.documents.subtitle}</p>
        </header>
        <UploadDropzone onUploaded={refresh} />
        <DocumentTable documents={documents} onDelete={setDeleting} />
      </div>

      <AlertDialog open={deleting !== null} onOpenChange={(o) => !o && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {format(strings.documents.deleteTitle, { name: deleting?.filename ?? "" })}
            </AlertDialogTitle>
            <AlertDialogDescription>{strings.documents.deleteBody}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{strings.chat.cancel}</AlertDialogCancel>
            <AlertDialogAction
              onClick={confirmDelete}
              className="bg-destructive text-white hover:bg-destructive/90"
            >
              {strings.documents.deleteConfirm}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
