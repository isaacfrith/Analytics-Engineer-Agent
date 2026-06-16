# ─── Outputs ──────────────────────────────────────────────────────────────────

output "s3_raw_bucket" {
  description = "S3 bucket for raw data landing zone"
  value       = aws_s3_bucket.raw.id
}

output "ecr_repository_url" {
  description = "ECR repository URL for Docker images"
  value       = aws_ecr_repository.main.repository_url
}

output "glue_job_names" {
  description = "Map of source name → Glue job name"
  value       = { for k, v in aws_glue_job.extraction : k => v.name }
}

output "lambda_orchestrator_arn" {
  description = "ARN of the orchestrator Lambda function"
  value       = aws_lambda_function.orchestrator.arn
}

output "databricks_catalog" {
  description = "Unity Catalog name"
  value       = databricks_catalog.main.name
}

output "databricks_sql_warehouse_id" {
  description = "Databricks SQL Warehouse ID"
  value       = databricks_sql_endpoint.main.id
}

output "databricks_sql_warehouse_http_path" {
  description = "HTTP path for the SQL Warehouse (use in profiles.yml)"
  value       = databricks_sql_endpoint.main.odbc_params[0].path
}

output "github_actions_role_arn" {
  description = "IAM role ARN for GitHub Actions OIDC federation"
  value       = var.github_repo != "" ? aws_iam_role.github_actions[0].arn : "N/A (github_repo not set)"
}
