"use client";

import { useState, type FormEvent } from "react";
import { ArrowRight, KeyRound, LockKeyhole, ShieldCheck, Sparkles } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useCustomerSession } from "@/lib/customer-session";

export function CustomerSignIn() {
  const { login } = useCustomerSession();
  const [customerId, setCustomerId] = useState("");
  const [last4, setLast4] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      await login({ customer_id: customerId.trim(), last4: last4.trim() });
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "We could not sign you in. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto grid min-h-[calc(100vh-8rem)] w-full max-w-5xl items-center gap-8 py-6 lg:grid-cols-[1fr_440px] lg:gap-14">
      <section className="hidden max-w-xl lg:block">
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/80 px-3 py-1.5 text-xs font-semibold text-indigo-800 shadow-sm">
          <Sparkles aria-hidden="true" className="size-3.5 text-violet-600" />
          Support that stays with your conversation
        </div>
        <h1 className="text-4xl font-semibold leading-[1.12] tracking-tight text-slate-950 xl:text-5xl">
          A little help can make the day <span className="bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">feel lighter.</span>
        </h1>
        <p className="mt-5 max-w-lg text-base leading-7 text-slate-600">
          Sign in to ask about QuickBasket orders, products, delivery, or returns. Your support conversation stays private to your account.
        </p>
        <div className="mt-8 flex flex-wrap gap-3 text-sm text-slate-700">
          <span className="inline-flex items-center gap-2 rounded-xl border border-white bg-white/75 px-3 py-2 shadow-sm">
            <ShieldCheck aria-hidden="true" className="size-4 text-indigo-700" /> Private customer session
          </span>
          <span className="inline-flex items-center gap-2 rounded-xl border border-white bg-white/75 px-3 py-2 shadow-sm">
            <LockKeyhole aria-hidden="true" className="size-4 text-indigo-700" /> Secure support access
          </span>
        </div>
      </section>

      <Card className="relative overflow-hidden rounded-[1.75rem] border-white/80 shadow-[0_22px_70px_-32px_rgba(15,23,42,0.35)]">
        <div aria-hidden="true" className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-indigo-500 via-violet-500 to-indigo-400" />
        <CardHeader className="px-6 pb-4 pt-8 sm:px-8">
          <span aria-hidden="true" className="mb-2 grid size-11 place-items-center rounded-2xl bg-indigo-50 text-indigo-700 ring-1 ring-indigo-100">
            <KeyRound className="size-5" />
          </span>
          <CardTitle className="text-2xl tracking-tight">Sign in to QuickBasket</CardTitle>
          <CardDescription>Use your customer ID and the last four digits of your phone number.</CardDescription>
        </CardHeader>
        <CardContent className="px-6 pb-7 sm:px-8 sm:pb-8">
          <form onSubmit={submit} className="grid gap-5">
            <div className="grid gap-2">
              <label htmlFor="customer-id" className="text-sm font-medium text-slate-800">Customer ID</label>
              <input
                id="customer-id"
                name="customer_id"
                autoComplete="username"
                value={customerId}
                onChange={(event) => setCustomerId(event.target.value)}
                disabled={loading}
                required
                className="h-11 rounded-xl border border-input bg-white px-3.5 text-sm shadow-sm outline-none transition placeholder:text-slate-400 focus-visible:border-indigo-500 focus-visible:ring-4 focus-visible:ring-indigo-500/15 disabled:opacity-60"
                placeholder="Enter your customer ID"
              />
            </div>
            <div className="grid gap-2">
              <label htmlFor="customer-last-four" className="text-sm font-medium text-slate-800">Last four phone digits</label>
              <input
                id="customer-last-four"
                name="last4"
                type="text"
                inputMode="numeric"
                autoComplete="off"
                maxLength={4}
                value={last4}
                onChange={(event) => setLast4(event.target.value.replace(/\D/g, "").slice(0, 4))}
                disabled={loading}
                required
                className="h-11 rounded-xl border border-input bg-white px-3.5 text-sm tracking-[0.18em] shadow-sm outline-none transition placeholder:tracking-normal placeholder:text-slate-400 focus-visible:border-indigo-500 focus-visible:ring-4 focus-visible:ring-indigo-500/15 disabled:opacity-60"
                placeholder="••••"
              />
              <p className="text-xs leading-5 text-slate-500">This is used to verify your QuickBasket account.</p>
            </div>

            {error && <Alert role="alert" className="border-error/25 bg-error-surface text-error">{error}</Alert>}

            <Button type="submit" size="lg" disabled={loading || !customerId.trim() || last4.length !== 4} className="mt-1 h-11 w-full gap-2 rounded-xl shadow-md shadow-indigo-900/15">
              {loading ? "Signing in…" : "Log in"}
              {!loading && <ArrowRight aria-hidden="true" className="size-4" />}
            </Button>
          </form>
          <p className="mt-5 text-center text-xs leading-5 text-slate-500">
            Your account details are sent directly to the QuickBasket support service.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
