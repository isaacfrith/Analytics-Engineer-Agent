# Skill: Run dbt

## Purpose
Safely execute dbt commands against the Databricks SQL Warehouse.

## When to Use
When the user says something like:
- "Run my dbt models"
- "Test the models"
- "Compile the SQL"
- "Check if dbt can connect"
- "Build everything"

## Standard dbt Command Patterns

All dbt commands MUST use these flags:
```
--profiles-dir 02_dbt --project-dir 02_dbt
```

### Debug / Connection Test
```bash
dbt debug --profiles-dir 02_dbt --project-dir 02_dbt
```
Run this first if the user hasn't verified their connection yet.

### Install Packages
```bash
dbt deps --profiles-dir 02_dbt --project-dir 02_dbt
```
Must be run after cloning the repo or adding new packages to `packages.yml`.

### Compile (no execution)
```bash
dbt compile --profiles-dir 02_dbt --project-dir 02_dbt
```
Use to validate SQL syntax without running against Databricks. Also generates
the `manifest.json` which the ManifestTool needs.

### Run All Models
```bash
dbt run --profiles-dir 02_dbt --project-dir 02_dbt
```

### Run Specific Model
```bash
dbt run -s <model_name> --profiles-dir 02_dbt --project-dir 02_dbt
```

### Run Model + Downstream
```bash
dbt run -s <model_name>+ --profiles-dir 02_dbt --project-dir 02_dbt
```

### Run Tests
```bash
dbt test --profiles-dir 02_dbt --project-dir 02_dbt
```

### Run Tests for Specific Model
```bash
dbt test -s <model_name> --profiles-dir 02_dbt --project-dir 02_dbt
```

### Build (Run + Test)
```bash
dbt build --profiles-dir 02_dbt --project-dir 02_dbt
```

### Generate Docs
```bash
dbt docs generate --profiles-dir 02_dbt --project-dir 02_dbt
```
After this, the `ManifestTool` will have fresh lineage data.

## Error Handling

### Connection Failed
If `dbt debug` shows a connection error:
1. Check that `DATABRICKS_HOST`, `DATABRICKS_TOKEN`, and `DATABRICKS_HTTP_PATH`
   are set in `.env`
2. Verify the SQL Warehouse is running (it may be auto-suspended)
3. Check that the PAT token hasn't expired

### Compilation Error
If `dbt compile` fails:
1. Read the error message carefully — it will show the file and line
2. Use the file read tool to view the problematic model
3. Fix the SQL syntax or Jinja templating
4. Re-run `dbt compile` to verify the fix

### Test Failure
If `dbt test` shows failures:
1. Check which test failed (unique, not_null, accepted_values, etc.)
2. Use `databricks_sql` to inspect the offending data
3. Either fix the model logic or update the test if the expectation was wrong

## Important Notes

- **Never** run `dbt run` with `--target prod` from local development.
  The dev target is configured in `profiles.yml` as the default.
- **Always compile before running** if you've just made SQL changes.
- The dev target writes to `dbt_dev_*` schemas to isolate from production.
- After running `dbt docs generate`, use the ManifestTool to explore lineage.
