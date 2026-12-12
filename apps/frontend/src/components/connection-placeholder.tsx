import { Activity, ArrowUpRight } from "lucide-react";
import Link from "next/link";

export function ConnectionPlaceholder() {
  return (
    <section
      aria-labelledby="connection-title"
      className="rounded-xl border bg-card p-6"
    >
      <div className="flex items-center gap-3">
        <span className="flex size-10 items-center justify-center rounded-lg bg-muted">
          <Activity size={20} aria-hidden="true" />
        </span>
        <div>
          <h2 id="connection-title" className="text-sm font-semibold">
            Application connection
          </h2>
          <p className="mt-1 text-xs text-muted-foreground">Not checked</p>
        </div>
      </div>
      <p className="mt-5 text-sm leading-relaxed text-muted-foreground">
        Live connection checks will appear here when the API client is
        connected.
      </p>
      <Link
        href="/system"
        className="mt-5 inline-flex items-center gap-2 text-sm font-medium text-primary"
      >
        View system status
        <ArrowUpRight size={15} aria-hidden="true" />
      </Link>
    </section>
  );
}
