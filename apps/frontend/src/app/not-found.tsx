import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="py-20 text-center">
      <p className="text-sm font-medium text-primary">Page not found</p>
      <h1 className="mt-3 text-3xl font-semibold tracking-tight">
        Let’s get you back to your workspace.
      </h1>
      <p className="mt-4 text-sm text-muted-foreground">
        This page doesn’t exist or has moved.
      </p>
      <Button asChild className="mt-7">
        <Link href="/">Back to overview</Link>
      </Button>
    </div>
  );
}
