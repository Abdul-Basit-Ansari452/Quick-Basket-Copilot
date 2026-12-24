import type { Metadata } from "next";
import { CustomerSessionProvider } from "@/lib/customer-session";
import "./globals.css";

export const metadata: Metadata = {
  title: "QuickBasket Support Copilot",
  description: "Customer support chat and trusted local staff workspace for QuickBasket.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="min-h-full antialiased">
      <body className="min-h-screen font-sans">
        <CustomerSessionProvider>{children}</CustomerSessionProvider>
      </body>
    </html>
  );
}
