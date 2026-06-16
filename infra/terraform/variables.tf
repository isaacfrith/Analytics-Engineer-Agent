# ─── General ──────────────────────────────────────────────────────────────────
variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

variable "aws_profile" {
  description = "AWS CLI profile to use"
  type        = string
  default     = "default"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "supercharged-analyst"
}

# ─── Databricks ───────────────────────────────────────────────────────────────
variable "databricks_host" {
  description = "Databricks workspace URL (e.g. https://xxx.cloud.databricks.com)"
  type        = string
}

variable "databricks_token" {
  description = "Databricks PAT token for provider authentication"
  type        = string
  sensitive   = true
}

variable "databricks_catalog_name" {
  description = "Unity Catalog name for the project"
  type        = string
  default     = "supercharged_analyst"
}

# ─── S3 ───────────────────────────────────────────────────────────────────────
variable "s3_raw_bucket_name" {
  description = "S3 bucket name for raw data landing zone. Must be globally unique."
  type        = string
}

# ─── GitHub Actions OIDC ──────────────────────────────────────────────────────
variable "github_repo" {
  description = "GitHub repo in 'org/repo' format for OIDC federation"
  type        = string
  default     = ""
}

# ─── Data Sources ─────────────────────────────────────────────────────────────
variable "sources" {
  description = <<-EOT
    Map of data sources to onboard. Each key is the source name.
    Example:
      sources = {
        stripe = {
          schedule    = "rate(1 day)"
          glue_script = "01_extraction/stripe/main.py"
          secret_name = "stripe-api-key"
        }
      }
  EOT
  type = map(object({
    schedule    = string    # EventBridge schedule expression
    glue_script = string    # Path to the extraction Python script
    secret_name = string    # Secrets Manager secret name for API key
  }))
  default = {}
}
