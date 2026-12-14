-- Converte um total da temporada em "por 90 minutos". Nulo quando não há minutos.
{% macro por_90(coluna) -%}
    case when minutos > 0 then round({{ coluna }} * 90.0 / minutos, 3) end
{%- endmacro %}
