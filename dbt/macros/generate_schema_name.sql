{#
    Exact-schema override recommended by the adapter documentation: custom
    schemas are used verbatim so dbt writes into the Alembic-created staging
    and core schemas, never target.schema_staging (D7, D42).
#}
{% macro sqlserver__generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
