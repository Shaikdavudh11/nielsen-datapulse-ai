import type { Metadata } from "next";
import { ShieldCheck } from "lucide-react";
import { ConnectionPlaceholder } from "@/components/connection-placeholder";

export const metadata: Metadata = { title: "System status" };

export default function SystemPage() {
  return (
    <div className="max-w-4xl space-y-8">
      <div>
        <p className="mb-2 text-sm font-medium text-primary">
          Workspace availability
        </p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
          System status
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
          Check the application connection before you begin.
        </p>
      </div>
      <ConnectionPlaceholder />
      <section className="flex items-start gap-4 rounded-xl border bg-card p-6">
        <ShieldCheck
          className="mt-0.5 shrink-0 text-primary"
          size={22}
          aria-hidden="true"
        />
        <div>
          <h2 className="text-sm font-semibold">Know what is being checked</h2>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            Application availability is separate from pipeline health. No
            pipelines, database connections, or cloud resources are monitored in
            this foundation.
          </p>
        </div>
      </section>
    </div>
  );
}
