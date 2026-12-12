output "vpc_id" {
  description = "Application VPC ID."
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Private subnet IDs for application workloads."
  value       = aws_subnet.private[*].id
}

output "ecs_cluster_name" {
  description = "ECS cluster name."
  value       = aws_ecs_cluster.main.name
}

output "artifact_bucket" {
  description = "Private S3 artifact bucket name."
  value       = aws_s3_bucket.artifacts.bucket
}

output "database_endpoint" {
  description = "RDS endpoint for internal runtime configuration."
  value       = aws_db_instance.postgres.address
  sensitive   = true
}

output "msk_enabled" {
  description = "Whether the optional MSK cluster is enabled."
  value       = var.enable_msk
}
