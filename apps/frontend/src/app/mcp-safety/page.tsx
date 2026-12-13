import type { Metadata } from "next";
import { McpRedteamPanel } from "@/components/mcp-redteam-panel";

export const metadata: Metadata = { title: "MCP & AI Safety" };

export default function McpSafetyPage() {
  return <McpRedteamPanel />;
}
