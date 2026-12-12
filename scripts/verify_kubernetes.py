"""Bounded acceptance for this dedicated cluster; optional synthetic consumer failure."""

import argparse
import base64
import json
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from uuid import uuid4

from local_kubernetes import CLUSTER, KUBECONFIG, NAMESPACE, SECRET_FILE, kubectl


def read(url, credentials=None):
    request = urllib.request.Request(url)
    if credentials:
        request.add_header(
            "Authorization", "Basic " + base64.b64encode(credentials.encode()).decode()
        )
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read()


def wait_for(check, label, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2)
    raise AssertionError("Timed out: " + label)


@contextmanager
def forward(service, remote):
    kubectl("rollout", "status", "deployment/" + service, "--timeout=240s")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen(
        [
            "kubectl",
            "--kubeconfig",
            str(KUBECONFIG),
            "--context",
            "kind-" + CLUSTER,
            "-n",
            NAMESPACE,
            "port-forward",
            "--address",
            "127.0.0.1",
            "svc/" + service,
            f"{port}:{remote}",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def verify(inject_failure):
    with (
        forward("api", 8000) as api,
        forward("prometheus", 9090) as prom,
        forward("loki", 3100) as loki,
        forward("grafana", 3000) as grafana,
        forward("frontend", 3000) as frontend,
    ):
        wait_for(lambda: read(api + "/health/database"), "API readiness")
        wait_for(lambda: read(frontend + "/"), "frontend")
        wait_for(lambda: read(prom + "/-/ready"), "Prometheus readiness")
        wait_for(lambda: read(loki + "/ready"), "Loki readiness")
        wait_for(lambda: read(grafana + "/api/health"), "Grafana readiness")
        kubectl(
            "exec", "deployment/api", "--", "python", "-m", "datapulse.verify_stream"
        )
        for _ in range(10):
            read(api + "/api/v1/health")
        browser_request = urllib.request.Request(
            api + "/api/v1/health", headers={"Origin": "http://127.0.0.1:13000"}
        )
        with urllib.request.urlopen(browser_request, timeout=10) as response:
            assert (
                response.headers["Access-Control-Allow-Origin"]
                == "http://127.0.0.1:13000"
            )

        def query(expr):
            response = json.loads(
                read(prom + "/api/v1/query?" + urllib.parse.urlencode({"query": expr}))
            )
            assert response["status"] == "success"
            return response["data"]["result"]

        required = [
            'up{job="datapulse-api"} == 1',
            'up{job="kubelet"} == 1',
            "datapulse_consumer_healthy == 1",
            "datapulse_consumer_lag == 0",
            "datapulse_events_stored_total >= 20",
            "datapulse_etl_duration_seconds_count > 0",
            "datapulse_http_duration_seconds_count > 0",
            'container_memory_working_set_bytes{namespace="datapulse",container="api"} > 0',
            'rate(container_cpu_usage_seconds_total{namespace="datapulse",container="api"}[2m]) >= 0',
        ]
        for expr in required:
            wait_for(lambda expr=expr: query(expr), expr)

        def logs():
            params = urllib.parse.urlencode(
                {
                    "query": '{service_name="datapulse-backend"} |= "request.completed"',
                    "limit": 100,
                }
            )
            data = json.loads(read(loki + "/loki/api/v1/query_range?" + params))
            records = [
                json.loads(line)
                for stream in data["data"]["result"]
                for _, line in stream["values"]
            ]
            return any(
                record.get("trace_id") and record.get("request_id")
                for record in records
            )

        wait_for(logs, "trace-correlated application logs in Loki")
        credentials = (
            "datapulse-admin:" + json.loads(SECRET_FILE.read_text())["grafana"]
        )
        dashboard = json.loads(
            read(grafana + "/api/dashboards/uid/datapulse-local", credentials)
        )
        assert len(dashboard["dashboard"]["panels"]) >= 18
        for source in ("prometheus", "loki"):
            health = json.loads(
                read(grafana + f"/api/datasources/uid/{source}/health", credentials)
            )
            assert health["status"] == "OK", source
        for panel in dashboard["dashboard"]["panels"]:
            if panel["type"] != "logs":
                query(panel["targets"][0]["expr"])
        print(
            "PASS: synthetic ETL, frontend/API, Prometheus request/domain/resource metrics, Loki correlated logs and provisioned Grafana dashboard.",
            flush=True,
        )
        if inject_failure:
            failed_job = str(uuid4())
            manifest = {
                "job_id": failed_job,
                "events": [
                    {"source_id": "synthetic-source-9999", "event_id": str(uuid4())}
                ],
            }
            kubectl(
                "exec",
                "-i",
                "deployment/api",
                "--",
                "python",
                "-m",
                "datapulse.etl_cli",
                "submit",
                input=json.dumps(manifest),
                capture_output=True,
            )
            try:
                kubectl(
                    "exec",
                    "deployment/api",
                    "--",
                    "python",
                    "-m",
                    "datapulse.etl_cli",
                    "run",
                    failed_job,
                    capture_output=True,
                )
            except subprocess.CalledProcessError as error:
                assert (
                    error.returncode == 1
                    and json.loads(error.stdout)["state"] == "failed"
                )
            else:
                raise AssertionError(
                    "Missing synthetic inputs must fail the ETL snapshot"
                )
            wait_for(
                lambda: query(
                    'ALERTS{alertname="DataPulseETLFailed",alertstate="firing"}'
                ),
                "ETL failure alert",
            )
            print(
                "PASS: deliberately incomplete synthetic ETL snapshot failed and its alert fired.",
                flush=True,
            )
            deployment = json.loads(
                kubectl(
                    "get", "deployment", "consumer", "-o", "json", capture_output=True
                ).stdout
            )
            original = deployment["spec"]["replicas"]
            assert original == 1, (
                "Failure test requires the healthy single-consumer baseline"
            )
            try:
                kubectl("scale", "deployment/consumer", "--replicas=0")
                wait_for(
                    lambda: query(
                        'ALERTS{alertname="DataPulseConsumerUnavailable",alertstate="firing"}'
                    ),
                    "consumer failure alert",
                    180,
                )
                try:
                    read(api + "/health/consumer")
                except urllib.error.HTTPError as error:
                    assert error.code == 503
                else:
                    raise AssertionError("Consumer outage must not report healthy")
                wait_for(
                    lambda: query('datapulse_http_requests_total{status="503"} > 0'),
                    "HTTP error metric",
                )
                assert not query("datapulse_consumer_lag"), "Stale lag must be absent"
                print(
                    "PASS: consumer outage detected by health probe and firing Prometheus alert; 503 errors counted.",
                    flush=True,
                )
            finally:
                kubectl("scale", "deployment/consumer", "--replicas=" + str(original))
                kubectl("rollout", "status", "deployment/consumer", "--timeout=180s")
            wait_for(
                lambda: query("datapulse_consumer_healthy == 1"), "consumer recovery"
            )
            wait_for(
                lambda: (
                    not query(
                        'ALERTS{alertname="DataPulseConsumerUnavailable",alertstate="firing"}'
                    )
                ),
                "alert resolution",
            )
            print("PASS: consumer restored and failure alert resolved.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inject-failures",
        action="store_true",
        help="Seed a failed synthetic ETL snapshot and temporarily stop this cluster's consumer; restore replicas in finally",
    )
    verify(parser.parse_args().inject_failures)
