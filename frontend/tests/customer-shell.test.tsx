import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CustomerAppShell } from "@/components/customer-app-shell";

const css = readFileSync(join(process.cwd(), "app/globals.css"), "utf8");

function relativeLuminance(hex: string): number {
  const channels = hex.replace("#", "").match(/.{2}/g)?.map((channel) => parseInt(channel, 16) / 255) ?? [];
  const linear = channels.map((value) => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

function contrast(first: string, second: string): number {
  const values = [relativeLuminance(first), relativeLuminance(second)].sort((a, b) => b - a);
  return (values[0] + 0.05) / (values[1] + 0.05);
}

afterEach(() => cleanup());

describe("customer design foundation", () => {
  it("D1 AC-D1 defines the approved brand tokens and readable text pairs", () => {
    const approved = {
      "--brand-electric-indigo": "#6366F1",
      "--brand-violet": "#8B5CF6",
      "--brand-midnight-navy": "#0F172A",
      "--brand-soft-slate": "#F1F5F9",
      "--brand-white": "#FFFFFF",
      "--brand-soft-lavender": "#EDE9FE",
      "--brand-deep-slate": "#1E293B",
    };
    for (const [token, value] of Object.entries(approved)) {
      expect(css).toContain(`${token}: ${value};`);
    }

    expect(css).toContain("--primary: var(--brand-electric-indigo);");
    expect(css).toContain("--secondary: var(--brand-violet);");
    expect(contrast("#4338CA", "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#020617", "#8B5CF6")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#1E293B", "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#1E293B", "#F1F5F9")).toBeGreaterThanOrEqual(4.5);
    expect(css).toMatch(/--success:\s*#[0-9A-Fa-f]{6}/);
    expect(css).toMatch(/--warning:\s*#[0-9A-Fa-f]{6}/);
    expect(css).toMatch(/--error:\s*#[0-9A-Fa-f]{6}/);
    expect(css).toMatch(/--info:\s*#[0-9A-Fa-f]{6}/);
  });

  it("D2 and D4 keep customer navigation responsive, labelled, and separate from staff", async () => {
    const onLogout = vi.fn();
    render(
      <CustomerAppShell customerName="Fictional Customer" onLogout={onLogout}>
        <p>Customer content</p>
      </CustomerAppShell>,
    );
    expect(screen.getByRole("main")).toHaveTextContent("Customer content");
    expect(screen.queryByRole("link", { name: /staff workspace/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /approve|reject/i })).not.toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: /open navigation/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.setup().click(toggle);
    const mobile = screen.getByRole("navigation", { name: /mobile/i });
    expect(within(mobile).getByRole("link", { name: /customer chat/i })).toBeInTheDocument();
    expect(within(mobile).getByRole("link", { name: /my tickets/i })).toBeInTheDocument();
    await userEvent.setup().click(within(mobile).getByRole("button", { name: /log out/i }));
    expect(onLogout).toHaveBeenCalledOnce();
  });
});
