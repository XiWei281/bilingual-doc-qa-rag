"use client";

import { MenuIcon } from "lucide-react";
import { usePathname, useSearchParams } from "next/navigation";
import { useState } from "react";
import AccessGate from "@/components/AccessGate";
import ConversationSidebar from "@/components/ConversationSidebar";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { strings } from "@/lib/strings";

export default function AppShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const searchParams = useSearchParams();
  // Close the phone menu on navigation (state adjusted during render, no effect needed).
  const location = `${pathname}?${searchParams}`;
  const [lastLocation, setLastLocation] = useState(location);
  if (location !== lastLocation) {
    setLastLocation(location);
    setOpen(false);
  }

  return (
    <div className="flex h-dvh">
      <AccessGate />
      <aside className="hidden w-72 shrink-0 border-r bg-muted/40 md:flex">
        <ConversationSidebar />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center gap-2 border-b px-3 md:hidden">
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon" className="size-11" aria-label={strings.nav.openMenu}>
                <MenuIcon />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-80 p-0">
              <SheetTitle className="sr-only">{strings.appName}</SheetTitle>
              <ConversationSidebar />
            </SheetContent>
          </Sheet>
          <span className="font-semibold">{strings.appName}</span>
        </header>
        <main className="min-h-0 flex-1">{children}</main>
      </div>
    </div>
  );
}
