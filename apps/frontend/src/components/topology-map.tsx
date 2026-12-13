"use client";

import { useState } from "react";
import { StatusPill, titleCase } from "@/components/platform-ui";
import type { InvestigationsWorkspaceResponse } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type Graph = InvestigationsWorkspaceResponse["graph"];
type Analysis =
  InvestigationsWorkspaceResponse["scenarios"][number]["analysis"];

export function TopologyMap({
  graph,
  graphDigest,
  analysis,
}: {
  graph: Graph;
  graphDigest: string;
  analysis: Analysis;
}) {
  const [selectedNodeId, setSelectedNodeId] = useState<string>(
    analysis.primary_component || graph.nodes[0]?.id || "consumer",
  );

  const impactByComponent = new Map(
    analysis.impact.affected.map((node) => [node.component, node]),
  );
  const activeNode =
    graph.nodes.find((n) => n.id === selectedNodeId) ?? graph.nodes[0];
  const activeImpact = activeNode
    ? impactByComponent.get(activeNode.id)
    : undefined;
  const matchingEvidence = activeImpact
    ? analysis.confirmed_evidence.filter((ev) =>
        activeImpact.evidence_ids.includes(ev.evidence_id),
      )
    : [];

  const nodeCount = graph.nodes.length;
  const svgWidth = Math.max(720, nodeCount * 150);
  const svgHeight = 148;

  return (
    <div className="space-y-4">
      <div className="overflow-x-auto rounded-lg border bg-muted/20 p-3">
        <svg
          role="img"
          aria-label="Interactive pipeline dependency topology SVG"
          viewBox={`0 0 ${svgWidth} ${svgHeight}`}
          className="h-36 w-full min-w-[680px]"
        >
          <defs>
            <marker
              id="topology-arrow"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#58665f" />
            </marker>
          </defs>

          {graph.nodes.map((node, index) => {
            const x = 18 + index * 148;
            const y = 34;
            const width = 118;
            const height = 74;
            const impacted = impactByComponent.get(node.id);
            const isSelected = activeNode?.id === node.id;
            const stroke =
              impacted?.state === "observed_failure"
                ? "#b42318"
                : impacted?.state === "potential_impact"
                  ? "#b45309"
                  : impacted?.state === "observed_recovery"
                    ? "#246a55"
                    : "#94a3b8";
            const fill =
              impacted?.state === "observed_failure"
                ? "#fff1ed"
                : impacted?.state === "potential_impact"
                  ? "#fff8ed"
                  : impacted?.state === "observed_recovery"
                    ? "#edf7f2"
                    : "#ffffff";

            return (
              <g key={node.id}>
                {index < graph.nodes.length - 1 && (
                  <line
                    x1={x + width + 2}
                    y1={y + height / 2}
                    x2={x + 144}
                    y2={y + height / 2}
                    stroke="#58665f"
                    strokeWidth="2"
                    markerEnd="url(#topology-arrow)"
                  />
                )}
                <g
                  role="button"
                  tabIndex={0}
                  aria-label={`Inspect ${node.id} topology node`}
                  onClick={() => setSelectedNodeId(node.id)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      setSelectedNodeId(node.id);
                    }
                  }}
                  className="cursor-pointer focus:outline-none"
                >
                  <rect
                    x={x}
                    y={y}
                    width={width}
                    height={height}
                    rx="10"
                    fill={fill}
                    stroke={isSelected ? "#172c25" : stroke}
                    strokeWidth={isSelected ? "2.5" : "1.5"}
                  />
                  <text
                    x={x + 10}
                    y={y + 22}
                    fontSize="10"
                    fill="#58665f"
                    fontFamily="sans-serif"
                  >
                    {node.kind.toUpperCase()}
                  </text>
                  <text
                    x={x + 10}
                    y={y + 42}
                    fontSize="12"
                    fontWeight="600"
                    fill="#172c25"
                    fontFamily="sans-serif"
                  >
                    {node.id}
                  </text>
                  <text
                    x={x + 10}
                    y={y + 60}
                    fontSize="10"
                    fill={stroke}
                    fontFamily="sans-serif"
                  >
                    {impacted ? titleCase(impacted.state) : "Intact"}
                  </text>
                </g>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="flex flex-wrap gap-2">
        {graph.nodes.map((node) => {
          const impacted = impactByComponent.get(node.id);
          return (
            <button
              key={node.id}
              type="button"
              onClick={() => setSelectedNodeId(node.id)}
              className={cn(
                "rounded-md border px-2.5 py-1.5 text-xs transition-colors",
                activeNode?.id === node.id
                  ? "border-primary bg-[#edf7f2] font-semibold"
                  : "hover:bg-muted/60",
              )}
            >
              {node.id}{" "}
              <span className="text-[11px] text-muted-foreground">
                ({impacted ? titleCase(impacted.state) : "Intact"})
              </span>
            </button>
          );
        })}
      </div>

      {activeNode && (
        <div className="rounded-lg border bg-muted/20 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-semibold">
                Node: {activeNode.id} ({activeNode.kind})
              </p>
              <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                Graph digest {graphDigest.slice(0, 16)}…
              </p>
            </div>
            <StatusPill
              status={activeImpact ? activeImpact.state : "healthy"}
            />
          </div>
          {activeImpact ? (
            <div className="mt-3 space-y-2">
              <p className="text-muted-foreground">
                Blast-radius paths:{" "}
                <span className="font-mono text-foreground">
                  {activeImpact.paths.map((p) => p.join(" → ")).join(" | ")}
                </span>
              </p>
              {matchingEvidence.length > 0 && (
                <div className="space-y-1">
                  {matchingEvidence.map((ev) => (
                    <p
                      key={ev.evidence_id}
                      className="rounded border bg-card px-2.5 py-1.5"
                    >
                      {ev.text}
                    </p>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <p className="mt-2 text-muted-foreground">
              Upstream or unaffected component for this incident window.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
