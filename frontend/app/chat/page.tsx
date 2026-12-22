"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CirclePlus, Headset, Send, ShieldCheck, Sparkles } from "lucide-react";

import AppShell from "@/components/app-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { postChat } from "@/lib/api";

type Message = { role: "customer" | "assistant"; content: string };

function newThreadId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `thread-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export default function ChatPage() {
  const [threadId, setThreadId] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [pendingReview, setPendingReview] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failedMessage, setFailedMessage] = useState<string | null>(null);
  const [serviceStatus, setServiceStatus] = useState<"unverified" | "checking" | "online" | "offline">("unverified");

  useEffect(() => {
    const timeout = window.setTimeout(() => setThreadId(newThreadId()), 0);
    return () => window.clearTimeout(timeout);
  }, []);

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || loading || !threadId) return;

    const retryingFailedMessage = failedMessage === message;
    if (!retryingFailedMessage) {
      setMessages((current) => [...current, { role: "customer", content: message }]);
    }
    setError(null);
    setLoading(true);
    setServiceStatus("checking");
    try {
      const response = await postChat({ thread_id: threadId, message });
      setServiceStatus("online");
      if (response.status === "approval_required") {
        setPendingReview(true);
      } else if (response.reply) {
        setMessages((current) => [...current, { role: "assistant", content: response.reply ?? "" }]);
      }
      setDraft("");
      setFailedMessage(null);
    } catch (requestError) {
      setServiceStatus("offline");
      setFailedMessage(message);
      setError(requestError instanceof Error ? requestError.message : "The message could not be sent.");
    } finally {
      setLoading(false);
    }
  }

  function startNewChat() {
    setThreadId(newThreadId());
    setMessages([]);
    setDraft("");
    setPendingReview(false);
    setError(null);
    setFailedMessage(null);
    setServiceStatus("unverified");
  }

  return (
    <AppShell>
      <div className="mx-auto flex min-h-[calc(100vh-8rem)] max-w-4xl flex-col">
        <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="mb-2 inline-flex items-center gap-2 text-sm font-medium text-primary">
              <Headset aria-hidden="true" className="size-4" /> QuickBasket care
            </p>
            <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">How can we help?</h1>
            <p className="mt-2 max-w-xl text-sm leading-6 text-muted-foreground">
              Ask about an order, product, delivery, or refund. Your conversation stays together as you follow up.
            </p>
          </div>
          <Button variant="outline" onClick={startNewChat}>
            <CirclePlus aria-hidden="true" /> New chat
          </Button>
        </header>

        <Card className="flex min-h-[460px] flex-1 flex-col overflow-hidden">
          <div className="flex items-center justify-between border-b border-border px-5 py-4 sm:px-6">
            <div className="flex items-center gap-3">
              <span className="grid size-10 place-items-center rounded-xl bg-secondary text-primary">
                <Sparkles aria-hidden="true" className="size-5" />
              </span>
              <div>
                <p className="text-sm font-semibold">QuickBasket assistant</p>
                <p className="text-xs text-muted-foreground">Here to help with your store questions</p>
              </div>
            </div>
            <Badge
              aria-live="polite"
              variant={serviceStatus === "online" ? "success" : serviceStatus === "offline" ? "warning" : "outline"}
              className="gap-1.5"
            >
              <span
                aria-hidden="true"
                className={`size-1.5 rounded-full ${serviceStatus === "online" ? "bg-emerald-600" : serviceStatus === "offline" ? "bg-amber-600" : "bg-slate-400"}`}
              />
              {serviceStatus === "online" ? "Online" : serviceStatus === "offline" ? "Service unavailable" : serviceStatus === "checking" ? "Connecting…" : "Connection not checked"}
            </Badge>
          </div>

          <section
            aria-label="Conversation"
            aria-live="polite"
            className="flex flex-1 flex-col gap-5 overflow-y-auto bg-muted/30 px-4 py-6 sm:px-6"
          >
            {messages.length === 0 && !pendingReview && (
              <div className="m-auto max-w-sm py-8 text-center">
                <span className="mx-auto mb-4 grid size-12 place-items-center rounded-2xl border border-border bg-card text-primary shadow-sm">
                  <MessageIcon />
                </span>
                <h2 className="font-semibold">Start a conversation</h2>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">
                  Send a message and our support copilot will help you find the next step.
                </p>
              </div>
            )}
            {messages.map((message, index) => (
              <article
                key={`${message.role}-${index}`}
                className={`flex ${message.role === "customer" ? "justify-end" : "justify-start"}`}
              >
                <div className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-6 shadow-sm sm:max-w-[75%] ${
                  message.role === "customer"
                    ? "rounded-br-md bg-primary text-primary-foreground"
                    : "rounded-bl-md border border-border bg-card text-card-foreground"
                }`}>
                  <p className="mb-1 text-[11px] font-semibold opacity-75">
                    {message.role === "customer" ? "You" : "QuickBasket assistant"}
                  </p>
                  <p className="whitespace-pre-wrap">{message.content}</p>
                </div>
              </article>
            ))}
            {pendingReview && (
              <Alert className="flex items-start gap-3 border-amber-200 bg-amber-50 text-amber-950">
                <ShieldCheck aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-amber-700" />
                <div>
                  <p className="font-semibold">Waiting for staff review</p>
                  <p className="mt-1 text-sm leading-5 text-amber-900/80">
                    A support team member is reviewing this request. We’ll share an update here when it’s ready.
                  </p>
                </div>
              </Alert>
            )}
            {loading && (
              <div role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
                <span aria-hidden="true" className="flex gap-1">
                  <i className="size-1.5 animate-bounce rounded-full bg-primary [animation-delay:-.2s]" />
                  <i className="size-1.5 animate-bounce rounded-full bg-primary [animation-delay:-.1s]" />
                  <i className="size-1.5 animate-bounce rounded-full bg-primary" />
                </span>
                QuickBasket is replying…
              </div>
            )}
          </section>

          <div className="border-t border-border bg-card p-4 sm:p-5">
            {error && <Alert className="mb-3 border-destructive/30 bg-destructive/5 text-destructive">{error}</Alert>}
            <form onSubmit={sendMessage} className="flex items-end gap-3">
              <label htmlFor="chat-message" className="sr-only">Message</label>
              <textarea
                id="chat-message"
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
                placeholder="Write your message…"
                rows={2}
                disabled={loading}
                className="min-h-12 flex-1 resize-y rounded-xl border border-input bg-background px-4 py-3 text-sm leading-5 shadow-sm outline-none transition focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
              />
              <Button type="submit" size="lg" disabled={loading || !threadId || !draft.trim()} className="h-12 px-4">
                <Send aria-hidden="true" /> <span className="hidden sm:inline">Send</span>
              </Button>
            </form>
            <p className="mt-2 text-center text-[11px] text-muted-foreground">Press Ctrl or ⌘ + Enter to send</p>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}

function MessageIcon() {
  return <Headset aria-hidden="true" className="size-5" />;
}
