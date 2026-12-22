import { createElement } from "react";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type StaffPage = () => React.JSX.Element;
const pageModules = import.meta.glob("../app/staff/page.tsx");
let scriptedApprovalResponse: unknown = null;
async function renderStaff(): Promise<void> {
  const loader = pageModules["../app/staff/page.tsx"];
  if (!loader) throw new Error("Expected staff dashboard at app/staff/page.tsx");
  const page = (await loader()) as { default: StaffPage };
  render(createElement(page.default));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

beforeEach(() => {
  scriptedApprovalResponse = null;
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
  const pending = [{
    thread_id: "thread-demo-1",
    approval: {
      interrupt_id: "interrupt-1", tool: "issue_refund",
      args: { order_id: "QB-1001", sku: "G-201", reason: "damaged" },
      description: "Staff review required.",
    },
  }];
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/approve")) {
      return new Response(JSON.stringify(scriptedApprovalResponse ?? {
        thread_id: "thread-demo-1", status: "completed", reply: "Refund approved.", approval: null,
      }), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    if (url.endsWith("/approvals")) {
      return new Response(JSON.stringify(pending), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    const body = url.endsWith("/tickets") ? [{
      ticket_id: "T-0001", summary: "Order follow-up", category: "order_status",
      priority: "normal", order_id: "QB-1005",
    }] : url.endsWith("/refunds") ? [{
      refund_id: "RF-0001", order_id: "QB-1001", sku: "G-201", reason: "damaged", amount: 2350,
    }] : {
      messages_in: 4, messages_out: 3, tool_calls: 2, tool_errors: 0,
      blocked: 1, refunds_approved: 1, refunds_rejected: 0, errors: 0,
    };
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  }));
});

describe("staff dashboard", () => {
  it("displays observed pending refund requests with staff controls", async () => {
    await renderStaff();
    expect(screen.getByText(/pending refund approvals/i)).toBeInTheDocument();
  });

  it("loads pending approvals from the backend queue endpoint", async () => {
    await renderStaff();
    expect(await screen.findByText(/pending refund approvals/i)).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith("http://127.0.0.1:8000/approvals", expect.any(Object));
  });

  it.each(["approve", "reject"] as const)(
    "submits %s with a staff decision reason",
    async (decision) => {
      await renderStaff();
      const user = userEvent.setup();
      await user.type(await screen.findByRole("textbox", { name: /reason/i }), "Reviewed by staff");
      await user.click(screen.getByRole("button", { name: new RegExp(decision, "i") }));
      expect(fetch).toHaveBeenCalledWith(
        "http://127.0.0.1:8000/approve",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ thread_id: "thread-demo-1", decision, reason: "Reviewed by staff" }),
        }),
      );
    },
  );

  it("requires a staff reason before sending a refund decision", async () => {
    await renderStaff();
    await screen.findByText(/pending refund approvals/i);
    const action = await screen.findByRole("button", { name: /approve/i });
    expect(action).toBeDisabled();
    expect(fetch).not.toHaveBeenCalledWith(
      "http://127.0.0.1:8000/approve",
      expect.anything(),
    );
  });

  it("displays actual ticket records with category and priority", async () => {
    await renderStaff();
    expect(await screen.findByText("T-0001")).toBeInTheDocument();
    expect(await screen.findByText("order_status")).toBeInTheDocument();
    expect(await screen.findByText("normal")).toBeInTheDocument();
  });

  it("displays actual recorded refund fields without inventing settlement status", async () => {
    await renderStaff();
    expect(await screen.findByText("RF-0001")).toBeInTheDocument();
    expect(await screen.findByText("G-201")).toBeInTheDocument();
    expect(await screen.findByText("2350")).toBeInTheDocument();
    expect(screen.queryByText(/settled|processing/i)).not.toBeInTheDocument();
  });

  it("renders actual activity summary counters from the backend", async () => {
    await renderStaff();
    expect(await screen.findByText(/messages in/i)).toBeInTheDocument();
    expect(await screen.findByText("4")).toBeInTheDocument();
    expect(await screen.findByText(/refunds approved/i)).toBeInTheDocument();
  });

  it("shows an empty state when an endpoint returns an empty record array", async () => {
    vi.mocked(fetch).mockImplementation(async (input: RequestInfo | URL) => {
      const body = String(input).endsWith("/tickets") ? [] : [];
      return new Response(JSON.stringify(body), { status: 200 });
    });
    await renderStaff();
    expect(await screen.findByText(/no tickets/i)).toBeInTheDocument();
    expect(await screen.findByText(/no refunds/i)).toBeInTheDocument();
  });

  it("shows a section error when a backend request fails", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("offline"));
    await renderStaff();
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });

  it("shows loading while dashboard records are being fetched", async () => {
    vi.mocked(fetch).mockImplementation(() => new Promise(() => undefined));
    await renderStaff();
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("retains a second approval returned by the backend after a decision", async () => {
    scriptedApprovalResponse = {
      thread_id: "thread-demo-1", status: "approval_required", reply: null,
      approval: {
        interrupt_id: "interrupt-2", tool: "issue_refund",
        args: { order_id: "QB-1002", sku: "G-203", reason: "damaged" },
        description: "A second item needs separate review.",
      },
    };
    await renderStaff();
    const user = userEvent.setup();
    await user.type(await screen.findByRole("textbox", { name: /reason/i }), "Reviewed item one");
    await user.click(screen.getByRole("button", { name: /approve/i }));
    expect(await screen.findByText(/QB-1002/)).toBeInTheDocument();
    expect(screen.getByText("A second item needs separate review.")).toBeInTheDocument();
  });

  it("warns that staff approval is unauthenticated in this local demonstration", async () => {
    await renderStaff();
    expect(screen.getByText(/trusted local demonstration/i)).toBeInTheDocument();
    expect(screen.getByText(/not access-controlled/i)).toBeInTheDocument();
  });
});
