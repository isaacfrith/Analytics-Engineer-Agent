-- ─── Agent Registry: Unity Catalog DDL ─────────────────────────────────────────
-- Append-only audit log for agent instruction and skill definition changes.
-- Provisioned by Terraform (databricks.tf), but this file serves as the
-- reference DDL and can be run manually if needed.
--
-- Usage:
--   Execute this in the Databricks SQL Editor or via the CLI:
--     databricks sql execute --statement "$(cat schema.sql)"

CREATE TABLE IF NOT EXISTS supercharged_analyst.agent_registry.agent_snapshots (
    snapshot_id     BIGINT GENERATED ALWAYS AS IDENTITY,
    snapshot_type   STRING NOT NULL COMMENT 'Type: agent or skill',
    name            STRING NOT NULL COMMENT 'Identifier (e.g. AGENT.md, add_data_source)',
    content_hash    STRING NOT NULL COMMENT 'SHA-256 prefix of the content',
    content_preview STRING          COMMENT 'First 500 chars of the content',
    snapshot_at     TIMESTAMP NOT NULL COMMENT 'When this snapshot was taken (UTC)'
)
COMMENT 'Append-only audit log of agent instruction and skill definition changes'
TBLPROPERTIES (
    'delta.appendOnly' = 'true'
);
