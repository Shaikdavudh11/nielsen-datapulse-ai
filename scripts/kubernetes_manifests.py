"""Render reviewed Kubernetes objects as JSON; stdlib only, no secret values."""

import argparse
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "datapulse"
CLUSTER = "nielsen-datapulse"
IMAGES = {
    "node": "kindest/node:v1.36.1@sha256:3489c7674813ba5d8b1a9977baea8a6e553784dab7b84759d1014dbd78f7ebd5",
    "api": "nielsen-datapulse-backend:p07",
    "consumer": "nielsen-datapulse-backend:p07",
    "frontend": "nielsen-datapulse-frontend:p07",
    "postgres": "postgres:17.7-alpine@sha256:bb377b7239d2774ac8cc76f481596ce96c5a6b5e9d141f6d0a0ee371a6e7c0f2",
    "redpanda": "docker.redpanda.com/redpandadata/redpanda:v26.2.7@sha256:43545ee03966431f5451e0b3c1e651b39fbe3eb383360220311021f50133b649",
    "minio": "nielsen-datapulse-minio:p05",
    "prometheus": "prom/prometheus:v3.17.0@sha256:a6f2ddb4d32d78318cb4b13444db5bc15121785be19b74599ae1067a9a20761c",
    "grafana": "grafana/grafana:13.4.0@sha256:0dcf4655bb133fe9f477dadc16c89b28d3da234b4598221ea693c391ac0d68b2",
    "loki": "grafana/loki:3.7.11@sha256:4c86f2ad5003304c8da84d29da2279b04eb999d716f8089c88e4fa4a44b0781e",
}


def obj(kind, name, **values):
    version = {
        "Deployment": "apps/v1",
        "Job": "batch/v1",
        "ClusterRole": "rbac.authorization.k8s.io/v1",
        "ClusterRoleBinding": "rbac.authorization.k8s.io/v1",
    }.get(kind, "v1")
    metadata = {
        "name": name,
        "labels": {"app.kubernetes.io/part-of": "nielsen-datapulse"},
    }
    if kind not in {"Namespace", "ClusterRole", "ClusterRoleBinding"}:
        metadata["namespace"] = NAMESPACE
    return {"apiVersion": version, "kind": kind, "metadata": metadata, **values}


def probe(port=None, path=None, command=None):
    return {
        **(
            {"exec": {"command": command}}
            if command
            else {"httpGet": {"port": port, "path": path}}
        ),
        "periodSeconds": 10,
        "timeoutSeconds": 6,
        "failureThreshold": 3,
    }


def deploy(
    name,
    port,
    ready,
    live=None,
    *,
    uid=10001,
    request="128Mi",
    limit="384Mi",
    cpu="500m",
    command=None,
    env=None,
    secret=None,
    config=None,
    storage=None,
    args=None,
):
    container = {
        "name": name,
        "image": IMAGES[name],
        "imagePullPolicy": "IfNotPresent",
        "resources": {
            "requests": {"cpu": "100m", "memory": request},
            "limits": {"cpu": cpu, "memory": limit},
        },
        "securityContext": {
            "allowPrivilegeEscalation": False,
            "capabilities": {"drop": ["ALL"]},
        },
        "readinessProbe": ready,
        "livenessProbe": live or copy.deepcopy(ready),
        "startupProbe": {**copy.deepcopy(live or ready), "failureThreshold": 30},
    }
    if port:
        container["ports"] = [{"containerPort": port}]
    if command:
        container["command"] = command
    if args:
        container["args"] = args
    if env:
        container["env"] = [{"name": k, "value": v} for k, v in env.items()]
    container["envFrom"] = []
    if config:
        container["envFrom"].append({"configMapRef": {"name": config}})
    if secret:
        container["envFrom"].append({"secretRef": {"name": secret}})
    pod = {
        "automountServiceAccountToken": False,
        "terminationGracePeriodSeconds": 60,
        "securityContext": {
            "runAsNonRoot": True,
            "runAsUser": uid,
            "runAsGroup": uid,
            "fsGroup": uid,
            "seccompProfile": {"type": "RuntimeDefault"},
        },
        "containers": [container],
    }
    if storage:
        mount(
            pod,
            "data",
            storage,
            {"persistentVolumeClaim": {"claimName": name + "-data"}},
        )
    return obj(
        "Deployment",
        name,
        spec={
            "replicas": 1,
            "strategy": {"type": "Recreate"},
            "selector": {"matchLabels": {"app": name}},
            "template": {"metadata": {"labels": {"app": name}}, "spec": pod},
        },
    )


def mount(pod, name, path, source):
    pod.setdefault("volumes", []).append({"name": name, **source})
    pod["containers"][0].setdefault("volumeMounts", []).append(
        {"name": name, "mountPath": path}
    )


def service(name, port, selector=None, unready=False):
    return obj(
        "Service",
        name,
        spec={
            "type": "ClusterIP",
            "selector": {"app": selector or name},
            "publishNotReadyAddresses": unready,
            "ports": [{"port": port, "targetPort": port}],
        },
    )


def pvc(name, size="1Gi"):
    return obj(
        "PersistentVolumeClaim",
        name + "-data",
        spec={
            "accessModes": ["ReadWriteOnce"],
            "resources": {"requests": {"storage": size}},
        },
    )


def config_file(name, files):
    return obj(
        "ConfigMap",
        name,
        data={key: (ROOT / value).read_text() for key, value in files.items()},
    )


def render(stage):
    if stage == "namespace":
        return [
            obj("Namespace", NAMESPACE),
            obj(
                "ResourceQuota",
                "local-budget",
                spec={
                    "hard": {
                        "requests.memory": "3Gi",
                        "limits.memory": "5Gi",
                        "requests.cpu": "3",
                        "limits.cpu": "8",
                        "persistentvolumeclaims": "6",
                        "requests.storage": "12Gi",
                    }
                },
            ),
        ]
    if stage == "core":
        resources = [
            obj(
                "ConfigMap",
                "runtime",
                data={
                    "DATAPULSE_KAFKA_BOOTSTRAP_SERVERS": "redpanda:9092",
                    "DATAPULSE_OBJECT_ENDPOINT": "minio:9000",
                    "DATAPULSE_LOG_LEVEL": "INFO",
                    "DATAPULSE_METRICS_ENABLED": "true",
                    "DATAPULSE_OTLP_LOGS_ENDPOINT": "http://loki:3100/otlp/v1/logs",
                    "DATAPULSE_CORS_ORIGINS": '["http://127.0.0.1:13000"]',
                    "DATAPULSE_DATABASE_POOL_SIZE": "2",
                },
            )
        ]
        pg = probe(command=["pg_isready", "-U", "datapulse_owner", "-d", "datapulse"])
        resources += [
            deploy(
                "postgres",
                5432,
                pg,
                uid=70,
                limit="384Mi",
                storage="/var/lib/postgresql/data",
                secret="postgres",
                env={
                    "POSTGRES_USER": "datapulse_owner",
                    "POSTGRES_DB": "datapulse",
                    "PGDATA": "/var/lib/postgresql/data/pgdata",
                },
            ),
            deploy(
                "minio",
                9000,
                probe(9000, "/minio/health/ready"),
                probe(9000, "/minio/health/live"),
                storage="/data",
                secret="minio",
            ),
            deploy(
                "redpanda",
                9092,
                probe(
                    command=["rpk", "cluster", "info", "-X", "brokers=127.0.0.1:9092"]
                ),
                probe(9644, "/v1/status/ready"),
                uid=101,
                request="512Mi",
                limit="1Gi",
                cpu="1000m",
                storage="/var/lib/redpanda/data",
                args=[
                    "redpanda",
                    "start",
                    "--mode=dev-container",
                    "--smp=1",
                    "--memory=768M",
                    "--reserve-memory=0M",
                    "--node-id=0",
                    "--kafka-addr=0.0.0.0:9092",
                    "--advertise-kafka-addr=redpanda:9092",
                    "--unsafe-bypass-fsync=false",
                ],
            ),
        ]
        for name, port in [("postgres", 5432), ("minio", 9000), ("redpanda", 9092)]:
            resources += [service(name, port), pvc(name, "2Gi")]
        return resources
    if stage == "bootstrap":
        pod = deploy(
            "api",
            None,
            probe(command=["true"]),
            config="runtime",
            secret="bootstrap",
            command=["python", "-m", "datapulse.bootstrap"],
        )["spec"]["template"]["spec"]
        for field in ("readinessProbe", "livenessProbe", "startupProbe"):
            pod["containers"][0].pop(field)
        pod["restartPolicy"] = "Never"
        return [
            obj(
                "Job",
                "bootstrap-p07",
                spec={
                    "backoffLimit": 2,
                    "activeDeadlineSeconds": 180,
                    "template": {"spec": pod},
                },
            )
        ]
    if stage == "application":
        return [
            deploy(
                "api",
                8000,
                probe(8000, "/health/database"),
                probe(8000, "/health/live"),
                config="runtime",
                secret="runtime",
            ),
            service("api", 8000),
            service("api-metrics", 8000, selector="api", unready=True),
            deploy(
                "consumer",
                None,
                probe(command=["python", "-m", "datapulse.consumer_check"]),
                probe(command=["python", "-c", "import os; os.kill(1, 0)"]),
                config="runtime",
                secret="runtime",
                command=["python", "-m", "datapulse.cli", "consume"],
            ),
            deploy(
                "frontend",
                3000,
                probe(3000, "/"),
                uid=1000,
                request="64Mi",
                limit="256Mi",
            ),
            service("frontend", 3000),
        ]
    if stage == "monitoring":
        prometheus = deploy(
            "prometheus",
            9090,
            probe(9090, "/-/ready"),
            probe(9090, "/-/healthy"),
            uid=65534,
            limit="512Mi",
            storage="/prometheus",
            args=[
                "--config.file=/etc/prometheus/prometheus.yaml",
                "--storage.tsdb.path=/prometheus",
                "--storage.tsdb.retention.time=6h",
                "--storage.tsdb.retention.size=512MB",
            ],
        )
        pod = prometheus["spec"]["template"]["spec"]
        pod.update(automountServiceAccountToken=True, serviceAccountName="prometheus")
        mount(pod, "config", "/etc/prometheus", {"configMap": {"name": "prometheus"}})
        mount(
            pod, "kubelet-ca", "/etc/kubelet-ca", {"configMap": {"name": "kubelet-ca"}}
        )
        loki = deploy(
            "loki",
            3100,
            probe(3100, "/ready"),
            probe(3100, "/metrics"),
            uid=10001,
            limit="512Mi",
            storage="/loki",
            args=["-config.file=/etc/loki/loki.yaml"],
        )
        mount(
            loki["spec"]["template"]["spec"],
            "config",
            "/etc/loki",
            {"configMap": {"name": "loki"}},
        )
        grafana = deploy(
            "grafana",
            3000,
            probe(3000, "/api/health"),
            uid=472,
            limit="384Mi",
            storage="/var/lib/grafana",
            secret="grafana",
            env={
                "GF_AUTH_ANONYMOUS_ENABLED": "false",
                "GF_USERS_ALLOW_SIGN_UP": "false",
                "GF_ANALYTICS_REPORTING_ENABLED": "false",
                "GF_ANALYTICS_CHECK_FOR_UPDATES": "false",
                "GF_PLUGINS_PREINSTALL_DISABLED": "true",
            },
        )
        gp = grafana["spec"]["template"]["spec"]
        mount(
            gp,
            "sources",
            "/etc/grafana/provisioning/datasources",
            {"configMap": {"name": "grafana-sources"}},
        )
        mount(
            gp,
            "providers",
            "/etc/grafana/provisioning/dashboards",
            {"configMap": {"name": "grafana-providers"}},
        )
        mount(
            gp,
            "dashboards",
            "/var/lib/grafana/dashboards",
            {"configMap": {"name": "grafana-dashboards"}},
        )
        resources = [
            prometheus,
            loki,
            grafana,
            obj("ServiceAccount", "prometheus"),
            obj(
                "ClusterRole",
                "datapulse-metrics",
                rules=[
                    {
                        "apiGroups": [""],
                        "resources": ["nodes"],
                        "verbs": ["get", "list", "watch"],
                    },
                    {
                        "apiGroups": [""],
                        "resources": ["nodes/metrics"],
                        "verbs": ["get"],
                    },
                ],
            ),
            obj(
                "ClusterRoleBinding",
                "datapulse-metrics",
                roleRef={
                    "apiGroup": "rbac.authorization.k8s.io",
                    "kind": "ClusterRole",
                    "name": "datapulse-metrics",
                },
                subjects=[
                    {
                        "kind": "ServiceAccount",
                        "name": "prometheus",
                        "namespace": NAMESPACE,
                    }
                ],
            ),
            config_file(
                "prometheus",
                {
                    "prometheus.yaml": "infrastructure/monitoring/prometheus.yaml",
                    "alerts.yaml": "infrastructure/monitoring/alerts.yaml",
                },
            ),
            config_file("loki", {"loki.yaml": "infrastructure/monitoring/loki.yaml"}),
            config_file(
                "grafana-sources",
                {"sources.yaml": "infrastructure/monitoring/grafana-sources.yaml"},
            ),
            config_file(
                "grafana-providers",
                {"providers.yaml": "infrastructure/monitoring/grafana-providers.yaml"},
            ),
            config_file(
                "grafana-dashboards",
                {
                    "datapulse.json": "infrastructure/monitoring/datapulse-dashboard.json"
                },
            ),
        ]
        for name, port in [("prometheus", 9090), ("loki", 3100), ("grafana", 3000)]:
            resources += [service(name, port), pvc(name, "1Gi")]
        return resources
    raise ValueError("Unknown stage")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage", choices=["namespace", "core", "bootstrap", "application", "monitoring"]
    )
    print(
        json.dumps(
            {
                "apiVersion": "v1",
                "kind": "List",
                "items": render(parser.parse_args().stage),
            },
            indent=2,
        )
    )
