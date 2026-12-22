import type {
  ApprovalRequest,
  ChatRequest,
  ChatResponse,
  LogSummary,
  PendingApproval,
  Refund,
  Ticket,
} from "@/lib/types";

export class ApiError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function apiBaseUrl(): string {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!baseUrl) {
    throw new ApiError("The support API URL is not configured.");
  }
  return baseUrl.replace(/\/+$/, "");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const baseUrl = apiBaseUrl();
  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init.body ? { "Content-Type": "application/json" } : {}),
        ...init.headers,
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiError("The support service could not be reached.");
  }

  if (!response.ok) {
    const message = response.status === 409
      ? "This conversation has no pending staff decision. Refresh the approval list."
      : response.status === 422
        ? "The request could not be validated. Check the information and try again."
        : "The support service could not complete that request.";
    throw new ApiError(message, response.status);
  }

  try {
    return await response.json() as T;
  } catch {
    throw new ApiError("The support service returned an unreadable response.", response.status);
  }
}

export function postChat(body: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function postApproval(body: ApprovalRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/approve", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function getApprovals(): Promise<PendingApproval[]> {
  return request<PendingApproval[]>("/approvals");
}

export function getTickets(): Promise<Ticket[]> {
  return request<Ticket[]>("/tickets");
}

export function getRefunds(): Promise<Refund[]> {
  return request<Refund[]>("/refunds");
}

export function getLogSummary(): Promise<LogSummary> {
  return request<LogSummary>("/logs/summary");
}
