"use client";

import { AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function ErrorPage({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <section
      role="alert"
      className="mx-auto max-w-xl rounded-xl border bg-card p-8"
    >
      <AlertCircle
        className="mb-5 text-destructive"
        size={28}
        aria-hidden="true"
      />
      <h1 className="text-2xl font-semibold tracking-tight">
        This view couldn’t load.
      </h1>
      <p className="mt-3 text-sm leading-6 text-muted-foreground">
        Something interrupted the workspace. Try loading this view again.
      </p>
      <Button onClick={reset} className="mt-6">
        Try again
      </Button>
    </section>
  );
}
