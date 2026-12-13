import type { Metadata } from "next";
import { ShieldCheck } from "lucide-react";
import { HealthPanel } from "@/components/health-panel";
import { SystemPosturePanel } from "@/components/system-posture-panel";
import { TelemetryChartsPanel } from "@/components/telemetry-charts";

export const metadata: Metadata = { title: "System status" };

export default function SystemPage() {
  return (
    <div className="max-w-5xl space-y-8">
      <div>
        <p className="mb-2 text-sm font-medium text-primary">
          Workspace availability
        </p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
          System status
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
          Monitor live FastAPI readiness alongside database, Kafka consumer, and
          real-time telemetry probe posture.
        </p>
      </div>
      <HealthPanel detailed />
      <SystemPosturePanel />
      <TelemetryChartsPanel />
      <section className="flex items-start gap-4 rounded-xl border bg-card p-6">
        <ShieldCheck
          className="mt-0.5 shrink-0 text-primary"
          size={22}
          aria-hidden="true"
        />
        <div>
          <h2 className="text-sm font-semibold">
            Probe separation & honest status
          </h2>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            Application readiness stays independent from PostgreSQL and Kafka
            consumer probes. Unconfigured dependencies report{" "}
            <code>not_configured</code> rather than pretending to be healthy.
          </p>
        </div>
      </section>
    </div>
  );
}
