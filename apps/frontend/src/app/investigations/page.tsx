import type { Metadata } from "next";
import { InvestigationsWorkspace } from "@/components/investigations-workspace";

export const metadata: Metadata = { title: "Investigations & RCA" };

export default function InvestigationsPage() {
  return <InvestigationsWorkspace />;
}
