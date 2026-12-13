import type { Metadata } from "next";
import { TriageWorkspace } from "@/components/triage-workspace";

export const metadata: Metadata = { title: "5-Stage Triage" };

export default function TriagePage() {
  return <TriageWorkspace />;
}
