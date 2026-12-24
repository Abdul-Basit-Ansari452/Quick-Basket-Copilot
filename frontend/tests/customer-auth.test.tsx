import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import ChatPage from "@/app/chat/page";
import { CustomerSessionProvider } from "@/lib/customer-session";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderChatPage() {
  return render(
    <CustomerSessionProvider>
      <ChatPage />
    </CustomerSessionProvider>,
  );
}

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
  vi.stubGlobal("fetch", vi.fn());
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("customer sign-in and session", () => {
  it("W1 posts the supplied customer credentials and enters the returned customer workspace", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({
      token: "fictional-customer-session",
      customer_id: "C-TEST-01",
      name: "Fictional Customer",
    }));
    renderChatPage();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /customer id/i }), "C-TEST-01");
    await user.type(screen.getByRole("textbox", { name: /last four phone digits/i }), "1234");
    await user.click(screen.getByRole("button", { name: /log in/i }));

    expect(await screen.findByRole("heading", { name: /how can we help/i })).toBeInTheDocument();
    expect(screen.getByText(/welcome, fictional customer/i)).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith("http://127.0.0.1:8000/api/login", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ customer_id: "C-TEST-01", last4: "1234" }),
    }));
    expect(screen.queryByRole("link", { name: /staff workspace/i })).not.toBeInTheDocument();
  });

  it("W7 posts logout with the backend-issued token and clears the in-memory session", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse({ token: "fictional-customer-session", customer_id: "C-TEST-01", name: "Fictional Customer" }))
      .mockResolvedValueOnce(jsonResponse({ ok: true }));
    renderChatPage();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /customer id/i }), "C-TEST-01");
    await user.type(screen.getByRole("textbox", { name: /last four phone digits/i }), "1234");
    await user.click(screen.getByRole("button", { name: /log in/i }));
    await user.click(await screen.findByRole("button", { name: /log out/i }));

    expect(fetch).toHaveBeenNthCalledWith(2, "http://127.0.0.1:8000/api/logout", expect.objectContaining({
      method: "POST",
      headers: expect.objectContaining({ Authorization: "Bearer fictional-customer-session" }),
    }));
    expect(await screen.findByRole("heading", { name: /sign in to quickbasket/i })).toBeInTheDocument();
  });
});
