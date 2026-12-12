"""Optional in-cluster reader. Only fixed-namespace pod status can be requested."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from datapulse.adapters.bounded_http import request
from datapulse.modules.investigation.contracts import Evidence, EvidenceData, WorkloadEvidence

WORKLOADS = {
    "api",
    "consumer",
    "frontend",
    "postgres",
    "redpanda",
    "minio",
    "prometheus",
    "loki",
    "grafana",
}
REASONS = {
    "CrashLoopBackOff",
    "ImagePullBackOff",
    "ErrImagePull",
    "OOMKilled",
    "Error",
    "Completed",
}
SERVICE_ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")


def project_pods(document: dict[str, Any]) -> list[WorkloadEvidence]:
    items = document["items"]
    if (
        not isinstance(items, list)
        or len(items) > 30
        or document.get("metadata", {}).get("continue")
    ):
        raise ValueError("Pod snapshot is incomplete or exceeds scope")
    groups: dict[str, dict[str, Any]] = {}
    for pod in items:
        metadata = pod["metadata"]
        if metadata.get("namespace") != "datapulse":
            raise ValueError("Pod belongs to an unexpected namespace")
        name = metadata.get("labels", {}).get("app")
        if name not in WORKLOADS:
            continue
        group = groups.setdefault(
            name, dict(workload=name, pods=0, ready=0, restarts=0, reasons=set())
        )
        group["pods"] += 1
        status = pod.get("status", {})
        ready = any(
            c.get("type") == "Ready" and c.get("status") == "True"
            for c in status.get("conditions", [])
        )
        group["ready"] += int(ready and not metadata.get("deletionTimestamp"))
        for container in status.get("containerStatuses", []) + status.get(
            "initContainerStatuses", []
        ):
            restarts = container.get("restartCount", 0)
            if type(restarts) is not int or restarts < 0:
                raise ValueError("Invalid restart count")
            group["restarts"] += restarts
            for state in (container.get("state", {}), container.get("lastState", {})):
                for detail in state.values():
                    reason = detail.get("reason")
                    if reason:
                        group["reasons"].add(reason if reason in REASONS else "other")
    return [
        WorkloadEvidence.model_validate({**group, "reasons": sorted(group["reasons"])})
        for _, group in sorted(groups.items())
    ]


class KubernetesEvidenceReader:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def read(self) -> Evidence:
        now = datetime.now(UTC)
        if not self.enabled:
            return Evidence.create(
                source="kubernetes",
                observed_at=None,
                collected_at=now,
                status="unavailable",
                reason="not_configured",
                data=EvidenceData(),
            )
        token_path = SERVICE_ACCOUNT / "token"
        with token_path.open() as token_file:
            token = token_file.read(8193).strip()
        if not token or len(token) > 8192 or "\n" in token or "\r" in token:
            raise ValueError("Invalid service account token")
        raw = request(
            "kubernetes.default.svc",
            "/api/v1/namespaces/datapulse/pods?limit=30",
            {"Authorization": "Bearer " + token},
            None,
            4,
            ca_file=str(SERVICE_ACCOUNT / "ca.crt"),
            limit=262144,
        )
        workloads = project_pods(json.loads(raw))
        now = datetime.now(UTC)
        return Evidence.create(
            source="kubernetes",
            observed_at=now,
            collected_at=now,
            status="available" if workloads else "unavailable",
            reason="collected" if workloads else "not_available",
            data=EvidenceData(workloads=workloads),
        )
