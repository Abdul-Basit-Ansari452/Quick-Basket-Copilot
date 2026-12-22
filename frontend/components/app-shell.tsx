"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { Menu, MessageSquareText, ShieldCheck, ShoppingBasket, X } from "lucide-react";

import { Button } from "@/components/ui/button";

type AppShellProps = {
  children: ReactNode;
};

const links = [
  { href: "/chat", label: "Customer chat", icon: MessageSquareText },
  { href: "/staff", label: "Staff workspace", icon: ShieldCheck },
];

function NavigationLinks({ onNavigate }: { onNavigate?: () => void }) {
  return links.map(({ href, label, icon: Icon }) => (
    <Link
      key={href}
      href={href}
      onClick={onNavigate}
      className="group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <Icon aria-hidden="true" className="size-4 text-primary" />
      {label}
    </Link>
  ));
}

export default function AppShell({ children }: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-border bg-card px-5 py-6 lg:flex">
        <Link href="/chat" className="mb-10 inline-flex items-center gap-3 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <span className="grid size-10 place-items-center rounded-xl bg-primary text-primary-foreground shadow-sm">
            <ShoppingBasket aria-hidden="true" className="size-5" />
          </span>
          <span>
            <span className="block text-sm font-bold tracking-tight">QuickBasket</span>
            <span className="block text-xs text-muted-foreground">Support Copilot</span>
          </span>
        </Link>
        <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
          Workspace
        </p>
        <nav aria-label="Primary" className="grid gap-1">
          <NavigationLinks />
        </nav>
        <div className="mt-auto rounded-2xl border border-border bg-muted/60 p-4">
          <p className="text-xs font-semibold">Made for careful support</p>
          <p className="mt-1 text-xs leading-5 text-muted-foreground">
            Store records and staff decisions stay in the existing support service.
          </p>
        </div>
      </aside>

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 border-b border-border/80 bg-background/90 px-4 py-3 backdrop-blur sm:px-6 lg:hidden">
          <div className="flex items-center justify-between">
            <Link href="/chat" className="inline-flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              <span className="grid size-9 place-items-center rounded-xl bg-primary text-primary-foreground">
                <ShoppingBasket aria-hidden="true" className="size-4" />
              </span>
              <span>
                <span className="block text-sm font-bold">QuickBasket</span>
                <span className="block text-[11px] text-muted-foreground">Support Copilot</span>
              </span>
            </Link>
            <Button
              variant="outline"
              size="icon"
              aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
              aria-expanded={mobileOpen}
              aria-controls="mobile-navigation"
              onClick={() => setMobileOpen((open) => !open)}
            >
              {mobileOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
            </Button>
          </div>
          {mobileOpen && (
            <nav id="mobile-navigation" aria-label="Mobile" className="grid gap-1 pt-4">
              <NavigationLinks onNavigate={() => setMobileOpen(false)} />
            </nav>
          )}
        </header>

        <main className="mx-auto min-h-[calc(100vh-4rem)] w-full max-w-[1440px] px-4 py-6 sm:px-6 sm:py-8 xl:px-10">
          {children}
        </main>
      </div>
    </div>
  );
}
