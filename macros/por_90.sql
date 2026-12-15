-- Converte um total da temporada em "por 90 minutos". Nulo quando não há minutos.
-- A expressão vai entre parênteses: por_90('gols + assistencias') precisa converter a soma,
-- não só as assistências (bug corrigido em 15/12/2026; teste por_90_soma_consistente).
{% macro por_90(coluna) -%}
    case when minutos > 0 then round(({{ coluna }}) * 90.0 / minutos, 3) end
{%- endmacro %}
