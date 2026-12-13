"""Stdio JSON-RPC 2.0 entrypoint for the bounded DataPulse MCP server."""

import json
import sys
from datetime import UTC, datetime

from datapulse.api.v1.platform_investigations import _ScenarioEvidenceSource
from datapulse.mcp.server import handle_jsonrpc_request
from datapulse.modules.investigation.public import Capability, Evidence


def _resolve_tool(capability: Capability, scenario: str) -> Evidence:
    source = _ScenarioEvidenceSource(scenario, datetime.now(UTC))  # type: ignore[arg-type]
    return source.get(capability)


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        else:
            response = handle_jsonrpc_request(payload, _resolve_tool)
        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
