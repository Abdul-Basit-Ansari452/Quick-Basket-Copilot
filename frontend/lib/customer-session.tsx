"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import { loginCustomer, logoutCustomer } from "@/lib/customer-api";
import type { CustomerLoginRequest, CustomerLoginResponse } from "@/lib/customer-types";

export type CustomerSession = CustomerLoginResponse;

type CustomerSessionContextValue = {
  session: CustomerSession | null;
  login: (credentials: CustomerLoginRequest) => Promise<CustomerSession>;
  logout: () => Promise<void>;
};

const CustomerSessionContext = createContext<CustomerSessionContextValue | null>(null);

export function CustomerSessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<CustomerSession | null>(null);

  const login = useCallback(async (credentials: CustomerLoginRequest) => {
    const authenticated = await loginCustomer(credentials);
    setSession(authenticated);
    return authenticated;
  }, []);

  const logout = useCallback(async () => {
    const token = session?.token;
    try {
      if (token) await logoutCustomer(token);
    } finally {
      setSession(null);
    }
  }, [session?.token]);

  const value = useMemo(() => ({ session, login, logout }), [session, login, logout]);
  return <CustomerSessionContext.Provider value={value}>{children}</CustomerSessionContext.Provider>;
}

export function useCustomerSession(): CustomerSessionContextValue {
  const value = useContext(CustomerSessionContext);
  if (!value) throw new Error("CustomerSessionProvider is required for customer routes.");
  return value;
}
