import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  GitBranch,
  Layers3,
  SearchCheck,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { ConnectionPlaceholder } from "@/components/connection-placeholder";

export default function OverviewPage() {
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div>
          <p className="mb-2 text-sm font-medium text-primary">
            Your reliability workspace
          </p>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
            Operations overview
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground">
            A shared view of your pipelines, the evidence behind failures, and
            the path to recovery.
          </p>
        </div>
        <Button asChild variant="outline" className="bg-card">
          <Link href="/system">
            System status
            <ArrowUpRight size={16} />
          </Link>
        </Button>
      </div>
      <section
        aria-label="Workspace capabilities"
        className="grid divide-y rounded-xl border bg-card sm:grid-cols-3 sm:divide-x sm:divide-y-0"
      >
        {[
          {
            label: "Pipeline coverage",
            value: "Not connected",
            icon: GitBranch,
          },
          {
            label: "Incident detection",
            value: "Not enabled",
            icon: SearchCheck,
          },
          {
            label: "Recovery actions",
            value: "Not enabled",
            icon: ShieldCheck,
          },
        ].map(({ label, value, icon: Icon }) => (
          <div key={label} className="p-5 sm:p-6">
            <div className="flex items-center justify-between gap-4">
              <p className="text-xs font-medium text-muted-foreground">
                {label}
              </p>
              <Icon
                size={17}
                className="text-muted-foreground"
                aria-hidden="true"
              />
            </div>
            <p className="mt-4 text-lg font-semibold tracking-tight">{value}</p>
          </div>
        ))}
      </section>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section
          className="overflow-hidden rounded-xl border bg-card"
          aria-labelledby="pipeline-title"
        >
          <div className="flex items-center justify-between border-b px-6 py-5">
            <h2 id="pipeline-title" className="text-sm font-semibold">
              Pipeline workspace
            </h2>
            <span className="text-xs text-muted-foreground">
              Getting started
            </span>
          </div>
          <div className="flex min-h-80 flex-col items-center justify-center px-5 py-12 text-center">
            <div
              className="mb-7 flex items-center gap-3 text-[#657f71]"
              aria-hidden="true"
            >
              <span className="rounded-xl border border-dashed p-3">
                <Layers3 size={23} />
              </span>
              <span className="h-px w-7 bg-border" />
              <span className="rounded-xl border border-[#bcd7ca] bg-[#eff7f3] p-4 text-primary">
                <GitBranch size={30} />
              </span>
              <span className="h-px w-7 bg-border" />
              <span className="rounded-xl border border-dashed p-3">
                <ShieldCheck size={23} />
              </span>
            </div>
            <h3 className="text-xl font-semibold tracking-tight">
              A clear picture starts with a pipeline.
            </h3>
            <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
              Pipeline registration is coming next. Once connected, this
              workspace will bring together run health, incidents, and recovery
              evidence.
            </p>
            <Button asChild variant="outline" className="mt-7">
              <Link href="/system">
                Check application status
                <ArrowRight size={15} />
              </Link>
            </Button>
          </div>
          <div className="border-t bg-muted/40 px-6 py-4 text-xs leading-relaxed text-muted-foreground">
            No pipeline data is connected. Empty states are shown without sample
            metrics.
          </div>
        </section>
        <div className="space-y-6">
          <ConnectionPlaceholder />
          <section className="px-1" aria-labelledby="workflow-title">
            <h2 id="workflow-title" className="mb-5 text-sm font-semibold">
              The reliability workflow
            </h2>
            <ol className="space-y-5">
              {[
                {
                  title: "Understand the signal",
                  text: "Bring run health and evidence into one view.",
                },
                {
                  title: "Investigate with context",
                  text: "Trace failures and possible downstream impact.",
                },
                {
                  title: "Recover with confidence",
                  text: "Approve an action, then verify the outcome.",
                },
              ].map((item, index) => (
                <li key={item.title} className="flex gap-3">
                  <span className="flex size-6 shrink-0 items-center justify-center rounded-full border text-[11px] text-muted-foreground">
                    {index + 1}
                  </span>
                  <div>
                    <h3 className="text-xs font-semibold">{item.title}</h3>
                    <p className="mt-1 text-xs leading-5 text-muted-foreground">
                      {item.text}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
            <p className="mt-5 text-[11px] text-muted-foreground">
              Planned capabilities. Human approval stays in control.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
