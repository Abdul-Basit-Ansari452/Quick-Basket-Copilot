import { createElement } from "react";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type ChatPage = () => React.JSX.Element;
const pageModules = import.meta.glob("../app/chat/page.tsx");
async function renderChat(): Promise<void> {
  const loader = pageModules["../app/chat/page.tsx"];
  if (!loader) throw new Error("Expected customer chat page at app/chat/page.tsx");
  const page = (await loader()) as { default: ChatPage };
  render(createElement(page.default));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
    thread_id: "thread-demo-1", status: "completed",
    reply: "Order QB-1005 is on the way.", approval: null,
  }), { status: 200, headers: { "Content-Type": "application/json" } })));
});

describe("customer chat page", () => {
  it("creates a thread and sends a message to the agent", async () => {
    await renderChat();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Where is QB-1005?");
    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(await screen.findByText("Where is QB-1005?")).toBeInTheDocument();
    expect(await screen.findByText("Order QB-1005 is on the way.")).toBeInTheDocument();
    const chatCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/chat"));
    expect(JSON.parse(String((chatCall?.[1] as RequestInit).body))).toMatchObject({
      thread_id: expect.any(String), message: "Where is QB-1005?",
    });
  });

  it("keeps thread_id across messages in the same conversation", async () => {
    await renderChat();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "First question");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await user.type(await screen.findByRole("textbox", { name: /message/i }), "Follow-up");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(screen.getByText("Follow-up")).toBeInTheDocument());
    const chatCalls = vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/chat"));
    const threadIds = chatCalls.map(([, init]) => JSON.parse(String((init as RequestInit).body)).thread_id);
    expect(threadIds).toHaveLength(2);
    expect(threadIds[0]).toBe(threadIds[1]);
  });

  it("starts a new conversation and clears the active messages", async () => {
    await renderChat();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Earlier message");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await screen.findByText("Order QB-1005 is on the way.");
    const firstCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/chat"));
    const firstThread = JSON.parse(String((firstCall?.[1] as RequestInit).body)).thread_id;
    await user.click(screen.getByRole("button", { name: /new chat/i }));
    expect(screen.queryByText("Earlier message")).not.toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "New conversation");
    await user.click(screen.getByRole("button", { name: /send/i }));
    const chatCalls = vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/chat"));
    const secondThread = JSON.parse(String((chatCalls[1]?.[1] as RequestInit).body)).thread_id;
    expect(secondThread).not.toBe(firstThread);
  });

  it("shows loading while a chat request is pending", async () => {
    await renderChat();
    let release: ((value: Response) => void) | undefined;
    vi.mocked(fetch).mockImplementationOnce(() => new Promise((resolve) => { release = resolve; }));
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Please check");
    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(screen.getByRole("status")).toBeInTheDocument();
    release?.(new Response(JSON.stringify({ thread_id: "thread-demo-1", status: "completed", reply: "Done", approval: null })));
  });

  it("shows a clear error and keeps the failed message available to retry", async () => {
    await renderChat();
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("offline"));
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Check QB-1005");
    await user.click(screen.getByRole("button", { name: /send/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /message/i })).toHaveValue("Check QB-1005");
  });

  it("does not add a second customer bubble when retrying the same failed message", async () => {
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("offline"));
    vi.mocked(fetch).mockResolvedValueOnce(new Response(JSON.stringify({
      thread_id: "thread-demo-1", status: "completed",
      reply: "Order QB-1005 is on the way.", approval: null,
    }), { status: 200, headers: { "Content-Type": "application/json" } }));
    await renderChat();
    const user = userEvent.setup();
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
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("offline"));
    await renderChat();
    expect(screen.queryByText(/^Online$/)).not.toBeInTheDocument();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Check QB-1005");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await screen.findByRole("alert");
    expect(screen.getByText("Service unavailable")).toBeInTheDocument();
  });

  it("shows pending staff-review status without displaying refund details", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(new Response(JSON.stringify({
      thread_id: "thread-demo-1", status: "approval_required", reply: null,
      approval: { interrupt_id: "interrupt-1", tool: "issue_refund", args: { sku: "G-201" }, description: "Review" },
    }), { status: 200 }));
    await renderChat();
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: /message/i }), "Refund this");
    await user.click(screen.getByRole("button", { name: /send/i }));
    await screen.findByText(/waiting for staff review/i);
    expect(screen.getByText(/waiting for staff review/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /approve/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /reject/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/G-201/)).not.toBeInTheDocument();
  });

  it("never exposes staff decision controls on the customer page", async () => {
    await renderChat();
    expect(screen.queryByRole("button", { name: /approve refund/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /reject refund/i })).not.toBeInTheDocument();
  });

  it("provides a labelled conversation landmark and sends with the keyboard shortcut", async () => {
    await renderChat();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /conversation/i })).toBeInTheDocument();
    const input = screen.getByRole("textbox", { name: /message/i });
    const user = userEvent.setup();
    await user.type(input, "Keyboard support check");
    await user.keyboard("{Control>}{Enter}{/Control}");
    expect(await screen.findByText("Order QB-1005 is on the way.")).toBeInTheDocument();
  });
});
