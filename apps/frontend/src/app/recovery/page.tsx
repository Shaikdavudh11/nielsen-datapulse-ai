import type { Metadata } from "next";
import { RemediationWorkspace } from "@/components/remediation-workspace";

export const metadata: Metadata = { title: "Recovery & Policy" };

export default function RecoveryPage() {
  return <RemediationWorkspace />;
}
