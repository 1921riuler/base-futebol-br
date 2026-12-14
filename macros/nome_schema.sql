-- Usa o nome do schema exatamente como configurado (staging, core, analise...),
-- sem o prefixo padrão do dbt ("main_staging").
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema }}{%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
