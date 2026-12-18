{#
    Deterministic surrogate key: lowercase SHA-256 hex over the delimited
    natural key (star-schema-design.md). Parts are SQL expressions joined by
    '|'; style 2 renders hex without the 0x prefix, LOWER normalises case.
#}
{% macro sha256_sk(parts) -%}
LOWER(CONVERT(CHAR(64), HASHBYTES('SHA2_256', {{ parts | join(" + '|' + ") }}), 2))
{%- endmacro %}
