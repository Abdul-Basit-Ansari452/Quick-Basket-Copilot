import type {
  CustomerChatRequest,
  CustomerChatResponse,
  CustomerLoginRequest,
  CustomerLoginResponse,
  CustomerLogoutResponse,
  CustomerTicketsResponse,
} from "@/lib/customer-types";

export class CustomerApiError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = "CustomerApiError";
    this.status = status;
  }
}

function apiBaseUrl(): string {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!baseUrl) {
    throw new CustomerApiError("The support API URL is not configured.");
  }
  return baseUrl.replace(/\/+$/, "");
}

function safeErrorMessage(status: number, operation: "login" | "session" | "request"): string {
  if (status === 401 && operation === "login") return "Wrong customer ID or digits.";
  if (status === 401) return "Your customer session has expired. Please sign in again.";
  if (status === 403) return "This customer action is not available for this session.";
  if (status === 429 && operation === "login") return "Too many failed attempts. Try again later.";
  if (status === 429) return "You have sent too many messages. Please wait a little and try again.";
  if (status === 422) return "The request could not be validated. Check the information and try again.";
  return "The support service could not complete that request.";
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  operation: "login" | "session" | "request" = "request",
): Promise<T> {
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
    throw new CustomerApiError("The support service could not be reached.");
  }

  if (!response.ok) {
    throw new CustomerApiError(safeErrorMessage(response.status, operation), response.status);
  }

  try {
    return await response.json() as T;
  } catch {
    throw new CustomerApiError("The support service returned an unreadable response.", response.status);
  }
}

function withBearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

export function loginCustomer(body: CustomerLoginRequest): Promise<CustomerLoginResponse> {
  return request<CustomerLoginResponse>("/api/login", {
    method: "POST",
    body: JSON.stringify(body),
  }, "login");
}

export function logoutCustomer(token: string): Promise<CustomerLogoutResponse> {
  return request<CustomerLogoutResponse>("/api/logout", {
    method: "POST",
    headers: withBearer(token),
  }, "session");
}

export function postCustomerChat(token: string, body: CustomerChatRequest): Promise<CustomerChatResponse> {
  return request<CustomerChatResponse>("/api/chat", {
    method: "POST",
    headers: withBearer(token),
    body: JSON.stringify(body),
  });
}

export function getCustomerTickets(token: string): Promise<CustomerTicketsResponse> {
  return request<CustomerTicketsResponse>("/api/tickets", {
    headers: withBearer(token),
  });
}
