-- Percentil de cada jogador de linha dentro da mesma liga, temporada e posição.
-- Só entra quem jogou o mínimo de minutos (var minutos_minimos). 1 = melhor da amostra.
with base as (
    select * from {{ ref('fct_jogador_temporada') }}
    where amostra_suficiente
      and posicao in ('Defensor', 'Meio-campista', 'Atacante')
)

{% set metricas = [
    'gols_90', 'assistencias_90', 'chutes_alvo_90', 'passes_chave_90', 'passes_90',
    'dribles_certos_90', 'desarmes_90', 'interceptacoes_90', 'duelos_ganhos_90', 'rating'
] %}

select
    jogador_id,
    time_id,
    liga_id,
    temporada,
    nome,
    time,
    posicao,
    idade_na_temporada,
    minutos,
    count(*) over (partition by liga_id, temporada, posicao) as tamanho_amostra,
    {% for m in metricas -%}
    round(percent_rank() over (partition by liga_id, temporada, posicao order by {{ m }}), 3) as pct_{{ m }}{{ ',' if not loop.last }}
    {% endfor %}
from base
