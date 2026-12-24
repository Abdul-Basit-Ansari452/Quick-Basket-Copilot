import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  getCustomerTickets,
  loginCustomer,
  logoutCustomer,
  postCustomerChat,
} from "@/lib/customer-api";

const apiBase = "http://127.0.0.1:8000";

function response(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", apiBase);
  vi.stubGlobal("fetch", vi.fn());
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("customer FastAPI contract client", () => {
  it("posts login credentials to the exact customer login route", async () => {
    const result = { token: "fictional-token", customer_id: "C-TEST-01", name: "Test Customer" };
    vi.mocked(fetch).mockResolvedValueOnce(response(result));
    await expect(loginCustomer({ customer_id: "C-TEST-01", last4: "0000" })).resolves.toEqual(result);
    expect(fetch).toHaveBeenCalledWith(`${apiBase}/api/login`, expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ customer_id: "C-TEST-01", last4: "0000" }),
      headers: expect.objectContaining({ "Content-Type": "application/json" }),
      cache: "no-store",
    }));
  });

  it("posts bearer-authenticated logout and chat requests using chat_id", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(response({ ok: true }))
      .mockResolvedValueOnce(response({
        chat_id: "chat-one",
        reply: "A fictional reply.",
        sources: ["Returns guide"],
        ticket: null,
      }));
    await expect(logoutCustomer("fictional-token")).resolves.toEqual({ ok: true });
    await expect(postCustomerChat("fictional-token", { chat_id: "chat-one", message: "Hello" }))
      .resolves.toMatchObject({ chat_id: "chat-one", sources: ["Returns guide"] });
    expect(fetch).toHaveBeenNthCalledWith(1, `${apiBase}/api/logout`, expect.objectContaining({
      method: "POST",
      headers: expect.objectContaining({ Authorization: "Bearer fictional-token" }),
    }));
    expect(fetch).toHaveBeenNthCalledWith(2, `${apiBase}/api/chat`, expect.objectContaining({
      method: "POST",
      headers: expect.objectContaining({ Authorization: "Bearer fictional-token" }),
      body: JSON.stringify({ chat_id: "chat-one", message: "Hello" }),
    }));
  });

  it("gets actual customer ticket records with the customer bearer token", async () => {
    const result = { tickets: [{ ticket_id: "T-TEST-01", status: "open", summary: "Fictional summary" }] };
    vi.mocked(fetch).mockResolvedValueOnce(response(result));
    await expect(getCustomerTickets("fictional-token")).resolves.toEqual(result);
    expect(fetch).toHaveBeenCalledWith(`${apiBase}/api/tickets`, expect.objectContaining({
      headers: expect.objectContaining({ Authorization: "Bearer fictional-token" }),
      cache: "no-store",
    }));
  });

  it("keeps authentication, validation, rate limit and server errors safe", async () => {
    for (const [status, message] of [
      [401, "Wrong customer ID or digits."],
      [422, "The request could not be validated. Check the information and try again."],
      [429, "Too many failed attempts. Try again later."],
      [500, "The support service could not complete that request."],
    ] as const) {
      vi.mocked(fetch).mockResolvedValueOnce(response({ detail: "private diagnostic with fictional PII" }, status));
      await expect(loginCustomer({ customer_id: "C-TEST-01", last4: "0000" }))
        .rejects.toMatchObject({ name: "CustomerApiError", status, message });
    }
  });

  it("fails safely on network and missing base URL without exposing backend details", async () => {
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("private network diagnostic"));
    await expect(getCustomerTickets("fictional-token")).rejects.toThrow("The support service could not be reached.");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");
    await expect(postCustomerChat("fictional-token", { chat_id: "chat-one", message: "Hello" }))
      .rejects.toThrow("The support API URL is not configured.");
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
