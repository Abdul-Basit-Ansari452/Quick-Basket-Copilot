"use client";

import { ArrowUpRight, MessageSquareText, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";

import { CustomerAppShell } from "@/components/customer-app-shell";
import { CustomerSignIn } from "@/components/customer-sign-in";
import { Card, CardContent } from "@/components/ui/card";
import { useCustomerSession } from "@/lib/customer-session";

export default function ChatPage() {
  const { session, logout } = useCustomerSession();

  if (!session) {
    return (
      <CustomerAppShell>
        <CustomerSignIn />
      </CustomerAppShell>
    );
  }

  return (
    <CustomerAppShell customerName={session.name} onLogout={() => void logout().catch(() => undefined)}>
      <div className="mx-auto flex min-h-[calc(100vh-9rem)] max-w-4xl flex-col justify-center py-8">
        <div className="mb-6">
          <p className="mb-2 inline-flex items-center gap-2 text-sm font-semibold text-indigo-700">
            <Sparkles aria-hidden="true" className="size-4 text-violet-600" /> Your customer workspace
          </p>
          <h1 className="text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">How can we help?</h1>
          <p className="mt-2 text-sm leading-6 text-slate-600">Welcome, {session.name}. Your customer session is ready.</p>
        </div>
        <Card className="overflow-hidden rounded-3xl border-white shadow-[0_20px_60px_-35px_rgba(15,23,42,0.32)]">
          <div className="flex items-center gap-3 border-b border-border bg-gradient-to-r from-indigo-50 to-violet-50/70 px-5 py-4 sm:px-6">
            <span className="grid size-10 place-items-center rounded-2xl bg-white text-indigo-700 shadow-sm ring-1 ring-indigo-100">
              <MessageSquareText aria-hidden="true" className="size-5" />
            </span>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">QuickBasket support</h2>
              <p className="text-xs text-slate-600">Your account is protected by the support service.</p>
            </div>
          </div>
          <CardContent className="grid gap-5 p-6 sm:p-8">
            <span className="grid size-11 place-items-center rounded-2xl bg-success-surface text-success">
              <ShieldCheck aria-hidden="true" className="size-5" />
            </span>
            <div>
              <h2 className="text-lg font-semibold tracking-tight">Signed in as {session.name}</h2>
              <p className="mt-1 max-w-lg text-sm leading-6 text-muted-foreground">
                Your customer identity is verified. You can open your ticket list from the navigation.
              </p>
            </div>
            <Link href="/tickets" className="inline-flex min-h-10 w-fit items-center gap-2 rounded-xl bg-secondary px-4 py-2 text-sm font-semibold text-secondary-foreground transition hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              View my tickets <ArrowUpRight aria-hidden="true" className="size-4" />
            </Link>
          </CardContent>
        </Card>
      </div>
    </CustomerAppShell>
  );
}
