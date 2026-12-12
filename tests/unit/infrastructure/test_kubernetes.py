"""Offline security, deployment and budget invariants without a live cluster."""

import importlib.util
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("manifests", ROOT / "scripts/kubernetes_manifests.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class KubernetesTests(unittest.TestCase):
    def test_failed_dependency_gate_prevents_later_deployment(self):
        operator_spec = importlib.util.spec_from_file_location(
            "operator", ROOT / "scripts/local_kubernetes.py"
        )
        operator = importlib.util.module_from_spec(operator_spec)
        with patch.dict(sys.modules, {"kubernetes_manifests": module}):
            operator_spec.loader.exec_module(operator)
        with (
            patch.object(operator, "KUBECONFIG", Mock(exists=lambda: True)),
            patch.object(
                operator,
                "kubectl",
                side_effect=subprocess.CalledProcessError(1, "readiness"),
            ),
            patch.object(operator, "apply") as apply,
        ):
            with self.assertRaises(subprocess.CalledProcessError):
                operator.stage("monitoring")
            apply.assert_not_called()

    def test_cache_imports_only_node_platform_with_qualified_names(self):
        operator_spec = importlib.util.spec_from_file_location(
            "operator", ROOT / "scripts/local_kubernetes.py"
        )
        operator = importlib.util.module_from_spec(operator_spec)
        with patch.dict(sys.modules, {"kubernetes_manifests": module}):
            operator_spec.loader.exec_module(operator)
        with (
            patch.object(operator, "run", return_value=SimpleNamespace(stdout="aarch64")) as run,
            patch.object(
                operator.subprocess,
                "Popen",
                side_effect=lambda *a, **kw: SimpleNamespace(
                    stdout=io.BytesIO(), wait=lambda timeout: 0
                ),
            ),
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            operator.cache_images()
        imports = [call.args[0] for call in run.call_args_list if "import" in call.args[0]]
        self.assertEqual(len(imports), 5)
        for command in imports:
            self.assertEqual(command[command.index("--platform") + 1], "linux/arm64")
            repository = command[command.index("--base-name") + 1]
            self.assertIn(".", repository.split("/")[0])
            self.assertNotIn("--all-platforms", command)

    def test_capacity_gate_refuses_to_touch_other_clusters(self):
        operator_spec = importlib.util.spec_from_file_location(
            "operator", ROOT / "scripts/local_kubernetes.py"
        )
        operator = importlib.util.module_from_spec(operator_spec)
        with patch.dict(sys.modules, {"kubernetes_manifests": module}):
            operator_spec.loader.exec_module(operator)
        with patch.object(
            operator, "run", return_value=SimpleNamespace(stdout="sentinel-worker\n")
        ) as run:
            with self.assertRaisesRegex(SystemExit, "Capacity gate"):
                operator.create()
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][:2], ["docker", "ps"])

    def resources(self):
        return [
            resource
            for stage in ("namespace", "core", "bootstrap", "application", "monitoring")
            for resource in module.render(stage)
        ]

    def test_runtime_has_no_admin_credentials_or_token(self):
        for resource in self.resources():
            if resource["kind"] != "Deployment":
                continue
            pod = resource["spec"]["template"]["spec"]
            self.assertTrue(pod["securityContext"]["runAsNonRoot"])
            for container in pod["containers"]:
                self.assertEqual(container["securityContext"]["capabilities"]["drop"], ["ALL"])
                self.assertFalse(container["securityContext"]["allowPrivilegeEscalation"])
                for field in (
                    "readinessProbe",
                    "livenessProbe",
                    "startupProbe",
                    "resources",
                ):
                    self.assertIn(field, container)
                if container["name"] in {"api", "consumer"}:
                    self.assertEqual(container["envFrom"][-1], {"secretRef": {"name": "runtime"}})
                    self.assertFalse(pod["automountServiceAccountToken"])
        self.assertFalse(any(resource["kind"] == "Secret" for resource in self.resources()))

    def test_services_private_and_rbac_read_only(self):
        for resource in self.resources():
            if resource["kind"] == "Service":
                self.assertEqual(resource["spec"]["type"], "ClusterIP")
            if resource["kind"] == "ClusterRole":
                for rule in resource["rules"]:
                    self.assertLessEqual(set(rule["verbs"]), {"get", "list", "watch"})
                    self.assertLessEqual(set(rule["resources"]), {"nodes", "nodes/metrics"})

    def test_one_backend_image_and_bounded_memory(self):
        images = {}
        limit_mib = 0
        for resource in self.resources():
            if resource["kind"] != "Deployment":
                continue
            container = resource["spec"]["template"]["spec"]["containers"][0]
            images[container["name"]] = container["image"]
            limit = container["resources"]["limits"]["memory"]
            limit_mib += int(limit[:-2]) * (1024 if limit.endswith("Gi") else 1)
        self.assertEqual(images["api"], images["consumer"])
        self.assertLessEqual(limit_mib, 5 * 1024)
        for image in images.values():
            self.assertTrue(image.startswith("nielsen-datapulse-") or "@sha256:" in image)

    def test_metrics_survive_application_readiness_failure(self):
        services = {r["metadata"]["name"]: r for r in self.resources() if r["kind"] == "Service"}
        self.assertTrue(services["api-metrics"]["spec"]["publishNotReadyAddresses"])
        self.assertFalse(services["api"]["spec"]["publishNotReadyAddresses"])
        self.assertEqual(services["api-metrics"]["spec"]["selector"], {"app": "api"})

    def test_dashboards_disclose_missing_data_and_no_high_cardinality(self):
        dashboard = json.loads(
            (ROOT / "infrastructure/monitoring/datapulse-dashboard.json").read_text()
        )
        self.assertEqual(dashboard["uid"], "datapulse-local")
        metrics = [panel for panel in dashboard["panels"] if panel["type"] != "logs"]
        self.assertGreaterEqual(len(metrics), 10)
        for panel in metrics:
            self.assertEqual(panel["fieldConfig"]["defaults"]["noValue"], "No data")
            self.assertNotIn("job_id", json.dumps(panel))
        self.assertNotIn(
            "insecure_skip_verify",
            (ROOT / "infrastructure/monitoring/prometheus.yaml").read_text(),
        )


if __name__ == "__main__":
    unittest.main()
