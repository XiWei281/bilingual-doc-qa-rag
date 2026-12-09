"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { ACCESS_REQUIRED, saveAccessKey } from "@/lib/api";
import { strings } from "@/lib/strings";

/** Asks for the access code whenever the backend answers 401 (spec 6.2). */
export default function AccessGate() {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");

  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(ACCESS_REQUIRED, show);
    return () => window.removeEventListener(ACCESS_REQUIRED, show);
  }, []);

  return (
    <Dialog open={open}>
      <DialogContent showCloseButton={false}>
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            saveAccessKey(key.trim());
            window.location.reload();
          }}
        >
          <DialogHeader>
            <DialogTitle>{strings.access.title}</DialogTitle>
            <DialogDescription>{strings.access.description}</DialogDescription>
          </DialogHeader>
          <Input
            type="password"
            aria-label={strings.access.label}
            placeholder={strings.access.label}
            value={key}
            onChange={(e) => setKey(e.target.value)}
            autoFocus
          />
          <DialogFooter>
            <Button type="submit" disabled={!key.trim()}>
              {strings.access.submit}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
