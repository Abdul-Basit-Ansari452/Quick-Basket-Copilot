"use client";

import { useEffect, useState } from "react";
import { Activity, AlertTriangle, ClipboardList, Coins, RotateCcw, ShieldCheck } from "lucide-react";

import AppShell from "@/components/app-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { getApprovals, getLogSummary, getRefunds, getTickets, postApproval } from "@/lib/api";
import type { LogSummary, PendingApproval, Refund, Ticket } from "@/lib/types";

type Resource<T> = {
  loading: boolean;
  data: T | null;
  error: string | null;
};

const initialResource = <T,>(): Resource<T> => ({ loading: true, data: null, error: null });

function readable(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Not provided";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function DetailList({ details }: { details: Record<string, unknown> }) {
  const entries = Object.entries(details);
  if (entries.length === 0) return null;
  return (
    <dl className="mt-3 grid gap-x-5 gap-y-2 sm:grid-cols-2">
      {entries.map(([key, value]) => (
        <div key={key} className="min-w-0">
          <dt className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{key.replaceAll("_", " ")}</dt>
          <dd className="mt-0.5 break-words text-sm">{key}: {readable(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

function SectionState<T>({
  resource,
  empty,
  children,
}: {
  resource: Resource<T>;
  empty: string;
  children: (data: T) => React.ReactNode;
}) {
  if (resource.loading) {
    return (
      <div aria-hidden="true" className="grid gap-3 p-5">
        <Skeleton className="h-5 w-2/3" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }
  if (resource.error) return <Alert className="m-5 border-destructive/30 bg-destructive/5 text-destructive">{resource.error}</Alert>;
  if (resource.data === null) return <p className="p-5 text-sm text-muted-foreground">{empty}</p>;
  return children(resource.data);
}

function SectionHeading({
  icon: Icon,
  title,
  description,
}: {
  icon: typeof ShieldCheck;
  title: string;
  description: string;
}) {
  return (
    <div className="flex items-start gap-3">
      <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-secondary text-primary">
        <Icon aria-hidden="true" className="size-4" />
      </span>
      <div>
        <CardTitle>{title}</CardTitle>
        <CardDescription className="mt-1">{description}</CardDescription>
      </div>
    </div>
  );
}

export default function StaffPage() {
  const [approvals, setApprovals] = useState<Resource<PendingApproval[]>>(initialResource);
  const [tickets, setTickets] = useState<Resource<Ticket[]>>(initialResource);
  const [refunds, setRefunds] = useState<Resource<Refund[]>>(initialResource);
  const [summary, setSummary] = useState<Resource<LogSummary>>(initialResource);
  const [decisionReasons, setDecisionReasons] = useState<Record<string, string>>({});
  const [busyThread, setBusyThread] = useState<string | null>(null);
  const [decisionError, setDecisionError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load<T>(fetcher: () => Promise<T>, update: (resource: Resource<T>) => void) {
      try {
        const data = await fetcher();
        if (active) update({ loading: false, data, error: null });
      } catch (error) {
        if (active) update({
          loading: false,
          data: null,
          error: error instanceof Error ? error.message : "This section could not be loaded.",
        });
      }
    }
    void load(getApprovals, setApprovals);
    void load(getTickets, setTickets);
    void load(getRefunds, setRefunds);
    void load(getLogSummary, setSummary);
    return () => { active = false; };
  }, []);

  async function decide(threadId: string, decision: "approve" | "reject") {
    const reason = decisionReasons[threadId]?.trim() ?? "";
    if (!reason || busyThread) return;
    setDecisionError(null);
    setBusyThread(threadId);
    try {
      const response = await postApproval({ thread_id: threadId, decision, reason });
      setApprovals((current) => {
        if (current.data === null) return current;
        if (response.status === "approval_required" && response.approval) {
          const next: PendingApproval = { thread_id: threadId, approval: response.approval };
          const found = current.data.some((item) => item.thread_id === threadId);
          return {
            ...current,
            data: found
              ? current.data.map((item) => item.thread_id === threadId ? next : item)
              : [...current.data, next],
          };
        }
        return { ...current, data: current.data.filter((item) => item.thread_id !== threadId) };
      });
      setDecisionReasons((current) => ({ ...current, [threadId]: "" }));
    } catch (error) {
      setDecisionError(error instanceof Error ? error.message : "The staff decision could not be processed.");
    } finally {
      setBusyThread(null);
    }
  }

  const summaryEntries: Array<[keyof LogSummary, string]> = [
    ["messages_in", "Messages in"],
    ["messages_out", "Messages out"],
    ["tool_calls", "Tool calls"],
    ["tool_errors", "Tool errors"],
    ["blocked", "Blocked"],
    ["refunds_approved", "Refunds approved"],
    ["refunds_rejected", "Refunds rejected"],
    ["errors", "Errors"],
  ];

  return (
    <AppShell>
      <div className="space-y-7">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="mb-2 inline-flex items-center gap-2 text-sm font-medium text-primary">
              <Activity aria-hidden="true" className="size-4" /> Support operations
            </p>
            <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Staff workspace</h1>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">Review live support records and pending staff decisions.</p>
          </div>
          <Badge variant="outline" className="gap-2"><span aria-hidden="true" className="size-2 rounded-full bg-emerald-500" /> Connected to support API</Badge>
        </header>

        {(approvals.loading || tickets.loading || refunds.loading || summary.loading) && (
          <p role="status" className="sr-only">Loading dashboard data</p>
        )}

        <Alert className="flex items-start gap-3 border-amber-200 bg-amber-50 text-amber-950">
          <AlertTriangle aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-amber-700" />
          <div>
            <p className="font-semibold">Trusted local demonstration only</p>
            <p className="mt-1 leading-5 text-amber-900/80">
              Staff controls and approval APIs are not access-controlled in Phase 1. Use this interface only in a trusted local environment until Phase 2 authorization is implemented.
            </p>
          </div>
        </Alert>

        <Card>
          <CardHeader className="pb-3">
            <SectionHeading icon={ShieldCheck} title="Pending refund approvals" description="Refund requests paused for a staff decision." />
          </CardHeader>
          <SectionState resource={approvals} empty="No pending approvals.">
            {(items) => items.length === 0 ? (
              <p className="px-5 pb-5 text-sm text-muted-foreground">No pending approvals.</p>
            ) : (
              <div className="grid gap-3 px-5 pb-5">
                {decisionError && <Alert className="border-destructive/30 bg-destructive/5 text-destructive">{decisionError}</Alert>}
                {items.map(({ thread_id, approval }) => (
                  <article key={`${thread_id}-${approval.interrupt_id}`} className="rounded-xl border border-amber-200/80 bg-amber-50/50 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold">{approval.tool.replaceAll("_", " ")}</h3>
                        <p className="mt-1 text-sm text-muted-foreground">{approval.description}</p>
                      </div>
                      <Badge variant="warning">Awaiting decision</Badge>
                    </div>
                    <p className="mt-3 font-mono text-xs text-muted-foreground">Thread {thread_id}</p>
                    <DetailList details={approval.args} />
                    <div className="mt-4 border-t border-amber-200/70 pt-4">
                      <label htmlFor={`decision-reason-${thread_id}`} className="mb-1.5 block text-xs font-semibold">
                        Decision reason
                      </label>
                      <textarea
                        id={`decision-reason-${thread_id}`}
                        aria-label={`Reason for ${thread_id}`}
                        aria-required="true"
                        value={decisionReasons[thread_id] ?? ""}
                        onChange={(event) => setDecisionReasons((current) => ({
                          ...current,
                          [thread_id]: event.target.value,
                        }))}
                        rows={2}
                        placeholder="Add a brief reason for this decision"
                        className="w-full resize-y rounded-lg border border-input bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      />
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Button
                          type="button"
                          disabled={!decisionReasons[thread_id]?.trim() || busyThread !== null}
                          onClick={() => void decide(thread_id, "approve")}
                        >
                          {busyThread === thread_id ? "Processing…" : "Approve refund"}
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          disabled={!decisionReasons[thread_id]?.trim() || busyThread !== null}
                          onClick={() => void decide(thread_id, "reject")}
                        >
                          Reject refund
                        </Button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </SectionState>
        </Card>

        <div className="grid gap-5 xl:grid-cols-2">
          <Card>
            <CardHeader><SectionHeading icon={ClipboardList} title="Tickets" description="Existing support tickets from the in-memory store." /></CardHeader>
            <SectionState resource={tickets} empty="No tickets have been recorded.">
              {(items) => items.length === 0 ? (
                <p className="px-5 pb-5 text-sm text-muted-foreground">No tickets have been recorded.</p>
              ) : (
                <div className="space-y-3 px-5 pb-5">
                  {items.map((ticket) => (
                    <article key={ticket.ticket_id} className="rounded-xl border border-border p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="font-mono text-sm font-semibold">{ticket.ticket_id}</h3>
                        <div className="flex gap-2"><Badge variant="outline">{ticket.category}</Badge><Badge>{ticket.priority}</Badge></div>
                      </div>
                      <p className="mt-3 text-sm leading-6">{ticket.summary}</p>
                      {ticket.order_id && <p className="mt-2 text-xs text-muted-foreground">Order {ticket.order_id}</p>}
                    </article>
                  ))}
                </div>
              )}
            </SectionState>
          </Card>

          <Card>
            <CardHeader><SectionHeading icon={Coins} title="Recorded refunds" description="Refund records returned by the support API." /></CardHeader>
            <SectionState resource={refunds} empty="No refund records have been recorded.">
              {(items) => items.length === 0 ? (
              <p className="px-5 pb-5 text-sm text-muted-foreground">No refunds have been recorded.</p>
              ) : (
                <div className="space-y-3 px-5 pb-5">
                  {items.map((refund) => (
                    <article key={refund.refund_id} className="rounded-xl border border-border p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="font-mono text-sm font-semibold">{refund.refund_id}</h3>
                        <Badge variant="success">Recorded</Badge>
                      </div>
                      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
                        <div><dt className="text-xs text-muted-foreground">Order</dt><dd className="mt-1">{refund.order_id}</dd></div>
                        <div><dt className="text-xs text-muted-foreground">SKU</dt><dd className="mt-1">{refund.sku}</dd></div>
                        <div><dt className="text-xs text-muted-foreground">Reason</dt><dd className="mt-1">{refund.reason}</dd></div>
                        <div><dt className="text-xs text-muted-foreground">Amount</dt><dd className="mt-1">{refund.amount}</dd></div>
                      </dl>
                    </article>
                  ))}
                </div>
              )}
            </SectionState>
          </Card>
        </div>

        <Card>
          <CardHeader><SectionHeading icon={RotateCcw} title="Activity summary" description="The eight counters from the current backend log summary." /></CardHeader>
          <SectionState resource={summary} empty="The activity summary is unavailable.">
            {(data) => (
              <div className="grid grid-cols-2 gap-3 px-5 pb-5 sm:grid-cols-4">
                {summaryEntries.map(([key, label]) => (
                  <div key={key} className="rounded-xl border border-border bg-muted/35 p-3">
                    <p className="text-xs font-medium text-muted-foreground">{label}</p>
                    <p className="mt-2 text-2xl font-semibold tracking-tight">{data[key]}</p>
                  </div>
                ))}
              </div>
            )}
          </SectionState>
        </Card>
      </div>
    </AppShell>
  );
}
