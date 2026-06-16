# ─── AWS Secrets Manager ──────────────────────────────────────────────────────
# Placeholder secret for Databricks PAT (value set manually or via CI).

resource "aws_secretsmanager_secret" "databricks_pat" {
  name        = "${var.project_name}-databricks-pat"
  description = "Databricks Personal Access Token for dbt runner and orchestrator"

  tags = {
    Name = "Databricks PAT"
  }
}

# Note: The actual secret value is NOT managed by Terraform.
# Set it manually after provisioning:
#   aws secretsmanager put-secret-value \
#     --secret-id supercharged-analyst-databricks-pat \
#     --secret-string '{"token": "dapi..."}'

# ─── Per-source API key secrets ───────────────────────────────────────────────
resource "aws_secretsmanager_secret" "source_api_keys" {
  for_each = var.sources

  name        = "${var.project_name}-${each.value.secret_name}"
  description = "API key for ${each.key} data source extraction"

  tags = {
    Source = each.key
  }
}
