import type { Metadata } from "next";
import { WorkbenchWorkspace } from "@/components/workbench-workspace";

export const metadata: Metadata = { title: "Incident Workbench" };

export default function WorkbenchPage() {
  return <WorkbenchWorkspace />;
}
