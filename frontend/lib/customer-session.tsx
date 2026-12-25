"use client";

import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

import { loginCustomer, logoutCustomer } from "@/lib/customer-api";
import type { CustomerConversationMessage, CustomerLoginRequest, CustomerLoginResponse } from "@/lib/customer-types";

export type CustomerSession = CustomerLoginResponse;

type CustomerSessionContextValue = {
  session: CustomerSession | null;
  login: (credentials: CustomerLoginRequest) => Promise<CustomerSession>;
  logout: () => Promise<void>;
  chatId: string | null;
  messages: CustomerConversationMessage[];
  ensureChatId: () => string;
  startNewChat: () => string;
  clearConversation: () => void;
  appendConversationMessage: (token: string, message: CustomerConversationMessage) => void;
};

const CustomerSessionContext = createContext<CustomerSessionContextValue | null>(null);

export function CustomerSessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<CustomerSession | null>(null);
  const sessionRef = useRef<CustomerSession | null>(null);
  const [chatId, setChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<CustomerConversationMessage[]>([]);

  const createChatId = useCallback(() => {
    if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
    return `chat-${Date.now()}-${Math.random().toString(36).slice(2)}`;
  }, []);

  const login = useCallback(async (credentials: CustomerLoginRequest) => {
    const authenticated = await loginCustomer(credentials);
    sessionRef.current = authenticated;
    setSession(authenticated);
    setChatId(null);
    setMessages([]);
    return authenticated;
  }, []);

  const logout = useCallback(async () => {
    const token = session?.token;
    sessionRef.current = null;
    setSession(null);
    setChatId(null);
    setMessages([]);
    if (token) await logoutCustomer(token);
  }, [session?.token]);

  const ensureChatId = useCallback(() => {
    if (chatId) return chatId;
    const created = createChatId();
    setChatId(created);
    return created;
  }, [chatId, createChatId]);

  const startNewChat = useCallback(() => {
    const created = createChatId();
    setChatId(created);
    setMessages([]);
    return created;
  }, [createChatId]);

  const clearConversation = useCallback(() => {
    setChatId(null);
    setMessages([]);
  }, []);

  const appendConversationMessage = useCallback((token: string, message: CustomerConversationMessage) => {
    if (sessionRef.current?.token !== token) return;
    setMessages((current) => [...current, message]);
  }, []);

  const value = useMemo(() => ({
    session,
    login,
    logout,
    chatId,
    messages,
    ensureChatId,
    startNewChat,
    clearConversation,
    appendConversationMessage,
  }), [session, login, logout, chatId, messages, ensureChatId, startNewChat, clearConversation, appendConversationMessage]);
  return <CustomerSessionContext.Provider value={value}>{children}</CustomerSessionContext.Provider>;
}

export function useCustomerSession(): CustomerSessionContextValue {
  const value = useContext(CustomerSessionContext);
  if (!value) throw new Error("CustomerSessionProvider is required for customer routes.");
  return value;
}
