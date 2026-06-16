# ─── Computed Locals ──────────────────────────────────────────────────────────
locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name

  # Resource naming convention
  name_prefix = "${var.project_name}-${var.environment}"

  # ECR repository URI
  ecr_repo_uri = "${local.account_id}.dkr.ecr.${local.region}.amazonaws.com/${var.project_name}"

  # S3 paths
  raw_prefix = "raw/"

  # Glue script S3 key prefix
  glue_scripts_prefix = "glue-scripts/"

  # Unity Catalog schemas to create
  uc_schemas = [
    "raw",
    "staging_warehouses",
    "warehouses",
    "staging_marts",
    "marts",
    "dbt_dev",
    "agent_registry",
  ]
}
