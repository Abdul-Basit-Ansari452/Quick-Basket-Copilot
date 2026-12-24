export type CustomerLoginRequest = {
  customer_id: string;
  last4: string;
};

export type CustomerLoginResponse = {
  token: string;
  customer_id: string;
  name: string;
};

export type CustomerLogoutResponse = {
  ok: boolean;
};

export type CustomerChatRequest = {
  chat_id: string;
  message: string;
};

export type CustomerTicketProjection = {
  ticket_id: string;
  status: string;
};

export type CustomerChatResponse = {
  chat_id: string;
  reply: string;
  sources: string[];
  ticket: CustomerTicketProjection | null;
};

export type CustomerTicket = {
  ticket_id: string;
  status: string;
  summary: string;
  staff_reply?: string | null;
};

export type CustomerTicketsResponse = {
  tickets: CustomerTicket[];
};

export type CustomerConversationMessage = {
  id: string;
  role: "customer" | "assistant";
  content: string;
  sources?: string[];
  ticket?: CustomerTicketProjection | null;
};
