# ─── Databricks Unity Catalog ─────────────────────────────────────────────────
# Creates the catalog, schemas, and agent_registry table.
# Requires the Databricks provider to be configured with workspace credentials.

# Unity Catalog Catalog
resource "databricks_catalog" "main" {
  name    = var.databricks_catalog_name
  comment = "Supercharged Analyst - analytics data catalog"

  properties = {
    purpose = "analytics"
  }
}

# Unity Catalog Schemas (one per dbt layer + agent_registry)
resource "databricks_schema" "layers" {
  for_each = toset(local.uc_schemas)

  catalog_name = databricks_catalog.main.name
  name         = each.value
  comment      = "Schema for ${replace(each.value, "_", " ")} layer"
}

# ─── Agent Registry Table ─────────────────────────────────────────────────────
# Append-only audit log for agent/skill version snapshots.
resource "databricks_sql_table" "agent_snapshots" {
  catalog_name = databricks_catalog.main.name
  schema_name  = "agent_registry"
  name         = "agent_snapshots"
  table_type   = "MANAGED"

  column {
    name = "snapshot_id"
    type = "BIGINT"
  }

  column {
    name = "snapshot_type"
    type = "STRING"
  }

  column {
    name = "name"
    type = "STRING"
  }

  column {
    name = "content_hash"
    type = "STRING"
  }

  column {
    name = "content_preview"
    type = "STRING"
  }

  column {
    name = "snapshot_at"
    type = "TIMESTAMP"
  }

  comment = "Append-only audit log of agent instruction and skill definition changes"

  depends_on = [databricks_schema.layers]
}

# ─── Databricks SQL Warehouse ─────────────────────────────────────────────────
# Serverless SQL Warehouse for dbt and agent queries.
resource "databricks_sql_endpoint" "main" {
  name             = "${var.project_name}-warehouse"
  cluster_size     = "2X-Small"
  auto_stop_mins   = 10
  warehouse_type   = "PRO"
  enable_serverless_compute = true

  tags {
    custom_tags {
      key   = "Project"
      value = var.project_name
    }
  }
}
