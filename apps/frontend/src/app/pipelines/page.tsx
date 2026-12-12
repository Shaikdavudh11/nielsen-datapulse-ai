import type { Metadata } from "next";
import { PipelinesWorkspace } from "@/components/pipelines-workspace";

export const metadata: Metadata = { title: "Pipelines & ETL" };

export default function PipelinesPage() {
  return <PipelinesWorkspace />;
}
