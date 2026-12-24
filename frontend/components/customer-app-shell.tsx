"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { LifeBuoy, LogOut, Menu, MessageSquareText, ShoppingBasket, Ticket, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type CustomerAppShellProps = {
  children: ReactNode;
  customerName?: string;
  onLogout?: () => void;
};

const navigation = [
  { href: "/chat", label: "Customer chat", icon: MessageSquareText },
  { href: "/tickets", label: "My tickets", icon: Ticket },
];

function NavigationLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return navigation.map(({ href, label, icon: Icon }) => {
    const active = pathname === href;
    return (
      <Link
        key={href}
        href={href}
        onClick={onNavigate}
        aria-current={active ? "page" : undefined}
        className={cn(
          "group flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring",
          active
            ? "bg-white/12 text-white shadow-sm"
            : "text-slate-300 hover:bg-white/8 hover:text-white",
        )}
      >
        <Icon aria-hidden="true" className={cn("size-[18px]", active ? "text-indigo-300" : "text-slate-400")} />
        {label}
      </Link>
    );
  });
}

function Brand() {
  return (
    <Link
      href="/chat"
      aria-label="QuickBasket support home"
      className="inline-flex items-center gap-3 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring"
    >
      <span className="relative grid size-10 place-items-center overflow-hidden rounded-xl bg-gradient-to-br from-indigo-500 to-violet-500 text-white shadow-lg shadow-indigo-950/25">
        <span aria-hidden="true" className="absolute -right-3 -top-3 size-8 rounded-full bg-white/20 blur-sm" />
        <ShoppingBasket aria-hidden="true" className="relative size-5" />
      </span>
      <span>
        <span className="block text-sm font-bold tracking-tight text-white">QuickBasket</span>
        <span className="mt-0.5 block text-[11px] font-medium text-slate-400">Customer support</span>
      </span>
    </Link>
  );
}

export function CustomerAppShell({ children, customerName, onLogout }: CustomerAppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const pathname = usePathname();

  return (
    <div className="min-h-screen bg-background text-foreground">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-72 flex-col border-r border-sidebar-border bg-sidebar px-5 py-6 lg:flex">
        <Brand />

        <div className="mt-10">
          <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.19em] text-slate-500">Your support</p>
          <nav aria-label="Customer" className="grid gap-1.5">
            <NavigationLinks />
          </nav>
        </div>

        <div className="mt-auto rounded-2xl border border-sidebar-border bg-white/[0.04] p-4">
          <span className="mb-3 grid size-9 place-items-center rounded-xl bg-indigo-400/10 text-indigo-300">
            <LifeBuoy aria-hidden="true" className="size-[18px]" />
          </span>
          <p className="text-xs font-semibold text-slate-100">Here when you need us</p>
          <p className="mt-1.5 text-xs leading-5 text-slate-400">Ask a question or connect with the support team.</p>
        </div>

        {customerName && (
          <div className="mt-5 flex items-center gap-3 border-t border-sidebar-border pt-4">
            <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-full bg-indigo-500/20 text-xs font-semibold text-indigo-200">
              {customerName.trim().slice(0, 1).toUpperCase() || "C"}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium text-slate-100">{customerName}</span>
              <span className="block text-xs text-slate-400">Customer account</span>
            </span>
            {onLogout && (
              <Button variant="ghost" size="icon-sm" aria-label="Log out" onClick={onLogout} className="text-slate-300 hover:bg-white/10 hover:text-white">
                <LogOut aria-hidden="true" />
              </Button>
            )}
          </div>
        )}
      </aside>

      <div className="lg:pl-72">
        <header className="sticky top-0 z-20 border-b border-border/80 bg-background/90 px-4 py-3 backdrop-blur-xl sm:px-6 lg:hidden">
          <div className="flex min-h-10 items-center justify-between gap-3">
            <Brand />
            <Button
              variant="outline"
              size="icon"
              aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
              aria-expanded={mobileOpen}
              aria-controls="customer-mobile-navigation"
              onClick={() => setMobileOpen((open) => !open)}
            >
              {mobileOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
            </Button>
          </div>
          {mobileOpen && (
            <nav id="customer-mobile-navigation" aria-label="Mobile" className="grid gap-1 border-t border-border pt-3">
              {navigation.map(({ href, label, icon: Icon }) => {
                const active = pathname === href;
                return (
                  <Link
                    key={href}
                    href={href}
                    onClick={() => setMobileOpen(false)}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      active ? "bg-accent text-accent-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                    )}
                  >
                    <Icon aria-hidden="true" className="size-[18px] text-primary" />
                    {label}
                  </Link>
                );
              })}
              {customerName && onLogout && (
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    onLogout();
                  }}
                  className="flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <LogOut aria-hidden="true" className="size-[18px]" />
                  Log out
                </button>
              )}
            </nav>
          )}
        </header>

        <main className="mx-auto min-h-screen w-full max-w-[1440px] px-4 py-5 sm:px-6 sm:py-7 xl:px-10">
          {children}
        </main>
      </div>
    </div>
  );
}
