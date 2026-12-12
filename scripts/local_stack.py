"""Operate only this project's local Compose stack; never remove persistent volumes."""

import argparse
import os
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".local/compose.env"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["init", "build", "up", "down", "status", "generate", "verify"]
    )
    args = parser.parse_args()
    if args.command == "init":
        ENV.parent.mkdir(mode=0o700, exist_ok=True)
        if ENV.exists():
            print("Existing local credentials preserved.")
            return
        descriptor = os.open(ENV, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as file:
            for name in [
                "POSTGRES_PASSWORD",
                "APP_DATABASE_PASSWORD",
                "MINIO_ROOT_PASSWORD",
                "OBJECT_SECRET_KEY",
            ]:
                file.write(f"{name}={secrets.token_hex(32)}\n")
        print("Created ignored local credential file with mode 0600.")
        return
    if not ENV.exists():
        parser.error("Run init first; credentials are not printed or committed.")
    base = [
        "docker",
        "compose",
        "--project-name",
        "nielsen-datapulse-ai",
        "--env-file",
        str(ENV),
        "-f",
        str(ROOT / "infrastructure/docker/compose.yaml"),
    ]
    commands = {
        "build": ["build"],
        "up": ["up", "-d", "--wait", "--wait-timeout", "180"],
        "down": ["down"],
        "status": ["ps"],
        "generate": ["exec", "-T", "api", "python", "-m", "datapulse.cli", "generate"],
        "verify": ["exec", "-T", "api", "python", "-m", "datapulse.verify_stream"],
    }
    subprocess.run(base + commands[args.command], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
