"use client";

import { Cloud, Lock, Server } from "lucide-react";
import {
  LoadingWorkspace,
  StatusPill,
  UnavailableWorkspace,
  WorkspaceHeader,
} from "@/components/platform-ui";
import { usePlatformResource } from "@/hooks/use-platform-resource";
import {
  fetchArchitectureInventory,
  type ArchitectureInventoryResponse,
} from "@/lib/api/client";

type LayerItem = ArchitectureInventoryResponse["security_controls"][number];

function LayerSection({
  title,
  icon: Icon,
  items,
}: {
  title: string;
  icon: typeof Lock;
  items: LayerItem[];
}) {
  return (
    <section className="space-y-4">
      <div className="flex items-center gap-2.5">
        <span className="flex size-8 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
          <Icon size={17} aria-hidden="true" />
        </span>
        <h2 className="text-sm font-semibold">{title}</h2>
      </div>
      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
        {items.map((item) => (
          <article key={item.name} className="rounded-lg border bg-card p-5">
            <div className="flex items-start justify-between gap-3">
              <h3 className="text-sm font-semibold">{item.name}</h3>
              <StatusPill status={item.status} />
            </div>
            <p className="mt-2 text-xs leading-5 text-muted-foreground">
              {item.summary}
            </p>
            <ul className="mt-4 list-disc space-y-1.5 pl-4 text-xs leading-5">
              {item.highlights.map((highlight) => (
                <li key={highlight}>{highlight}</li>
              ))}
            </ul>
          </article>
        ))}
      </div>
    </section>
  );
}

export function PlatformArchitectureWorkspace() {
  const { state, refresh } = usePlatformResource(
    fetchArchitectureInventory,
    "The security and infrastructure inventory could not be loaded.",
  );

  if (state.status === "loading") {
    return <LoadingWorkspace label="Loading security and infrastructure" />;
  }
  if (state.status === "unavailable") {
    return (
      <UnavailableWorkspace
        title="Security & infrastructure inventory unavailable"
        error={state.error}
        onRetry={() => void refresh()}
      />
    );
  }

  const data = state.data;
  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow={data.architecture_style}
        title="Security, observability & infrastructure"
        description="Review the platform's modular monolith security controls, Kubernetes + Prometheus/Grafana/Loki/OpenTelemetry stack, Terraform AWS blueprint, and GitHub Actions PR validation checks."
        onRefresh={() => void refresh()}
      />

      <LayerSection
        title="Security hardening & AI tool guardrails"
        icon={Lock}
        items={data.security_controls}
      />
      <LayerSection
        title="Kubernetes & observability stack"
        icon={Server}
        items={data.observability_kubernetes}
      />
      <LayerSection
        title="Terraform AWS blueprint & CI/CD validation"
        icon={Cloud}
        items={data.terraform_cicd}
      />
    </div>
  );
}
