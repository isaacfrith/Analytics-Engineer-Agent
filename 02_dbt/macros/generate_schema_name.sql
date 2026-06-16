{#-
  generate_schema_name.sql — Unity Catalog-aware schema naming macro.

  In Databricks with Unity Catalog, schemas live inside a catalog:
    <catalog>.<schema>.<table>

  This macro ensures that:
  - In dev, all schemas are prefixed with "dbt_dev_" to isolate development runs
  - In prod, schemas are exactly as defined in dbt_project.yml (no prefix)
  - Custom schema overrides (e.g. from schema.yml) are respected
-#}

{% macro generate_schema_name(custom_schema_name, node) -%}
  {%- set default_schema = target.schema -%}

  {%- if custom_schema_name is none -%}
    {# No override — use the target schema from profiles.yml #}
    {{ default_schema | trim }}

  {%- elif target.name == 'dev' -%}
    {# Dev: prefix with dbt_dev_ to keep isolated from prod #}
    dbt_dev_{{ custom_schema_name | trim }}

  {%- else -%}
    {# Prod: use the custom schema name exactly as defined #}
    {{ custom_schema_name | trim }}

  {%- endif -%}
{%- endmacro %}
