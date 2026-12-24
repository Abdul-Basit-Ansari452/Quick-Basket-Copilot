"use client";

import { useRef, useState, type FormEvent } from "react";
import { ArrowUpRight, CirclePlus, Headset, LifeBuoy, LoaderCircle, Send, ShieldCheck, Sparkles, Ticket } from "lucide-react";
import Link from "next/link";

import { CustomerAppShell } from "@/components/customer-app-shell";
import { CustomerSignIn } from "@/components/customer-sign-in";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CustomerApiError, postCustomerChat } from "@/lib/customer-api";
import { useCustomerSession } from "@/lib/customer-session";
import type { CustomerChatResponse, CustomerTicketProjection } from "@/lib/customer-types";

type Message = {
  id: string;
  role: "customer" | "assistant";
  content: string;
  sources?: string[];
  ticket?: CustomerTicketProjection | null;
};

function newChatId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `chat-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function newMessageId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `message-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function TicketConfirmation({ ticket }: { ticket: CustomerTicketProjection }) {
  return (
    <section aria-label="Ticket confirmation" className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50/80 p-3.5">
      <div className="flex items-start gap-2.5">
        <span aria-hidden="true" className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-white text-indigo-700 shadow-sm">
          <Ticket className="size-4" />
        </span>
        <div className="min-w-0">
          <p className="text-xs font-semibold text-indigo-950">Support ticket</p>
          <p className="mt-1 break-words text-sm font-semibold text-indigo-900">{ticket.ticket_id}</p>
          <p className="mt-1 text-xs text-indigo-800">Status: {ticket.status}</p>
        </div>
      </div>
    </section>
  );
}

function MessageSources({ sources }: { sources: string[] }) {
  if (sources.length === 0) return null;
  return (
    <section aria-label="Answer sources" className="mt-3 rounded-xl border border-violet-200/80 bg-violet-50/70 p-3.5">
      <p className="mb-2 inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-violet-900">
        <Sparkles aria-hidden="true" className="size-3.5" /> Sources
      </p>
      <ul className="grid gap-1.5">
        {sources.map((source, index) => (
          <li key={`${source}-${index}`} className="text-xs leading-5 text-slate-700">{source}</li>
        ))}
      </ul>
    </section>
  );
}

function AssistantMessage({ message }: { message: Message }) {
  return (
    <article className="flex justify-start" data-message-role="assistant">
      <div className="max-w-[92%] rounded-2xl rounded-bl-md border border-border/80 bg-card px-4 py-3.5 text-sm leading-6 text-card-foreground shadow-sm sm:max-w-[82%]">
        <p className="mb-1.5 text-[11px] font-semibold text-indigo-700">QuickBasket assistant</p>
        <p className="whitespace-pre-wrap">{message.content}</p>
        {message.sources && <MessageSources sources={message.sources} />}
        {message.ticket && <TicketConfirmation ticket={message.ticket} />}
      </div>
    </article>
  );
}

export default function ChatPage() {
  const { session, logout } = useCustomerSession();
  const [chatId, setChatId] = useState(newChatId);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failedMessage, setFailedMessage] = useState<string | null>(null);
  const [serviceStatus, setServiceStatus] = useState<"unverified" | "online" | "offline">("unverified");
  const requestInFlight = useRef(false);

  function startNewChat() {
    setChatId(newChatId());
    setMessages([]);
    setDraft("");
    setError(null);
    setFailedMessage(null);
    setServiceStatus("unverified");
  }

  async function signOut() {
    try {
      await logout();
    } catch {
      // The client session provider clears the in-memory identity even if revocation cannot be reached.
    }
    startNewChat();
  }

  async function sendCustomerMessage(rawMessage: string) {
    const message = rawMessage.trim();
    if (!message || !session || requestInFlight.current) return;

    const retryingSameMessage = failedMessage === message;
    if (!retryingSameMessage) {
      setMessages((current) => [...current, { id: newMessageId(), role: "customer", content: message }]);
    }
    setError(null);
    setLoading(true);
    requestInFlight.current = true;

    try {
      const response: CustomerChatResponse = await postCustomerChat(session.token, { chat_id: chatId, message });
      setServiceStatus("online");
      setMessages((current) => [...current, {
        id: newMessageId(),
        role: "assistant",
        content: response.reply,
        sources: response.sources,
        ticket: response.ticket,
      }]);
      setDraft("");
      setFailedMessage(null);
    } catch (requestError) {
      setServiceStatus("offline");
      setFailedMessage(message);
      setDraft(message);
      setError(requestError instanceof Error ? requestError.message : "The message could not be sent.");
      if (requestError instanceof CustomerApiError && requestError.status === 401) {
        void signOut();
      }
    } finally {
      requestInFlight.current = false;
      setLoading(false);
    }
  }

  function submitMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendCustomerMessage(draft);
  }

  if (!session) {
    return (
      <CustomerAppShell>
        <CustomerSignIn />
      </CustomerAppShell>
    );
  }

  return (
    <CustomerAppShell customerName={session.name} onLogout={() => void signOut()}>
      <div className="mx-auto flex min-h-[calc(100vh-9rem)] max-w-5xl flex-col py-2 sm:py-4">
        <header className="mb-5 flex flex-wrap items-end justify-between gap-4 sm:mb-6">
          <div className="max-w-2xl">
            <p className="mb-2 inline-flex items-center gap-2 text-sm font-semibold text-indigo-700">
              <Headset aria-hidden="true" className="size-4" /> QuickBasket care
            </p>
            <h1 className="text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">How can we help?</h1>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Ask about an order, product, delivery, or refund. Your conversation stays together as you follow up.
            </p>
          </div>
          <Button variant="outline" onClick={startNewChat} className="rounded-xl border-slate-300 bg-white/75 shadow-sm">
            <CirclePlus aria-hidden="true" /> New chat
          </Button>
        </header>

        <Card className="flex min-h-[540px] flex-1 flex-col overflow-hidden rounded-3xl border-white/90 shadow-[0_20px_60px_-35px_rgba(15,23,42,0.32)]">
          <div className="flex min-h-[68px] items-center justify-between gap-3 border-b border-border/80 bg-white px-4 py-3.5 sm:px-6">
            <div className="flex min-w-0 items-center gap-3">
              <span className="relative grid size-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-indigo-100 to-violet-100 text-indigo-700 ring-1 ring-indigo-100">
                <Sparkles aria-hidden="true" className="size-[18px]" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold">QuickBasket assistant</p>
                <p className="truncate text-xs text-muted-foreground">Support for your QuickBasket account</p>
              </div>
            </div>
            <Badge aria-live="polite" variant={serviceStatus === "online" ? "success" : serviceStatus === "offline" ? "warning" : "outline"} className="shrink-0 gap-1.5">
              <span aria-hidden="true" className={`size-1.5 rounded-full ${serviceStatus === "online" ? "bg-emerald-700" : serviceStatus === "offline" ? "bg-amber-700" : "bg-slate-400"}`} />
              {serviceStatus === "online" ? "Online" : serviceStatus === "offline" ? "Service unavailable" : "Service status not checked"}
            </Badge>
          </div>

          <section
            aria-label="Conversation"
            aria-live="polite"
            aria-relevant="additions text"
            className="flex flex-1 flex-col gap-5 overflow-y-auto bg-slate-50/80 px-4 py-5 sm:px-6 sm:py-7"
          >
            {messages.length === 0 && !loading && (
              <div className="m-auto max-w-md px-4 py-8 text-center">
                <span className="mx-auto mb-4 grid size-12 place-items-center rounded-2xl border border-indigo-100 bg-gradient-to-br from-white to-violet-50 text-indigo-700 shadow-sm">
                  <LifeBuoy aria-hidden="true" className="size-5" />
                </span>
                <h2 className="font-semibold tracking-tight text-slate-900">Start a conversation</h2>
                <p className="mt-2 text-sm leading-6 text-slate-600">
                  Send a question and the QuickBasket support assistant will help with the next step.
                </p>
                <Link href="/tickets" className="mt-4 inline-flex min-h-10 items-center gap-1.5 rounded-xl px-3 text-sm font-semibold text-indigo-800 transition hover:bg-indigo-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                  View my tickets <ArrowUpRight aria-hidden="true" className="size-4" />
                </Link>
              </div>
            )}

            {messages.map((message) => message.role === "assistant" ? (
              <AssistantMessage key={message.id} message={message} />
            ) : (
              <article key={message.id} className="flex justify-end" data-message-role="customer">
                <div className="max-w-[90%] rounded-2xl rounded-br-md bg-primary px-4 py-3.5 text-sm leading-6 text-primary-foreground shadow-sm shadow-indigo-950/10 sm:max-w-[78%]">
                  <p className="mb-1.5 text-[11px] font-semibold text-white/80">You</p>
                  <p className="whitespace-pre-wrap">{message.content}</p>
                </div>
              </article>
            ))}

            {loading && (
              <div role="status" aria-live="polite" className="flex items-center gap-3 text-sm text-slate-600">
                <span aria-hidden="true" className="flex h-8 items-center gap-1 rounded-full border border-indigo-100 bg-white px-3 shadow-sm">
                  <i className="size-1.5 animate-bounce rounded-full bg-indigo-600 [animation-delay:-.2s]" />
                  <i className="size-1.5 animate-bounce rounded-full bg-violet-600 [animation-delay:-.1s]" />
                  <i className="size-1.5 animate-bounce rounded-full bg-indigo-600" />
                </span>
                QuickBasket is replying…
              </div>
            )}
          </section>

          <div className="border-t border-border/80 bg-white p-4 sm:p-5">
            {error && <Alert className="mb-3 border-error/25 bg-error-surface text-error">{error}</Alert>}
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-slate-500">Need a teammate? We can send a handover request.</p>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={loading}
                onClick={() => void sendCustomerMessage("I'd like to talk to a person.")}
                className="min-h-9 rounded-lg text-indigo-800 hover:bg-indigo-50"
              >
                <ShieldCheck aria-hidden="true" /> Talk to a person
              </Button>
            </div>
            <form onSubmit={submitMessage} className="flex items-end gap-2.5 sm:gap-3">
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
                className="min-h-12 flex-1 resize-y rounded-xl border border-input bg-slate-50 px-4 py-3 text-sm leading-5 shadow-sm outline-none transition placeholder:text-slate-400 focus-visible:border-indigo-500 focus-visible:bg-white focus-visible:ring-4 focus-visible:ring-indigo-500/10 disabled:opacity-60"
              />
              <Button type="submit" size="lg" disabled={loading || !draft.trim()} className="h-12 shrink-0 rounded-xl px-3.5 shadow-md shadow-indigo-900/15 sm:px-4">
                {loading ? <LoaderCircle aria-hidden="true" className="animate-spin" /> : <Send aria-hidden="true" />}
                <span className="hidden sm:inline">Send</span>
              </Button>
            </form>
            <p className="mt-2 text-center text-[11px] text-slate-500">Press Ctrl or ⌘ + Enter to send</p>
          </div>
        </Card>
      </div>
    </CustomerAppShell>
  );
}
