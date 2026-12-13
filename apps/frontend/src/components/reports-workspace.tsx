"use client";

import { useState } from "react";
import { Download, FileText, Gauge, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  MetricTile,
  StatusPill,
  WorkspaceHeader,
  downloadTextFile,
  titleCase,
} from "@/components/platform-ui";
import {
  ApiError,
  fetchReportsDetail,
  type PlatformReportsDetailResponse,
} from "@/lib/api/client";
import { cn } from "@/lib/utils";

export function ReportsWorkspace() {
  const [detail, setDetail] = useState<PlatformReportsDetailResponse | null>(
    null,
  );
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);
  const [showMarkdown, setShowMarkdown] = useState(false);

  async function handleGenerate() {
    setLoading(true);
    setErrorMsg(null);
    try {
      const response = await fetchReportsDetail();
      setDetail(response.data);
    } catch (error) {
      setErrorMsg(
        error instanceof ApiError
          ? error.message
          : "The operational reports workspace could not be loaded.",
      );
    } finally {
      setLoading(false);
    }
  }

  if (!detail) {
    return (
      <div className="space-y-7">
        <WorkspaceHeader
          eyebrow="Operational Reporting & FinOps Intelligence"
          title="Reports & cost optimization"
          description="Click Generate reports & FinOps analysis to compile all eight operational report models and simulated FinOps resource findings."
          onRefresh={() => {
            setDetail(null);
            setErrorMsg(null);
          }}
          actions={
            <Button disabled={loading} onClick={() => void handleGenerate()}>
              <Play size={14} />
              {loading
                ? "Generating reports…"
                : "Generate reports & FinOps analysis"}
            </Button>
          }
        />

        {errorMsg && (
          <p className="rounded-lg border border-[#f3c6bd] bg-[#fff1ed] px-4 py-3 text-xs text-destructive">
            {errorMsg}
          </p>
        )}

        <section className="rounded-xl border border-dashed bg-card p-8 text-center">
          <FileText
            size={24}
            className="mx-auto text-primary"
            aria-hidden="true"
          />
          <h2 className="mt-3 text-sm font-semibold">
            Reports & FinOps workspace is ready
          </h2>
          <p className="mx-auto mt-1 max-w-xl text-xs text-muted-foreground">
            Click <strong>Generate reports & FinOps analysis</strong> to build
            all 8 operational reports and simulated AWS cost optimization
            findings on demand.
          </p>
          <Button
            className="mt-4"
            disabled={loading}
            onClick={() => void handleGenerate()}
          >
            <Play size={14} />
            {loading
              ? "Generating reports…"
              : "Generate reports & FinOps analysis"}
          </Button>
        </section>
      </div>
    );
  }

  const reports = detail.bundle.reports;
  const activeReport =
    reports.find((r) => r.report_id === selectedReportId) ?? reports[0];
  const activeMarkdown = detail.report_markdown[activeReport.report_id] ?? "";

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Operational Reporting & FinOps Intelligence"
        title="Reports & cost optimization"
        description="Inspect all eight operational reports and simulated FinOps resource findings, and export individual documents or the complete bundle as JSON or Markdown."
        onRefresh={() => {
          setDetail(null);
          setSelectedReportId(null);
        }}
        actions={
          <>
            <Button
              variant="outline"
              onClick={() =>
                downloadTextFile(
                  "datapulse-report-bundle.md",
                  detail.bundle_markdown,
                  "text/markdown",
                )
              }
            >
              <Download size={14} />
              Export Bundle (.md)
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                downloadTextFile(
                  "datapulse-report-bundle.json",
                  JSON.stringify(detail.bundle, null, 2),
                  "application/json",
                )
              }
            >
              <Download size={14} />
              Export Bundle (.json)
            </Button>
          </>
        }
      />

      <section className="rounded-lg border border-[#c8d4e8] bg-[#f0f5ff] p-4 text-xs leading-5 text-[#223f6e]">
        <strong>FinOps safeguard:</strong> Cost source is{" "}
        <code>{detail.cost_snapshot.source}</code> with{" "}
        <code>actual_bill = {String(detail.cost_snapshot.actual_bill)}</code>.
        Simulated estimates are never presented as actual AWS billing
        statements.
      </section>

      <section className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <div className="min-w-0 space-y-2 rounded-lg border bg-card p-4">
          <h2 className="px-1 text-sm font-semibold">
            8 operational report models
          </h2>
          {reports.map((report) => (
            <button
              key={report.report_id}
              type="button"
              onClick={() => setSelectedReportId(report.report_id)}
              className={cn(
                "flex w-full items-center justify-between gap-2 rounded-md border px-3 py-2.5 text-left text-xs transition-colors",
                activeReport.report_id === report.report_id
                  ? "border-primary bg-[#edf7f2] font-semibold"
                  : "hover:bg-muted/60",
              )}
            >
              <span className="truncate">{report.title}</span>
              <StatusPill status={report.source} />
            </button>
          ))}
        </div>

        <div className="min-w-0 rounded-lg border bg-card p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
                <FileText size={20} aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-base font-semibold">
                  {activeReport.title}
                </h2>
                <p className="mt-1 text-xs text-muted-foreground">
                  Kind: {activeReport.kind} · Simulated:{" "}
                  {String(activeReport.simulated)}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setShowMarkdown((v) => !v)}
              >
                {showMarkdown ? "Structured view" : "Markdown preview"}
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  downloadTextFile(
                    `${activeReport.kind}.md`,
                    activeMarkdown,
                    "text/markdown",
                  )
                }
              >
                <Download size={13} />
                .md
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  downloadTextFile(
                    `${activeReport.kind}.json`,
                    JSON.stringify(activeReport, null, 2),
                    "application/json",
                  )
                }
              >
                <Download size={13} />
                .json
              </Button>
            </div>
          </div>

          <p className="mt-4 text-sm leading-6 text-muted-foreground">
            {activeReport.summary}
          </p>

          {showMarkdown ? (
            <pre className="mt-4 overflow-x-auto rounded-lg border bg-muted/40 p-4 font-mono text-xs leading-5">
              {activeMarkdown}
            </pre>
          ) : (
            <div className="mt-5 space-y-4">
              {activeReport.sections.map((section) => (
                <div key={section.title} className="rounded-lg border p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    {section.title}
                  </h3>
                  <ul className="mt-3 space-y-1.5 text-xs leading-5">
                    {(section.findings ?? []).map((finding) => (
                      <li
                        key={finding}
                        className="rounded bg-muted/30 px-3 py-1.5"
                      >
                        {finding}
                      </li>
                    ))}
                  </ul>
                  {Object.keys(section.metrics ?? {}).length > 0 && (
                    <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                      {Object.entries(section.metrics ?? {}).map(([k, v]) => (
                        <div
                          key={k}
                          className="rounded border bg-background px-2.5 py-2 text-xs"
                        >
                          <p className="text-[11px] text-muted-foreground">
                            {titleCase(k)}
                          </p>
                          <p className="mt-0.5 font-mono text-xs font-medium">
                            {v == null ? "null" : String(v)}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex size-10 items-center justify-center rounded-lg bg-[#f0f5ff] text-[#335c9c]">
              <Gauge size={20} aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-sm font-semibold">
                Simulated FinOps resource inventory & optimization findings
              </h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Detects idle capacity, rapid storage growth, expensive
                workloads, and unexpected request spikes.
              </p>
            </div>
          </div>
          <StatusPill status="simulated" />
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <MetricTile
            label="Simulated resources"
            value={detail.cost_snapshot.resources.length}
            detail={`Currency: ${detail.cost_snapshot.currency}`}
          />
          <MetricTile
            label="Optimization findings"
            value={detail.cost_findings.length}
            detail="Idle, storage, expensive, requests"
          />
          <MetricTile
            label="Actual AWS bill"
            value={String(detail.cost_snapshot.actual_bill)}
            detail="Strictly simulated"
          />
          <MetricTile
            label="Bundle limitations"
            value={(detail.bundle.limitations ?? []).length}
            detail="Explicitly disclosed"
          />
        </div>

        <div className="mt-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b text-muted-foreground">
                <th className="py-2 pr-4 font-medium">Resource ID</th>
                <th className="py-2 pr-4 font-medium">Type</th>
                <th className="py-2 pr-4 font-medium">Hourly (USD)</th>
                <th className="py-2 pr-4 font-medium">Utilisation</th>
                <th className="py-2 pr-4 font-medium">Storage growth</th>
                <th className="py-2 font-medium">Requests</th>
              </tr>
            </thead>
            <tbody>
              {detail.cost_snapshot.resources.map((res) => (
                <tr key={res.resource_id} className="border-b last:border-0">
                  <td className="py-2.5 pr-4 font-mono text-[11px] font-semibold">
                    {res.resource_id}
                  </td>
                  <td className="py-2.5 pr-4">
                    {titleCase(res.resource_type)}
                  </td>
                  <td className="py-2.5 pr-4">${res.hourly_cost}</td>
                  <td className="py-2.5 pr-4">
                    {res.utilisation_percent != null
                      ? `${res.utilisation_percent}%`
                      : "N/A"}
                  </td>
                  <td className="py-2.5 pr-4">
                    {res.storage_growth_gib != null
                      ? `+${res.storage_growth_gib} GiB`
                      : "N/A"}
                  </td>
                  <td className="py-2.5">
                    {res.requests != null
                      ? res.requests.toLocaleString()
                      : "N/A"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-5 grid gap-3 md:grid-cols-2">
          {detail.cost_findings.map((finding, idx) => (
            <div
              key={`${finding.resource_id}-${finding.category}-${idx}`}
              className="rounded-lg border p-4 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <p className="font-semibold">
                  {titleCase(finding.category)} · {finding.resource_id}
                </p>
                <StatusPill status={finding.severity} />
              </div>
              <p className="mt-2 leading-5 text-muted-foreground">
                {finding.detail}
              </p>
              <p className="mt-2 text-primary">
                Recommendation: {finding.recommendation}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
