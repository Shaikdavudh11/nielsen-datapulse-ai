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
vi.mock("@/hooks/use-platform-overview", () => ({
  usePlatformOverview: () => ({
    refresh: vi.fn(),
    state: {
      status: "ready",
      requestId: "48c30320-4fee-42c1-8ea2-dc189f84fa9e",
      overview: {
        generated_at: new Date().toISOString(),
        source: "demo",
        disclosure:
          "Demo evidence only; not connected to private infrastructure.",
        capabilities: [
          {
            key: "pipeline.health",
            label: "Pipeline health",
            status: "implemented",
            detail: "Reliability rules are implemented.",
            route: "/pipelines",
          },
        ],
        pipeline: {
          group: "platform-demo",
          observed_at: new Date().toISOString(),
          status: "degraded",
          consumer_running: true,
          consumer_lag: 1260,
          freshness_seconds: 420,
          completeness: 0.91,
          stored_in_window: 42,
          rule_results: [{ rule: "consumer_lag", status: "breached" }],
        },
        incidents: {
          open_count: 1,
          critical_count: 1,
          warning_count: 0,
          rules: ["consumer_lag"],
          downstream_components: ["etl"],
          analysis: {
            assessment: "partial",
            ranked_causes: [
              { mechanism: "consumer_lag", score: 75, probable: true },
            ],
          },
        },
        remediation: [
          {
            name: "Approved retry with verified recovery",
            state: "verified",
            action: "retry_processing_job",
            target: "job",
            requires_approval: true,
            disruptive: true,
            api_response_ok: true,
            recovery_verified: true,
            checks: [],
            guardrail: "Verified through recovery checks.",
          },
        ],
        reports: {
          generated_at: new Date().toISOString(),
          report_count: 4,
          report_titles: ["Pipeline Health Report"],
          simulated_finops: true,
          cost_summary: "Simulated estimate only; not an actual AWS bill.",
        },
        failure_evaluation: {
          generated_at: new Date().toISOString(),
          scenario_count: 15,
          detected_count: 15,
          diagnosis_accuracy_rate: 0.8,
          downstream_impact_accuracy_rate: 0.9,
          remediation_success_count: 1,
          recovery_verified_count: 1,
          false_positives_total: 0,
          scenarios: ["Kafka consumer stops"],
        },
      },
    },
  }),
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
    for (const label of [
      "System status",
      "Incident Workbench",
      "Pipelines & ETL",
      "Investigations & RCA",
      "Recovery & Policy",
      "Reports & FinOps",
      "Failure Evaluations",
      "Security & Infra",
    ]) {
      expect(screen.getByRole("link", { name: label })).toBeInTheDocument();
    }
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

  it("shows implemented backend capabilities in the overview", () => {
    render(<OverviewPage />);
    expect(
      screen.getByRole("heading", { name: "DataOps control plane" }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Pipeline health")[0]).toBeInTheDocument();
    expect(
      screen.getByText("Root cause and downstream impact"),
    ).toBeInTheDocument();
    expect(screen.getByText("Controlled remediation")).toBeInTheDocument();
    expect(screen.getByText("Failure evaluation")).toBeInTheDocument();
    expect(screen.getByText(/not an actual AWS bill/i)).toBeInTheDocument();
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
