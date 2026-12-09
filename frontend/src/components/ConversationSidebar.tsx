"use client";

import { FileTextIcon, MessageSquareIcon, MoreHorizontalIcon, PlusIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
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
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import {
  type Conversation,
  deleteConversation,
  listConversations,
  renameConversation,
} from "@/lib/api";
import { notifyConversationsChanged, onConversationsChanged } from "@/lib/events";
import { strings } from "@/lib/strings";
import { cn } from "@/lib/utils";

const navLinks = [
  { href: "/", label: strings.nav.chat, icon: MessageSquareIcon },
  { href: "/documents", label: strings.nav.documents, icon: FileTextIcon },
];

export default function ConversationSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeId = pathname === "/" ? searchParams.get("c") : null;
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [renaming, setRenaming] = useState<Conversation | null>(null);
  const [deleting, setDeleting] = useState<Conversation | null>(null);

  const refresh = useCallback(() => {
    listConversations()
      .then(setConversations)
      .catch(() => setConversations([]));
  }, []);

  useEffect(() => {
    refresh();
    return onConversationsChanged(refresh);
  }, [refresh]);

  async function saveTitle(title: string) {
    if (!renaming || !title.trim()) return;
    try {
      await renameConversation(renaming.id, title.trim());
      notifyConversationsChanged();
      setRenaming(null);
    } catch {
      toast.error(strings.errors.generic);
    }
  }

  async function confirmDelete() {
    if (!deleting) return;
    try {
      await deleteConversation(deleting.id);
      if (deleting.id === activeId) router.push("/");
      notifyConversationsChanged();
    } catch {
      toast.error(strings.errors.generic);
    }
    setDeleting(null);
  }

  return (
    <div className="flex h-full w-full flex-col">
      <div className="px-4 pt-5 pb-3">
        <p className="font-semibold tracking-tight">{strings.appName}</p>
      </div>

      <nav className="flex flex-col gap-0.5 px-2">
        {navLinks.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={cn(
              "flex h-10 items-center gap-2.5 rounded-md px-3 text-sm text-muted-foreground transition-colors hover:bg-accent hover:text-foreground",
              pathname === href && "bg-accent font-medium text-foreground",
            )}
          >
            <Icon className="size-4" />
            {label}
          </Link>
        ))}
      </nav>

      <div className="px-2 pt-4 pb-2">
        <Button asChild variant="outline" className="h-10 w-full justify-start gap-2">
          <Link href="/">
            <PlusIcon />
            {strings.chat.newConversation}
          </Link>
        </Button>
      </div>

      <p className="px-4 pt-3 pb-1 text-xs font-medium text-muted-foreground">
        {strings.chat.history}
      </p>
      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
        {conversations.length === 0 ? (
          <p className="px-2 py-2 text-sm text-muted-foreground">
            {strings.chat.noConversations}
          </p>
        ) : (
          <ul className="flex flex-col gap-0.5">
            {conversations.map((c) => (
              <li key={c.id} className="group relative">
                <Link
                  href={`/?c=${c.id}`}
                  className={cn(
                    "block truncate rounded-md py-2.5 pr-10 pl-3 text-sm transition-colors hover:bg-accent",
                    c.id === activeId && "bg-brand-soft font-medium text-foreground hover:bg-brand-soft",
                  )}
                >
                  {c.title}
                </Link>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={strings.chat.actions}
                      className="absolute top-1/2 right-1 size-8 -translate-y-1/2 opacity-100 md:opacity-0 md:group-hover:opacity-100 md:focus-visible:opacity-100 md:data-[state=open]:opacity-100"
                    >
                      <MoreHorizontalIcon />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem onSelect={() => setRenaming(c)}>
                      {strings.chat.rename}
                    </DropdownMenuItem>
                    <DropdownMenuItem variant="destructive" onSelect={() => setDeleting(c)}>
                      {strings.chat.delete}
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </li>
            ))}
          </ul>
        )}
      </div>

      <Dialog open={renaming !== null} onOpenChange={(o) => !o && setRenaming(null)}>
        <DialogContent>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              saveTitle(String(new FormData(e.currentTarget).get("title") ?? ""));
            }}
            className="grid gap-4"
          >
            <DialogHeader>
              <DialogTitle>{strings.chat.renameTitle}</DialogTitle>
            </DialogHeader>
            <Input
              name="title"
              defaultValue={renaming?.title}
              maxLength={200}
              aria-label={strings.chat.renameTitle}
              autoFocus
            />
            <DialogFooter>
              <DialogClose asChild>
                <Button type="button" variant="outline">
                  {strings.chat.cancel}
                </Button>
              </DialogClose>
              <Button type="submit">{strings.chat.renameSave}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <AlertDialog open={deleting !== null} onOpenChange={(o) => !o && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{strings.chat.deleteTitle}</AlertDialogTitle>
            <AlertDialogDescription>{strings.chat.deleteBody}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{strings.chat.cancel}</AlertDialogCancel>
            <AlertDialogAction
              onClick={confirmDelete}
              className="bg-destructive text-white hover:bg-destructive/90"
            >
              {strings.chat.deleteConfirm}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
