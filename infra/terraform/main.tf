# ─── Providers ────────────────────────────────────────────────────────────────
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    databricks = {
      source  = "databricks/databricks"
      version = "~> 1.50"
    }
  }

  # Remote state in S3 — uncomment and configure after initial bootstrap
  # backend "s3" {
  #   bucket         = "supercharged-analyst-tfstate"
  #   key            = "terraform.tfstate"
  #   region         = "us-east-1"
  #   dynamodb_table = "terraform-locks"
  #   encrypt        = true
  # }
}

provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile

  default_tags {
    tags = {
      Project     = "supercharged-analyst"
      ManagedBy   = "terraform"
      Environment = var.environment
    }
  }
}

# ─── Databricks Provider ──────────────────────────────────────────────────────
# For workspace provisioning, use the "MWS" (multi-workspace) provider first,
# then switch to the workspace-level provider for Unity Catalog resources.
provider "databricks" {
  alias = "mws"
  host  = "https://accounts.cloud.databricks.com"
  # Authenticate via env vars: DATABRICKS_ACCOUNT_ID, DATABRICKS_USERNAME, DATABRICKS_PASSWORD
  # or DATABRICKS_TOKEN for account-level operations
}

provider "databricks" {
  host  = var.databricks_host
  token = var.databricks_token
}

# ─── Data Sources ─────────────────────────────────────────────────────────────
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}
