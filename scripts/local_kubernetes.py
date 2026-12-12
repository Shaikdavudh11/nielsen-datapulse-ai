"""Operate only the dedicated local DataPulse kind cluster, one explicit stage at a time."""

import argparse
import json
import os
import secrets
import subprocess
import time

from kubernetes_manifests import CLUSTER, IMAGES, NAMESPACE, ROOT, obj, render

LOCAL = ROOT / ".local"
KUBECONFIG = LOCAL / "kubeconfig.nielsen"
SECRET_FILE = LOCAL / "kubernetes-secrets.json"
NODE = CLUSTER + "-control-plane"


def run(args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def kubectl(*args, **kwargs):
    return run(
        [
            "kubectl",
            "--kubeconfig",
            str(KUBECONFIG),
            "--context",
            "kind-" + CLUSTER,
            "--namespace",
            NAMESPACE,
            "--request-timeout=30s",
            *args,
        ],
        **kwargs,
    )


def apply(resources):
    kubectl(
        "apply",
        "-f",
        "-",
        input=json.dumps({"apiVersion": "v1", "kind": "List", "items": resources}),
    )


def init():
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    if SECRET_FILE.exists():
        print("Existing local Kubernetes credentials preserved.")
        return
    values = {
        key: secrets.token_hex(32)
        for key in ("owner", "runtime", "minio", "object", "grafana")
    }
    with os.fdopen(
        os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
    ) as handle:
        json.dump(values, handle)
    print("Generated ignored Kubernetes credentials with mode 0600.")


def apply_secrets():
    values = json.loads(SECRET_FILE.read_text())
    runtime = {
        "DATAPULSE_DATABASE_URL": f"postgresql+psycopg://datapulse_app:{values['runtime']}@postgres:5432/datapulse",
        "DATAPULSE_OBJECT_ACCESS_KEY": "datapulse-pipeline",
        "DATAPULSE_OBJECT_SECRET_KEY": values["object"],
    }
    configs = {
        "postgres": {"POSTGRES_PASSWORD": values["owner"]},
        "minio": {
            "MINIO_ROOT_USER": "datapulse-local-admin",
            "MINIO_ROOT_PASSWORD": values["minio"],
        },
        "runtime": runtime,
        "bootstrap": {
            **runtime,
            "BOOTSTRAP_DATABASE_URL": f"postgresql+psycopg://datapulse_owner:{values['owner']}@postgres:5432/datapulse",
            "APP_DATABASE_PASSWORD": values["runtime"],
            "MINIO_ROOT_USER": "datapulse-local-admin",
            "MINIO_ROOT_PASSWORD": values["minio"],
        },
        "grafana": {
            "GF_SECURITY_ADMIN_USER": "datapulse-admin",
            "GF_SECURITY_ADMIN_PASSWORD": values["grafana"],
        },
    }
    # Secret payloads go through stdin, never arguments, logs or generated tracked files.
    kubectl(
        "apply",
        "-f",
        "-",
        input=json.dumps(
            {
                "apiVersion": "v1",
                "kind": "List",
                "items": [
                    obj("Secret", name, type="Opaque", stringData=data)
                    for name, data in configs.items()
                ],
            }
        ),
        stdout=subprocess.DEVNULL,
    )
    print("Applied scoped Secrets without displaying their values.")


def build():
    if NODE in capacity_gate():
        raise SystemExit(
            "Stop the dedicated node before building to reserve machine capacity."
        )
    for image, dockerfile in [
        (IMAGES["api"], "Backend"),
        (IMAGES["frontend"], "Frontend"),
        (IMAGES["minio"], "MinIO"),
    ]:
        run(
            [
                "docker",
                "build",
                "-t",
                image,
                "-f",
                str(ROOT / f"infrastructure/docker/{dockerfile}.Dockerfile"),
                str(ROOT),
            ]
        )


def cache_images():
    """Load only the node architecture, retaining fully qualified OCI references."""
    architecture = run(
        ["docker", "exec", NODE, "uname", "-m"], capture_output=True
    ).stdout.strip()
    platform = {"aarch64": "linux/arm64", "x86_64": "linux/amd64"}[architecture]
    for name in ("postgres", "redpanda", "prometheus", "loki", "grafana"):
        image = IMAGES[name]
        run(["docker", "pull", image])
        base = image.split("@")[0].rsplit(":", 1)[0]
        if "/" not in base:
            base = "docker.io/library/" + base
        elif "." not in base.split("/")[0]:
            base = "docker.io/" + base
        export = subprocess.Popen(
            ["docker", "image", "save", image], stdout=subprocess.PIPE
        )
        try:
            run(
                [
                    "docker",
                    "exec",
                    "-i",
                    NODE,
                    "ctr",
                    "--namespace=k8s.io",
                    "images",
                    "import",
                    "--platform",
                    platform,
                    "--base-name",
                    base,
                    "--digests",
                    "-",
                ],
                stdin=export.stdout,
                stdout=subprocess.DEVNULL,
            )
        finally:
            if export.stdout:
                export.stdout.close()
            if export.wait(timeout=60):
                raise RuntimeError("Image export failed")
        print("Cached node platform: " + name, flush=True)


def capacity_gate():
    running = run(
        [
            "docker",
            "ps",
            "--filter",
            "label=io.x-k8s.kind.cluster",
            "--format",
            "{{.Names}}",
        ],
        capture_output=True,
    ).stdout.splitlines()
    if any(name != NODE for name in running):
        raise SystemExit(
            "Capacity gate: other local kind nodes are running. Stop them only with owner approval before starting this cluster."
        )
    return running


def start():
    capacity_gate()
    run(["docker", "start", NODE])
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            kubectl("get", "--raw=/readyz", "--request-timeout=3s", capture_output=True)
            break
        except subprocess.CalledProcessError:
            time.sleep(2)
    else:
        raise SystemExit("Dedicated Kubernetes API did not become ready")
    kubectl("wait", "--for=condition=Ready", "node/" + NODE, "--timeout=180s")


def create():
    running = capacity_gate()
    if (
        CLUSTER
        not in run(["kind", "get", "clusters"], capture_output=True).stdout.splitlines()
    ):
        run(
            [
                "kind",
                "create",
                "cluster",
                "--name",
                CLUSTER,
                "--image",
                IMAGES["node"],
                "--kubeconfig",
                str(KUBECONFIG),
                "--config",
                str(ROOT / "infrastructure/kubernetes/kind.yaml"),
                "--wait",
                "120s",
            ]
        )
        os.chmod(KUBECONFIG, 0o600)
    elif not KUBECONFIG.exists():
        raise SystemExit(
            "Cluster exists but its dedicated kubeconfig is missing; recover it explicitly."
        )
    elif NODE not in running:
        start()
    for image in (IMAGES["api"], IMAGES["frontend"], IMAGES["minio"]):
        run(["kind", "load", "docker-image", "--name", CLUSTER, image])
    apply(render("namespace"))
    apply_secrets()


def stage(name):
    if not KUBECONFIG.exists():
        raise SystemExit("Create the dedicated cluster first.")
    prerequisites = {
        "bootstrap": ("postgres", "minio", "redpanda"),
        "application": ("postgres", "minio", "redpanda"),
        "monitoring": ("api", "consumer", "frontend"),
    }
    for dependency in prerequisites.get(name, ()):
        kubectl("rollout", "status", "deployment/" + dependency, "--timeout=240s")
    if name == "application":
        kubectl(
            "wait", "--for=condition=complete", "job/bootstrap-p07", "--timeout=180s"
        )
    if name == "bootstrap":
        current = kubectl(
            "get",
            "job",
            "bootstrap-p07",
            "--ignore-not-found",
            "-o",
            "json",
            capture_output=True,
        ).stdout
        if current:
            if json.loads(current).get("status", {}).get("active", 0):
                raise SystemExit("Bootstrap is already active; wait before rerunning.")
            kubectl("delete", "job", "bootstrap-p07", "--wait=true")
    if name == "monitoring":
        cert = run(
            ["docker", "exec", NODE, "cat", "/var/lib/kubelet/pki/kubelet.crt"],
            capture_output=True,
        ).stdout
        if "PRIVATE KEY" in cert or "BEGIN CERTIFICATE" not in cert:
            raise SystemExit("Expected only a public kubelet certificate")
        apply([obj("ConfigMap", "kubelet-ca", data={"ca.crt": cert})])
    resources = render(name)
    for resource in resources:
        if resource["kind"] == "Deployment":
            template = resource["spec"]["template"]
            image = template["spec"]["containers"][0]["image"]
            if image.startswith("nielsen-datapulse-"):
                image_id = run(
                    ["docker", "image", "inspect", image, "--format", "{{.Id}}"],
                    capture_output=True,
                ).stdout.strip()
                template["metadata"]["annotations"] = {"datapulse/image-id": image_id}
    apply(resources)
    if name == "bootstrap":
        kubectl(
            "wait", "--for=condition=complete", "job/bootstrap-p07", "--timeout=180s"
        )
    for resource in resources:
        if resource["kind"] == "Deployment":
            kubectl(
                "rollout",
                "status",
                "deployment/" + resource["metadata"]["name"],
                "--timeout=240s",
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "init",
            "cache",
            "build",
            "create",
            "core",
            "bootstrap",
            "application",
            "monitoring",
            "status",
            "stop",
            "start",
        ],
    )
    args = parser.parse_args()
    if args.command == "init":
        init()
    elif args.command == "build":
        build()
    elif args.command == "create":
        create()
    elif args.command == "cache":
        cache_images()
    elif args.command in {"core", "bootstrap", "application", "monitoring"}:
        stage(args.command)
    elif args.command == "status":
        kubectl("get", "pods,deployments,jobs,pvc")
    elif args.command == "start":
        start()
    else:
        # Never delete a cluster, PVC or another project's containers.
        run(["docker", "stop", "--timeout=60", NODE])


if __name__ == "__main__":
    main()
