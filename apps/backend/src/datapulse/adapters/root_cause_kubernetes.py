"""Opt-in fixed-namespace historical events and ReplicaSet revision context."""

import json
from datetime import UTC, datetime
from typing import Any

from datapulse.adapters.bounded_http import request
from datapulse.adapters.investigation_kubernetes import SERVICE_ACCOUNT
from datapulse.adapters.root_cause_sources import WORKLOADS, reference
from datapulse.modules.telemetry.public import Signal

REASONS = {
    "OOMKilled": "oom_killed",
    "CrashLoopBackOff": "crash_loop",
    "FailedScheduling": "failed_scheduling",
    "ErrImagePull": "image_pull_failed",
    "ImagePullBackOff": "image_pull_failed",
}


def items(document: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = document["items"]
    if len(result) > limit or document.get("metadata", {}).get("continue"):
        raise ValueError("Kubernetes history is truncated")
    if any(item["metadata"].get("namespace") != "datapulse" for item in result):
        raise ValueError("Kubernetes namespace mismatch")
    return result


def project(
    pods: dict[str, Any], events: dict[str, Any], replicas: dict[str, Any], collected: datetime
) -> list[Signal]:
    output: list[Signal] = []
    known: dict[str, str] = {}
    for pod in items(pods, 30):
        meta = pod["metadata"]
        component = WORKLOADS.get(meta.get("labels", {}).get("app"))
        if component is None:
            continue
        known[meta["uid"]] = component
        for container in pod.get("status", {}).get("containerStatuses", []):
            for state in (container.get("state", {}), container.get("lastState", {})):
                terminated = state.get("terminated", {})
                if terminated.get("reason") == "OOMKilled" and terminated.get("finishedAt"):
                    output.append(
                        Signal.model_validate(
                            dict(
                                kind="kubernetes_event",
                                component=component,
                                code="oom_killed",
                                observed_at=terminated["finishedAt"],
                                collected_at=collected,
                                reference=reference("pod", meta["uid"]),
                            )
                        )
                    )
    for replica in items(replicas, 30):
        meta = replica["metadata"]
        owners = [
            o
            for o in meta.get("ownerReferences", [])
            if o.get("kind") == "Deployment" and o.get("controller") is True
        ]
        if len(owners) != 1 or owners[0].get("name") not in WORKLOADS:
            continue
        component = WORKLOADS[owners[0]["name"]]
        known[meta["uid"]] = component
        revision = meta.get("annotations", {}).get("deployment.kubernetes.io/revision", "")
        if not str(revision).isdigit() or not 1 <= int(revision) <= 1000000:
            continue
        output.append(
            Signal.model_validate(
                dict(
                    kind="deployment",
                    component=component,
                    code="deployment_changed",
                    observed_at=meta["creationTimestamp"],
                    collected_at=collected,
                    value=float(revision),
                    unit="count",
                    reference=reference("replicaset", meta["uid"]),
                )
            )
        )
    for event in items(events, 50):
        obj = event.get("involvedObject", {})
        component = known.get(obj.get("uid", ""))
        code = REASONS.get(event.get("reason", ""))
        at = (
            event.get("series", {}).get("lastObservedTime")
            or event.get("lastTimestamp")
            or event.get("eventTime")
        )
        if component and code and at and obj.get("namespace") == "datapulse":
            output.append(
                Signal.model_validate(
                    dict(
                        kind="kubernetes_event",
                        component=component,
                        code=code,
                        observed_at=at,
                        collected_at=collected,
                        reference=reference("event", event["metadata"]["uid"]),
                    )
                )
            )
    if len(output) > 60:
        raise ValueError("Kubernetes signal budget exceeded")
    return output


def read_history() -> list[Signal]:
    with (SERVICE_ACCOUNT / "token").open() as token_file:
        token = token_file.read(8193).strip()
    if not token or len(token) > 8192 or "\n" in token or "\r" in token:
        raise ValueError("Invalid reader credential")
    documents = []
    for path in (
        "/api/v1/namespaces/datapulse/pods?limit=30",
        "/api/v1/namespaces/datapulse/events?limit=50",
        "/apis/apps/v1/namespaces/datapulse/replicasets?limit=30",
    ):
        documents.append(
            json.loads(
                request(
                    "kubernetes.default.svc",
                    path,
                    {"Authorization": "Bearer " + token},
                    None,
                    4,
                    ca_file=str(SERVICE_ACCOUNT / "ca.crt"),
                    limit=262144,
                )
            )
        )
    return project(documents[0], documents[1], documents[2], datetime.now(UTC))
