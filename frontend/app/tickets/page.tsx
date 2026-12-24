"use client";

import { useEffect, useState } from "react";
import { ArrowUpRight, CircleHelp, RefreshCw, Ticket } from "lucide-react";
import Link from "next/link";

import { CustomerAppShell } from "@/components/customer-app-shell";
import { CustomerSignIn } from "@/components/customer-sign-in";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { getCustomerTickets } from "@/lib/customer-api";
import { useCustomerSession } from "@/lib/customer-session";
import type { CustomerTicket } from "@/lib/customer-types";

function TicketCard({ ticket }: { ticket: CustomerTicket }) {
  return (
    <Card className="rounded-2xl border-white p-5 shadow-sm shadow-slate-900/[0.025] transition duration-200 hover:-translate-y-0.5 hover:shadow-md sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-3.5">
          <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-xl bg-indigo-50 text-indigo-700 ring-1 ring-indigo-100">
            <Ticket className="size-[18px]" />
          </span>
          <div className="min-w-0">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Ticket</p>
            <h2 className="mt-1 break-words text-sm font-semibold text-slate-950">{ticket.ticket_id}</h2>
          </div>
        </div>
        <Badge variant="secondary" className="max-w-full break-words border border-violet-200/70 px-2.5 py-1 text-violet-950">
          Status: {ticket.status}
        </Badge>
      </div>
      <p className="mt-4 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{ticket.summary}</p>
      {ticket.staff_reply?.trim() && (
        <div className="mt-4 rounded-xl border border-indigo-100 bg-indigo-50/70 p-4">
          <p className="text-xs font-semibold text-indigo-950">Support team reply</p>
          <p className="mt-1.5 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{ticket.staff_reply}</p>
        </div>
      )}
    </Card>
  );
}

export default function TicketsPage() {
  const { session } = useCustomerSession();
  const token = session?.token;
  const [reloadCount, setReloadCount] = useState(0);
  const [requestState, setRequestState] = useState<{
    key: string;
    tickets: CustomerTicket[];
    error: string | null;
  } | null>(null);
  const requestKey = token ? `${token}:${reloadCount}` : null;

  useEffect(() => {
    if (!token) {
      return;
    }

    const key = `${token}:${reloadCount}`;
    let active = true;
    void getCustomerTickets(token)
      .then((result) => {
        if (active) setRequestState({ key, tickets: result.tickets, error: null });
      })
      .catch((requestError: unknown) => {
        if (active) {
          setRequestState({
            key,
            tickets: [],
            error: requestError instanceof Error ? requestError.message : "Your tickets could not be loaded.",
          });
        }
      });

    return () => {
      active = false;
    };
  }, [token, reloadCount]);

  const isCurrentRequest = requestKey !== null && requestState?.key === requestKey;
  const loading = Boolean(token && !isCurrentRequest);
  const error = isCurrentRequest ? requestState.error : null;
  const tickets = isCurrentRequest ? requestState.tickets : [];

  if (!session) {
    return (
      <CustomerAppShell>
        <CustomerSignIn />
      </CustomerAppShell>
    );
  }

  return (
    <CustomerAppShell customerName={session.name}>
      <div className="mx-auto w-full max-w-5xl py-2 sm:py-4">
        <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="mb-2 inline-flex items-center gap-2 text-sm font-semibold text-indigo-700">
              <Ticket aria-hidden="true" className="size-4" /> Customer support
            </p>
            <h1 className="text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">My tickets</h1>
            <p className="mt-2 max-w-xl text-sm leading-6 text-slate-600">Review support requests returned for your customer account.</p>
          </div>
          <Link href="/chat" className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-slate-300 bg-white px-3.5 text-sm font-semibold text-slate-800 shadow-sm transition hover:border-indigo-300 hover:text-indigo-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            Back to chat <ArrowUpRight aria-hidden="true" className="size-4" />
          </Link>
        </header>

        {loading && (
          <div role="status" aria-live="polite" className="grid gap-3">
            <span className="text-sm text-slate-600">Loading your tickets…</span>
            <Skeleton className="h-36 rounded-2xl bg-white" />
            <Skeleton className="h-36 rounded-2xl bg-white" />
          </div>
        )}

        {!loading && error && (
          <Card className="rounded-2xl border-error/20 bg-white p-6 sm:p-8">
            <Alert className="border-error/20 bg-error-surface text-error">{error}</Alert>
            <Button type="button" variant="outline" onClick={() => setReloadCount((count) => count + 1)} className="mt-4 gap-2">
              <RefreshCw aria-hidden="true" className="size-4" /> Try again
            </Button>
          </Card>
        )}

        {!loading && !error && tickets.length === 0 && (
          <Card className="rounded-2xl border-white bg-white px-6 py-12 text-center shadow-sm sm:py-16">
            <span aria-hidden="true" className="mx-auto grid size-12 place-items-center rounded-2xl bg-violet-50 text-violet-700 ring-1 ring-violet-100">
              <CircleHelp className="size-5" />
            </span>
            <h2 className="mt-4 text-lg font-semibold tracking-tight text-slate-950">No tickets yet</h2>
            <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">When a support request is created for your account, it will appear here.</p>
            <Link href="/chat" className="mt-5 inline-flex min-h-10 items-center justify-center rounded-xl bg-secondary px-4 text-sm font-semibold text-secondary-foreground transition hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              Ask support
            </Link>
          </Card>
        )}

        {!loading && !error && tickets.length > 0 && (
          <div aria-label="Your ticket records" className="grid gap-3.5">
            {tickets.map((ticket) => <TicketCard key={ticket.ticket_id} ticket={ticket} />)}
          </div>
        )}
      </div>
    </CustomerAppShell>
  );
}
