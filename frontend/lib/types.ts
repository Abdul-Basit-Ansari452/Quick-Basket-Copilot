export type ChatRequest = {
  thread_id: string;
  message: string;
};

export type ApprovalRequest = {
  thread_id: string;
  decision: "approve" | "reject";
  reason: string;
};

export type ApprovalDetails = {
  interrupt_id: string;
  tool: string;
  args: Record<string, unknown>;
  description: string;
};

export type ChatResponse = {
  thread_id: string;
  status: "completed" | "approval_required";
  reply: string | null;
  approval: ApprovalDetails | null;
};

export type PendingApproval = {
  thread_id: string;
  approval: ApprovalDetails;
};

export type Ticket = {
  ticket_id: string;
  summary: string;
  category: string;
  priority: string;
  order_id: string | null;
};

export type Refund = {
  refund_id: string;
  order_id: string;
  sku: string;
  reason: string;
  amount: number;
};

export type LogSummary = {
  messages_in: number;
  messages_out: number;
  tool_calls: number;
  tool_errors: number;
  blocked: number;
  refunds_approved: number;
  refunds_rejected: number;
  errors: number;
};
