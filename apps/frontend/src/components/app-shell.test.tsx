import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "./app-shell";
import ErrorPage from "@/app/error";
import Loading from "@/app/loading";
import OverviewPage from "@/app/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/" }));
vi.mock("@/components/health-panel", () => ({
  HealthPanel: () => <div>Connection panel</div>,
}));

describe("application shell", () => {
  it("marks the active route and offers a skip link", () => {
    render(
      <AppShell>
        <p>Workspace content</p>
      </AppShell>,
    );
    expect(screen.getByRole("link", { name: "Overview" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(
      screen.getByRole("link", { name: "Skip to content" }),
    ).toHaveAttribute("href", "#main-content");
    expect(screen.getByRole("main")).toHaveTextContent("Workspace content");
  });

  it("opens accessible mobile navigation and closes it on Escape", async () => {
    const user = userEvent.setup();
    render(
      <AppShell>
        <p>Workspace content</p>
      </AppShell>,
    );
    await user.click(screen.getByRole("button", { name: "Open navigation" }));
    expect(
      screen.getByRole("dialog", { name: "Workspace navigation" }),
    ).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Open navigation" }),
    ).toHaveFocus();
  });

  it("shows truthful empty states without fabricated metrics", () => {
    render(<OverviewPage />);
    expect(
      screen.getByRole("heading", { name: "Operations overview" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "No pipeline data is connected. Empty states are shown without sample metrics.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Not connected")).toBeInTheDocument();
  });

  it("provides an announced loading state", () => {
    render(<Loading />);
    expect(
      screen.getByRole("status", { name: "Loading workspace" }),
    ).toBeInTheDocument();
  });

  it("allows retry without exposing the exception message", () => {
    const retry = vi.fn();
    render(<ErrorPage error={new Error("secret-canary")} retry={retry} />);
    expect(screen.getByRole("alert")).not.toHaveTextContent("secret-canary");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledOnce();
  });
});
