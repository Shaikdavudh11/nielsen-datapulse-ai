import type { Metadata } from "next";
import { TelemetryChartsPanel } from "@/components/telemetry-charts";

export const metadata: Metadata = { title: "Live telemetry" };

export default function TelemetryPage() {
  return <TelemetryChartsPanel />;
}
