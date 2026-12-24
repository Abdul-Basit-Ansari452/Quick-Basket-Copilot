import { useState } from "react";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import ChatPage from "@/app/chat/page";
import TicketsPage from "@/app/tickets/page";
import { CustomerSessionProvider } from "@/lib/customer-session";

function response(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
}

async function renderChat() {
  render(
    <CustomerSessionProvider>
      <ChatPage />
    </CustomerSessionProvider>,
  );
  const user = userEvent.setup();
  await user.type(screen.getByRole("textbox", { name: /customer id/i }), "C-TEST-01");
  await user.type(screen.getByRole("textbox", { name: /last four phone digits/i }), "1234");
  await user.click(screen.getByRole("button", { name: /log in/i }));
  await screen.findByRole("heading", { name: /how can we help/i });
  return user;
}

function CustomerRouteSwitch() {
  const [showTickets, setShowTickets] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setShowTickets((visible) => !visible)}>
        {showTickets ? "Back to chat" : "Open my tickets"}
      </button>
      {showTickets ? <TicketsPage /> : <ChatPage />}
    </>
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/api/login")) {
      return response({ token: "fictional-customer-token", customer_id: "C-TEST-01", name: "Fictional Customer" });
    }
    if (url.endsWith("/api/logout")) return response({ ok: true });
    if (url.endsWith("/api/tickets")) return response({ tickets: [] });
    return response({ chat_id: "chat-demo-1", reply: "Order QB-1005 is on the way.", sources: [], ticket: null });
  }));
});

describe("customer chat page", () => {
  it("creates a chat and sends an authenticated message to the customer API", async () => {
    const user = await renderChat();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Where is QB-1005?");
    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(await screen.findByText("Where is QB-1005?")).toBeInTheDocument();
    expect(await screen.findByText("Order QB-1005 is on the way.")).toBeInTheDocument();
    const chatCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/api/chat"));
    expect(JSON.parse(String((chatCall?.[1] as RequestInit).body))).toMatchObject({
      chat_id: expect.any(String), message: "Where is QB-1005?",
    });
    expect((chatCall?.[1] as RequestInit).headers).toMatchObject({ Authorization: "Bearer fictional-customer-token" });
  });

  it("keeps chat_id across messages in the same conversation", async () => {
    const user = await renderChat();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "First question");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await user.type(await screen.findByRole("textbox", { name: /message/i }), "Follow-up");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(screen.getByText("Follow-up")).toBeInTheDocument());
    const chatCalls = vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/api/chat"));
    const chatIds = chatCalls.map(([, init]) => JSON.parse(String((init as RequestInit).body)).chat_id);
    expect(chatIds).toHaveLength(2);
    expect(chatIds[0]).toBe(chatIds[1]);
  });

  it("preserves the active chat and memory while navigating to My tickets and back", async () => {
    render(
      <CustomerSessionProvider>
        <CustomerRouteSwitch />
      </CustomerSessionProvider>,
    );
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /customer id/i }), "C-TEST-01");
    await user.type(screen.getByRole("textbox", { name: /last four phone digits/i }), "1234");
    await user.click(screen.getByRole("button", { name: /log in/i }));
    await screen.findByRole("heading", { name: /how can we help/i });

    await user.type(screen.getByRole("textbox", { name: /message/i }), "First question");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await screen.findByText("Order QB-1005 is on the way.");
    const firstCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/api/chat"));
    const firstChatId = JSON.parse(String((firstCall?.[1] as RequestInit).body)).chat_id;

    await user.click(screen.getByRole("button", { name: "Open my tickets" }));
    await screen.findByRole("heading", { name: /my tickets/i });
    await user.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(await screen.findByText("First question")).toBeInTheDocument();
    expect(screen.getByText("Order QB-1005 is on the way.")).toBeInTheDocument();

    await user.type(screen.getByRole("textbox", { name: /message/i }), "Follow-up after tickets");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(screen.getByText("Follow-up after tickets")).toBeInTheDocument());
    const chatCalls = vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/api/chat"));
    const chatIds = chatCalls.map(([, init]) => JSON.parse(String((init as RequestInit).body)).chat_id);
    expect(chatIds).toEqual([firstChatId, firstChatId]);
  });

  it("starts a new chat and clears the active messages", async () => {
    const user = await renderChat();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Earlier message");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await screen.findByText("Order QB-1005 is on the way.");
    const firstCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/api/chat"));
    const firstChatId = JSON.parse(String((firstCall?.[1] as RequestInit).body)).chat_id;
    await user.click(screen.getByRole("button", { name: /new chat/i }));
    expect(screen.queryByText("Earlier message")).not.toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "New conversation");
    await user.click(screen.getByRole("button", { name: /send/i }));
    const chatCalls = vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/api/chat"));
    const secondChatId = JSON.parse(String((chatCalls[1]?.[1] as RequestInit).body)).chat_id;
    expect(secondChatId).not.toBe(firstChatId);
  });

  it("shows loading while a customer chat request is pending", async () => {
    const user = await renderChat();
    let release: ((value: Response) => void) | undefined;
    vi.mocked(fetch).mockImplementationOnce(() => new Promise((resolve) => { release = resolve; }));
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Please check");
    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(screen.getByRole("status")).toBeInTheDocument();
    release?.(response({ chat_id: "chat-demo-1", reply: "Done", sources: [], ticket: null }));
  });

  it("shows a safe error and keeps a failed customer message available to retry", async () => {
    const user = await renderChat();
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("offline"));
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Check QB-1005");
    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /message/i })).toHaveValue("Check QB-1005");
  });

  it("does not add a second customer bubble when retrying the same failed message", async () => {
    const user = await renderChat();
    vi.mocked(fetch)
      .mockRejectedValueOnce(new TypeError("offline"))
      .mockResolvedValueOnce(response({ chat_id: "chat-demo-1", reply: "Order QB-1005 is on the way.", sources: [], ticket: null }));
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Check QB-1005");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await screen.findByRole("alert");
    const conversation = screen.getByRole("region", { name: /conversation/i });
    expect(within(conversation).getAllByText("Check QB-1005")).toHaveLength(1);

    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(await screen.findByText("Order QB-1005 is on the way.")).toBeInTheDocument();
    expect(within(conversation).getAllByText("Check QB-1005")).toHaveLength(1);
  });

  it("shows unavailable instead of online when the backend request fails", async () => {
    const user = await renderChat();
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("offline"));
    expect(screen.queryByText(/^Online$/)).not.toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Check QB-1005");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await screen.findByRole("alert");
    expect(screen.getByText("Service unavailable")).toBeInTheDocument();
  });

  it("renders the returned ticket projection without refund details or staff decisions", async () => {
    const user = await renderChat();
    vi.mocked(fetch).mockResolvedValueOnce(response({
      chat_id: "chat-demo-1",
      reply: "A support ticket was created for this request.",
      sources: [],
      ticket: { ticket_id: "T-TEST-01", status: "open" },
    }));
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Refund this");
    await user.click(screen.getByRole("button", { name: /send/i }));
    const conversation = screen.getByRole("region", { name: /conversation/i });
    expect(await within(conversation).findByText("T-TEST-01")).toBeInTheDocument();
    expect(within(conversation).getByText(/status:\s*open/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /approve/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /reject/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/refund status|refund number|settlement/i)).not.toBeInTheDocument();
  });

  it("provides a labelled conversation landmark and uses the supported human handover message", async () => {
    const user = await renderChat();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /conversation/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /talk to a person/i }));
    await waitFor(() => {
      const call = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/api/chat"));
      expect(call).toBeDefined();
      expect(JSON.parse(String((call?.[1] as RequestInit).body)).message).toMatch(/talk to a person/i);
    });
  });
});
