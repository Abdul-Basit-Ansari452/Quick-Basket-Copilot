import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ChatPage from "../app/chat/page";
import TicketsPage from "../app/tickets/page";
import { CustomerSessionProvider } from "../lib/customer-session";

const apiBase = "http://127.0.0.1:8000";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

async function renderChat(): Promise<void> {
  render(
    <CustomerSessionProvider>
      <ChatPage />
    </CustomerSessionProvider>,
  );
}

async function renderTickets(): Promise<void> {
  render(
    <CustomerSessionProvider>
      <TicketsPage />
    </CustomerSessionProvider>,
  );
}

async function signInCurrentCustomer(heading: RegExp = /how can we help/i): Promise<void> {
  const user = userEvent.setup();
  await user.type(screen.getByRole("textbox", { name: /customer id/i }), "C-TEST-01");
  await user.type(screen.getByRole("textbox", { name: /last four phone digits/i }), "1234");
  await user.click(screen.getByRole("button", { name: /log in/i }));
  await screen.findByRole("heading", { name: heading });
}

async function renderAuthenticatedChat(): Promise<void> {
  await renderChat();
  await signInCurrentCustomer();
}

async function sendCurrentChatMessage(message: string): Promise<void> {
  const user = userEvent.setup();
  await user.type(await screen.findByRole("textbox", { name: /message/i }), message);
  await user.click(screen.getByRole("button", { name: /send/i }));
}

function sourceFiles(directory: string): string[] {
  return readdirSync(directory).flatMap((entry) => {
    const path = join(directory, entry);
    return statSync(path).isDirectory() ? sourceFiles(path) : [path];
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", apiBase);
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/api/login")) return jsonResponse({
      token: "customer-test-session",
      customer_id: "C-TEST-01",
      name: "Fictional Customer",
    });
    if (url.endsWith("/api/logout")) return jsonResponse({ ok: true });
    if (url.endsWith("/api/tickets")) return jsonResponse({ tickets: [] });
    return jsonResponse({
      chat_id: "chat-red-1",
      reply: "I can help with that QuickBasket question.",
      sources: [],
      ticket: null,
    });
  }));
});

describe("Phase 2 Feature 7 customer web UI RED tests", () => {
  it("W1 AC-W1 renders accessible customer ID and last-four sign-in fields", async () => {
    await renderChat();
    expect(screen.getByRole("heading", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /customer id/i })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /last four/i })).toBeInTheDocument();
  });

  it("W1 AC-W1 shows the same generic customer login error for rejected credentials", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(
      { detail: "Wrong customer ID or digits." },
      401,
    ));
    await renderChat();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /customer id/i }), "C-TEST");
    await user.type(screen.getByRole("textbox", { name: /last four/i }), "0000");
    await user.click(screen.getByRole("button", { name: /log in/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/wrong customer id or digits/i);
    expect(screen.queryByText(/customer id is invalid/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/phone digits are invalid/i)).not.toBeInTheDocument();
  });

  it("W2 AC-W2 renders sent messages, assistant replies, and an announced in-flight state", async () => {
    await renderAuthenticatedChat();
    let release: ((value: Response) => void) | undefined;
    vi.mocked(fetch).mockImplementationOnce(() => new Promise((resolve) => { release = resolve; }));
    await sendCurrentChatMessage("Where is my delivery?");
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /send/i })).toBeDisabled();
    release?.(jsonResponse({
      chat_id: "chat-red-1",
      reply: "Your delivery is being checked.",
      sources: [],
      ticket: null,
    }));
    expect(await screen.findByText("Your delivery is being checked.")).toBeInTheDocument();
    expect(screen.getByText("Where is my delivery?")).toBeInTheDocument();
  });

  it("W2 AC-W2 reuses one chat_id for consecutive authenticated customer messages", async () => {
    await renderAuthenticatedChat();
    await sendCurrentChatMessage("First question");
    await sendCurrentChatMessage("Follow-up question");
    const chatCalls = vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/api/chat"));
    expect(chatCalls).toHaveLength(2);
    const chatIds = chatCalls.map(([, init]) => JSON.parse(String((init as RequestInit).body)).chat_id);
    expect(chatIds[0]).toEqual(expect.any(String));
    expect(chatIds[1]).toBe(chatIds[0]);
  });

  it("W3 AC-W3 displays exact knowledge-base source references under the answer", async () => {
    await renderAuthenticatedChat();
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({
      chat_id: "chat-red-1",
      reply: "Fresh items follow the listed return policy.",
      sources: ["Refund policy › Fresh items"],
      ticket: null,
    }));
    await sendCurrentChatMessage("Can I return a fresh item?");
    const answer = await screen.findByText("Fresh items follow the listed return policy.");
    expect(answer.closest("article")).toHaveTextContent("Refund policy › Fresh items");
  });

  it("W4 AC-W4 renders a returned ticket number and status without deriving them from reply text", async () => {
    await renderAuthenticatedChat();
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({
      chat_id: "chat-red-1",
      reply: "I have sent this to the support team.",
      sources: [],
      ticket: { ticket_id: "T-RED-0001", status: "open" },
    }));
    await sendCurrentChatMessage("Please ask the team to help.");
    const conversation = screen.getByRole("region", { name: /conversation/i });
    expect(await within(conversation).findByText("T-RED-0001")).toBeInTheDocument();
    expect(within(conversation).getByText(/status:\s*open/i)).toBeInTheDocument();
  });

  it("W5 AC-W5 provides a My tickets view for actual customer ticket records", async () => {
    vi.mocked(fetch).mockImplementation(async (input: RequestInfo | URL) => {
      if (String(input) === `${apiBase}/api/login`) {
        return jsonResponse({ token: "customer-test-session", customer_id: "C-TEST-01", name: "Fictional Customer" });
      }
      if (String(input) === `${apiBase}/api/tickets`) {
        return jsonResponse({ tickets: [{
          ticket_id: "T-RED-0002",
          status: "waiting_on_customer",
          summary: "A fictional ticket summary",
          staff_reply: "A fictional staff reply",
        }] });
      }
      return jsonResponse({ chat_id: "chat-red-1", reply: "Ready.", sources: [], ticket: null });
    });
    await renderTickets();
    await signInCurrentCustomer(/my tickets/i);
    expect(await screen.findByRole("heading", { name: /my tickets/i })).toBeInTheDocument();
    expect(screen.getByText("T-RED-0002")).toBeInTheDocument();
    expect(screen.getByText(/status:\s*waiting_on_customer/i)).toBeInTheDocument();
    expect(screen.getByText("A fictional staff reply")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith(`${apiBase}/api/tickets`, expect.any(Object));
  });

  it("W5 AC-W5 protects the customer ticket route until backend sign-in succeeds", async () => {
    await renderTickets();
    expect(screen.getByRole("heading", { name: /sign in/i })).toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("W5 AC-W5 announces ticket loading and then renders the returned records", async () => {
    let release: ((value: Response) => void) | undefined;
    vi.mocked(fetch).mockImplementation(async (input: RequestInfo | URL) => {
      if (String(input) === `${apiBase}/api/login`) {
        return jsonResponse({ token: "customer-test-session", customer_id: "C-TEST-01", name: "Fictional Customer" });
      }
      if (String(input) === `${apiBase}/api/tickets`) {
        return new Promise((resolve) => { release = resolve; });
      }
      return jsonResponse({ ok: true });
    });
    await renderTickets();
    await signInCurrentCustomer(/my tickets/i);
    expect(screen.getByRole("status")).toHaveTextContent(/loading your tickets/i);
    release?.(jsonResponse({ tickets: [{ ticket_id: "T-RED-0003", status: "open", summary: "Loading resolved" }] }));
    expect(await screen.findByText("T-RED-0003")).toBeInTheDocument();
  });

  it.each(["empty", "error"] as const)(
    "W5 AC-W5 shows a distinct customer ticket %s state",
    async (state) => {
      vi.mocked(fetch).mockImplementation(async (input: RequestInfo | URL) => {
        if (String(input) === `${apiBase}/api/login`) {
          return jsonResponse({ token: "customer-test-session", customer_id: "C-TEST-01", name: "Fictional Customer" });
        }
        if (String(input) === `${apiBase}/api/tickets`) {
          return state === "empty"
            ? jsonResponse({ tickets: [] })
            : jsonResponse({ detail: "A private backend diagnostic" }, 500);
        }
        return jsonResponse({ chat_id: "chat-red-1", reply: "Ready.", sources: [], ticket: null });
      });
      await renderTickets();
      await signInCurrentCustomer(/my tickets/i);
      if (state === "empty") {
        expect(await screen.findByText(/no tickets/i)).toBeInTheDocument();
      } else {
        expect(await screen.findByRole("alert")).toBeInTheDocument();
        expect(screen.queryByText("A private backend diagnostic")).not.toBeInTheDocument();
      }
    },
  );

  it("W6 AC-W6 sends the Talk to a person action through the customer chat flow", async () => {
    await renderAuthenticatedChat();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /talk to a person/i }));
    await waitFor(() => {
      const call = vi.mocked(fetch).mock.calls.find(([url]) => String(url) === `${apiBase}/api/chat`);
      expect(call).toBeDefined();
      const body = JSON.parse(String((call?.[1] as RequestInit | undefined)?.body));
      expect(body.chat_id).toEqual(expect.any(String));
      expect(body.message).toMatch(/talk to a person/i);
    });
    expect(screen.queryByRole("button", { name: /approve|reject/i })).not.toBeInTheDocument();
  });

  it("W7 AC-W7 starts a fresh customer chat and clears the previous conversation", async () => {
    await renderAuthenticatedChat();
    await sendCurrentChatMessage("A message from the prior chat");
    await screen.findByText("I can help with that QuickBasket question.");
    const firstCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/chat"));
    const firstBody = firstCall ? JSON.parse(String((firstCall[1] as RequestInit).body)) : {};
    const firstChatId = firstBody.chat_id ?? firstBody.thread_id;
    await userEvent.setup().click(screen.getByRole("button", { name: /new chat/i }));
    expect(screen.queryByText("A message from the prior chat")).not.toBeInTheDocument();
    await sendCurrentChatMessage("A message from the new chat");
    const chatCalls = vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/chat"));
    const nextBody = JSON.parse(String((chatCalls[1]?.[1] as RequestInit).body));
    const nextChatId = nextBody.chat_id ?? nextBody.thread_id;
    expect(nextChatId).not.toBe(firstChatId);
  });

  it("W7 AC-W7 logs the customer out and removes the protected chat view", async () => {
    await renderAuthenticatedChat();
    await userEvent.setup().click(screen.getByRole("button", { name: /log out/i }));
    expect(fetch).toHaveBeenCalledWith(`${apiBase}/api/logout`, expect.objectContaining({
      method: "POST",
      headers: expect.objectContaining({ Authorization: expect.stringMatching(/^Bearer /) }),
    }));
    expect(await screen.findByRole("heading", { name: /sign in/i })).toBeInTheDocument();
  });

  it("W8 AC-W8 sends authenticated chat requests only to the configured customer API route", async () => {
    await renderAuthenticatedChat();
    await sendCurrentChatMessage("Please check my order.");
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    const [url, init] = vi.mocked(fetch).mock.calls.find(([input]) => String(input) === `${apiBase}/api/chat`) as [string, RequestInit];
    expect(url).toBe(`${apiBase}/api/chat`);
    expect(init.method).toBe("POST");
    expect(init.headers).toMatchObject({ Authorization: "Bearer customer-test-session" });
    const body = JSON.parse(String(init.body));
    expect(body.chat_id).toEqual(expect.any(String));
    expect(body.message).toBe("Please check my order.");
  });

  it("W8 AC-W8 keeps service credentials out of browser application source", () => {
    const roots = [join(process.cwd(), "app"), join(process.cwd(), "components"), join(process.cwd(), "lib")];
    const source = roots.flatMap(sourceFiles)
      .filter((path) => /\.(?:ts|tsx|js|jsx|css)$/.test(path))
      .map((path) => readFileSync(path, "utf8"))
      .join("\n");
    expect(source).not.toMatch(/(?:OPENAI_API_KEY|PINECONE_API_KEY|DATABASE_URL)\s*=/);
    const envExample = readFileSync(join(process.cwd(), ".env.example"), "utf8");
    expect(envExample).toContain("NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000");
    expect(envExample).not.toMatch(/(?:OPENAI_API_KEY|PINECONE_API_KEY|DATABASE_URL|PASSWORD|TOKEN)\s*=/i);
  });

  it("D1 AC-D1 uses all approved indigo and violet design tokens", () => {
    const css = readFileSync(join(process.cwd(), "app/globals.css"), "utf8");
    for (const token of ["#6366F1", "#8B5CF6", "#0F172A", "#F1F5F9", "#FFFFFF", "#EDE9FE", "#1E293B"]) {
      expect(css).toContain(token);
    }
  });

  it("D2 AC-D2 exposes accessible responsive navigation on a phone-sized viewport", async () => {
    await renderChat();
    const openNavigation = screen.getByRole("button", { name: /open navigation/i });
    expect(openNavigation).toHaveAttribute("aria-expanded", "false");
    await userEvent.setup().click(openNavigation);
    const mobileNavigation = screen.getByRole("navigation", { name: /mobile/i });
    expect(mobileNavigation).toBeInTheDocument();
    expect(within(mobileNavigation).getByRole("link", { name: /customer chat/i })).toBeInTheDocument();
  });

  it("D3 AC-D3 distinguishes a failed request from an empty conversation and preserves the draft", async () => {
    await renderAuthenticatedChat();
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("offline"));
    const user = userEvent.setup();
    const message = "A fictional customer support question";
    await user.type(await screen.findByRole("textbox", { name: /message/i }), message);
    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /message/i })).toHaveValue(message);
    expect(screen.queryByText(/no tickets|no refunds/i)).not.toBeInTheDocument();
  });

  it("D4 AC-D4 keeps chat controls labelled and announces conversation updates", async () => {
    await renderAuthenticatedChat();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /conversation/i })).toHaveAttribute("aria-live", "polite");
    expect(screen.getByRole("textbox", { name: /message/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /send/i })).toBeInTheDocument();
  });

  it("D5 AC-D5 shows returned refund-related answer text without inventing structured refund data", async () => {
    await renderAuthenticatedChat();
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({
      chat_id: "chat-red-1",
      reply: "The refund request was refused by the existing refund rules.",
      sources: [],
      ticket: null,
    }));
    await sendCurrentChatMessage("Can you refund this item?");
    expect(await screen.findByText("The refund request was refused by the existing refund rules.")).toBeInTheDocument();
    expect(screen.queryByText(/refund status|refund number|settlement/i)).not.toBeInTheDocument();
  });

  it("W6 AC-W6 keeps staff approval controls and staff navigation out of customer chat", async () => {
    await renderAuthenticatedChat();
    expect(screen.queryByRole("button", { name: /approve|reject/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /staff workspace/i })).not.toBeInTheDocument();
  });
});
