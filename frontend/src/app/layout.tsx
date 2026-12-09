import type { Metadata } from "next";
import { Be_Vietnam_Pro } from "next/font/google";
import { Suspense } from "react";
import AppShell from "@/components/AppShell";
import { Toaster } from "@/components/ui/sonner";
import { strings } from "@/lib/strings";
import "./globals.css";

// Vietnamese diacritics need the "vietnamese" subset (spec UI-5).
const font = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600"],
  variable: "--font-be-vietnam",
});

export const metadata: Metadata = {
  title: strings.appName,
  description: strings.appTagline,
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi" className={font.variable}>
      <body className="font-sans">
        <Suspense>
          <AppShell>{children}</AppShell>
        </Suspense>
        <Toaster position="bottom-right" />
      </body>
    </html>
  );
}
