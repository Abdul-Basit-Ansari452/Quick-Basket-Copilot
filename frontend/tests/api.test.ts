import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type ResponseShape = {
  ok: boolean;
  status: number;
  json: () => Promise<unknown>;
};
type ApiClient = {
  postChat: (body: { thread_id: string; message: string }) => Promise<unknown>;
  postApproval: (body: { thread_id: string; decision: "approve" | "reject"; reason: string }) => Promise<unknown>;
  getApprovals: () => Promise<unknown>;
  getTickets: () => Promise<unknown>;
  getRefunds: () => Promise<unknown>;
  getLogSummary: () => Promise<unknown>;
};

const moduleLoaders = import.meta.glob("../lib/api.ts");
const loadApi = async (): Promise<ApiClient> => {
  const loader = moduleLoaders["../lib/api.ts"];
  if (!loader) throw new Error("Expected frontend API client at lib/api.ts");
  return (await loader()) as ApiClient;
};

const completedChat = {
  thread_id: "thread-demo-1",
  status: "completed",
  reply: "Order QB-1005 is on the way.",
  approval: null,
};
const pendingChat = {
  thread_id: "thread-demo-1",
  status: "approval_required",
  reply: null,
  approval: {
    interrupt_id: "interrupt-1",
    tool: "issue_refund",
    args: { order_id: "QB-1001", sku: "G-201", reason: "damaged" },
    description: "Staff review required.",
  },
};
const tickets = [{
  ticket_id: "T-0001", summary: "Order follow-up", category: "order_status",
  priority: "normal", order_id: "QB-1005",
}];
const approvals = [{
  thread_id: "thread-demo-1",
  approval: {
    interrupt_id: "interrupt-1", tool: "issue_refund",
    args: { order_id: "QB-1001", sku: "G-201", reason: "damaged" },
    description: "Staff review required.",
  },
}];
const refunds = [{
  refund_id: "RF-0001", order_id: "QB-1001", sku: "G-201",
  reason: "damaged", amount: 2350,
}];
const summary = {
  messages_in: 4, messages_out: 3, tool_calls: 2, tool_errors: 0,
  blocked: 1, refunds_approved: 1, refunds_rejected: 0, errors: 0,
};

function response(body: unknown, status = 200): ResponseShape {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

describe("FastAPI contract client", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => vi.unstubAllEnvs());

  it("API client posts chat with the exact thread_id and message contract", async () => {
    vi.mocked(fetch).mockResolvedValue(response(completedChat) as Response);
    const api = await loadApi();
    await expect(api.postChat({ thread_id: "thread-demo-1", message: "Where is QB-1005?" }))
      .resolves.toEqual(completedChat);
    expect(fetch).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/chat",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ thread_id: "thread-demo-1", message: "Where is QB-1005?" }),
      }),
    );
  });

  it.each(["approve", "reject"] as const)(
    "API client posts %s with thread, decision and reason to the existing approval route",
    async (decision) => {
      vi.mocked(fetch).mockResolvedValue(response(pendingChat) as Response);
      const api = await loadApi();
      const body = { thread_id: "thread-demo-1", decision, reason: "Reviewed by staff" };
      await expect(api.postApproval(body)).resolves.toEqual(pendingChat);
      expect(fetch).toHaveBeenCalledWith(
        "http://127.0.0.1:8000/approve",
        expect.objectContaining({ method: "POST", body: JSON.stringify(body) }),
      );
    },
  );

  it("API client returns actual ticket records from GET /tickets", async () => {
    vi.mocked(fetch).mockResolvedValue(response(tickets) as Response);
    const api = await loadApi();
    await expect(api.getTickets()).resolves.toEqual(tickets);
    expect(fetch).toHaveBeenCalledWith("http://127.0.0.1:8000/tickets", expect.any(Object));
  });

  it("API client returns actual pending approval records from GET /approvals", async () => {
    vi.mocked(fetch).mockResolvedValue(response(approvals) as Response);
    const api = await loadApi();
    await expect(api.getApprovals()).resolves.toEqual(approvals);
    expect(fetch).toHaveBeenCalledWith("http://127.0.0.1:8000/approvals", expect.any(Object));
  });

  it("API client returns recorded refund fields from GET /refunds", async () => {
    vi.mocked(fetch).mockResolvedValue(response(refunds) as Response);
    const api = await loadApi();
    await expect(api.getRefunds()).resolves.toEqual(refunds);
    expect(fetch).toHaveBeenCalledWith("http://127.0.0.1:8000/refunds", expect.any(Object));
  });

  it("API client returns the actual eight counters from GET /logs/summary", async () => {
    vi.mocked(fetch).mockResolvedValue(response(summary) as Response);
    const api = await loadApi();
    await expect(api.getLogSummary()).resolves.toEqual(summary);
    expect(fetch).toHaveBeenCalledWith("http://127.0.0.1:8000/logs/summary", expect.any(Object));
  });

  it.each([409, 422, 500])("API client reports HTTP %s errors without fabricated records", async (status) => {
    vi.mocked(fetch).mockResolvedValue(response({ detail: "Request failed" }, status) as Response);
    const api = await loadApi();
    await expect(api.getTickets()).rejects.toThrow();
  });

  it("API client reports network errors without fabricating records", async () => {
    const api = await loadApi();
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("network offline"));
    await expect(api.getRefunds()).rejects.toThrow();
  });

  it("API client reports a missing base URL as configuration instead of network failure", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");
    const api = await loadApi();
    await expect(api.postChat({ thread_id: "thread-demo-1", message: "Hello" }))
      .rejects.toMatchObject({ message: "The support API URL is not configured." });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("API requests use only the configured base URL and contain no model credentials", async () => {
    vi.mocked(fetch).mockResolvedValue(response(completedChat) as Response);
    const api = await loadApi();
    await api.postChat({ thread_id: "thread-demo-1", message: "Hello" });
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url.startsWith("http://127.0.0.1:8000/")).toBe(true);
    expect(JSON.stringify(init).toLowerCase()).not.toContain("openai_api_key");
    expect(JSON.stringify(init)).not.toMatch(/Bearer\s+[A-Za-z0-9_-]+/);
  });
});
