variable "project" {
  description = "Short project identifier used in AWS resource names."
  type        = string
  default     = "datapulse"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,24}$", var.project))
    error_message = "Project must be 3-25 lowercase letters, numbers or hyphens."
  }
}

variable "environment" {
  description = "Deployment environment name."
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, staging or prod."
  }
}

variable "aws_region" {
  description = "AWS region for all regional resources."
  type        = string
  default     = "us-east-1"
}

variable "vpc_cidr" {
  description = "CIDR block for the application VPC."
  type        = string
  default     = "10.42.0.0/16"
}

variable "availability_zones" {
  description = "Availability zones for private and public subnets."
  type        = list(string)
}

variable "backend_image" {
  description = "Backend container image URI. Must be supplied by release automation."
  type        = string
}

variable "frontend_image" {
  description = "Frontend container image URI. Must be supplied by release automation."
  type        = string
}

variable "database_url_secret_arn" {
  description = "Optional Secrets Manager ARN containing DATAPULSE_DATABASE_URL."
  type        = string
  default     = null
}

variable "object_secret_key_secret_arn" {
  description = "Optional Secrets Manager ARN containing DATAPULSE_OBJECT_SECRET_KEY."
  type        = string
  default     = null
}

variable "desired_count" {
  description = "ECS desired task count for API, consumer and frontend services."
  type        = number
  default     = 1

  validation {
    condition     = var.desired_count >= 1 && var.desired_count <= 4
    error_message = "Desired count must remain between 1 and 4 until capacity is re-reviewed."
  }
}

variable "app_cpu" {
  description = "Fargate CPU units per application task."
  type        = number
  default     = 512
}

variable "app_memory" {
  description = "Fargate memory MiB per application task."
  type        = number
  default     = 1024
}

variable "db_instance_class" {
  description = "RDS PostgreSQL instance class."
  type        = string
  default     = "db.t4g.micro"
}

variable "db_allocated_storage_gib" {
  description = "Initial RDS storage allocation."
  type        = number
  default     = 20

  validation {
    condition     = var.db_allocated_storage_gib >= 20 && var.db_allocated_storage_gib <= 100
    error_message = "Database storage must remain in the reviewed 20-100 GiB range."
  }
}

variable "enable_nat_gateway" {
  description = "Enable managed NAT gateways. Disabled by default to avoid idle spend."
  type        = bool
  default     = false
}

variable "enable_msk" {
  description = "Enable Amazon MSK for Kafka-compatible transport. Expensive; requires explicit approval."
  type        = bool
  default     = false
}

variable "enable_container_insights" {
  description = "Enable ECS Container Insights."
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "CloudWatch log retention for application and monitoring logs."
  type        = number
  default     = 30

  validation {
    condition     = contains([7, 14, 30, 60, 90], var.log_retention_days)
    error_message = "Log retention must be one of 7, 14, 30, 60 or 90 days."
  }
}

variable "monthly_budget_limit_usd" {
  description = "Budget alarm threshold for reviewed monthly AWS spend."
  type        = number
  default     = 75
}

variable "alert_email" {
  description = "Optional operator email for budget and CloudWatch alarm notifications."
  type        = string
  default     = ""
}
