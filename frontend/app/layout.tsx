import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "QuickBasket Support Copilot",
  description: "Customer support chat and trusted local staff workspace for QuickBasket.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="min-h-full antialiased">
      <body className="min-h-screen font-sans">{children}</body>
    </html>
  );
}
