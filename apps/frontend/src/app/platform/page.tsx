import type { Metadata } from "next";
import { PlatformArchitectureWorkspace } from "@/components/platform-architecture-workspace";

export const metadata: Metadata = { title: "Security & Infra" };

export default function PlatformArchitecturePage() {
  return <PlatformArchitectureWorkspace />;
}
