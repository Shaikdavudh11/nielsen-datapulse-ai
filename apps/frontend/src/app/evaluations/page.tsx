import type { Metadata } from "next";
import { EvaluationsWorkspace } from "@/components/evaluations-workspace";

export const metadata: Metadata = { title: "Failure Evaluations" };

export default function EvaluationsPage() {
  return <EvaluationsWorkspace />;
}
