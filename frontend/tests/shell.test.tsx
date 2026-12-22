import { createElement } from "react";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";

type ShellProps = { children: React.ReactNode };
type Shell = (props: ShellProps) => React.JSX.Element;
const modules = import.meta.glob("../components/app-shell.tsx");

async function renderShell(): Promise<void> {
  const loader = modules["../components/app-shell.tsx"];
  if (!loader) throw new Error("Expected shared responsive app shell");
  const component = (await loader()) as { default: Shell };
  render(createElement(component.default, null, <p>Page content</p>));
}

afterEach(() => cleanup());

describe("shared responsive shell", () => {
  it("provides brand, semantic navigation, and page content", async () => {
    await renderShell();
    expect(screen.getAllByRole("link", { name: /quickbasket/i })[0]).toHaveAttribute("href", "/chat");
    expect(screen.getByRole("navigation", { name: /primary/i })).toBeInTheDocument();
    expect(screen.getByText("Page content")).toBeInTheDocument();
  });

  it("opens and closes the accessible mobile navigation", async () => {
    await renderShell();
    const user = userEvent.setup();
    const toggle = screen.getByRole("button", { name: /open navigation/i });
    await user.click(toggle);
    expect(screen.getByRole("navigation", { name: /mobile/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /close navigation/i }));
    expect(screen.queryByRole("navigation", { name: /mobile/i })).not.toBeInTheDocument();
  });
});
