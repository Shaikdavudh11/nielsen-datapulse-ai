"""Offline CI/CD and Terraform safety invariants."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text()


def test_terraform_blueprint_covers_required_aws_capabilities() -> None:
    terraform = "\n".join(
        path.read_text() for path in (ROOT / "infrastructure/terraform").glob("*.tf")
    )
    for resource in (
        "aws_vpc",
        "aws_subnet",
        "aws_iam_role",
        "aws_ecs_cluster",
        "aws_ecs_service",
        "aws_s3_bucket",
        "aws_db_instance",
        "aws_cloudwatch_log_group",
        "aws_budgets_budget",
    ):
        assert resource in terraform
    assert 'default     = false' in read("infrastructure/terraform/variables.tf")
    assert "aws_msk_cluster" in terraform
    assert "var.enable_msk ? 1 : 0" in terraform


def test_environment_examples_do_not_enable_expensive_defaults_or_store_secrets() -> None:
    for env in ("dev", "prod"):
        example = read(f"infrastructure/terraform/environments/{env}/terraform.tfvars.example")
        assert "enable_msk               = false" in example
        assert "enable_nat_gateway       = false" in example
        assert "password" not in example.lower()
        assert "secret" not in example.lower()
    ignore = read(".gitignore")
    for pattern in ("*.tfstate", "*.tfvars", "*.tfplan", ".terraform/"):
        assert pattern in ignore


def test_pull_request_workflow_enforces_validation_without_deploying() -> None:
    workflow = read(".github/workflows/pr-validation.yml")
    for job in (
        "backend:",
        "frontend:",
        "dependency-scan:",
        "container-builds:",
        "security-scan:",
        "deployment-validation:",
        "required-checks:",
    ):
        assert job in workflow
    for command in (
        "uv run pytest",
        "npm test",
        "npm audit",
        "docker/build-push-action",
        "scan-type: image",
        "image-ref: nielsen-datapulse-backend:ci",
        "image-ref: nielsen-datapulse-frontend:ci",
        "github/codeql-action",
        "terraform -chdir=infrastructure/terraform validate",
        "docker compose --env-file .local/compose.env "
        "-f infrastructure/docker/compose.yaml config --quiet",
    ):
        assert command in workflow
    assert workflow.count("load: true") == 2
    assert workflow.count("aquasecurity/trivy-action@v0.36.0") >= 3
    assert "terraform apply" not in workflow
    assert "push: true" not in workflow


def test_terraform_storage_and_network_hardening_are_explicit() -> None:
    terraform = read("infrastructure/terraform/main.tf")
    for expected in (
        'resource "aws_s3_bucket_versioning" "artifacts"',
        'status = "Enabled"',
        'resource "aws_s3_bucket_lifecycle_configuration" "artifacts"',
        'noncurrent_days = 30',
        'resource "aws_security_group_rule" "app_to_database"',
        'resource "aws_security_group_rule" "database_from_app"',
        'resource "aws_security_group_rule" "app_to_kafka"',
        'resource "aws_security_group_rule" "kafka_from_app"',
        "description              = \"PostgreSQL to managed database\"",
        "security_group_id        = aws_security_group.app.id",
        "source_security_group_id = aws_security_group.database.id",
        "description              = \"Kafka-compatible transport to optional MSK\"",
        "source_security_group_id = aws_security_group.kafka.id",
        "source_security_group_id = aws_security_group.app.id",
    ):
        assert expected in terraform


def test_branch_ruleset_requires_prs_and_aggregate_check() -> None:
    ruleset = json.loads(read(".github/rulesets/default-branch.json"))
    rule_types = {rule["type"] for rule in ruleset["rules"]}
    assert {"pull_request", "required_status_checks", "deletion", "non_fast_forward"} <= rule_types
    status_rule = next(
        rule for rule in ruleset["rules"] if rule["type"] == "required_status_checks"
    )
    checks = status_rule["parameters"]["required_status_checks"]
    assert checks == [{"context": "Required PR checks"}]
