-- Fato principal: jogador x time x liga x temporada, com totais, métricas por 90 minutos e taxas.
-- Os "por 90" são recalculados aqui a partir dos totais, para a regra ser uma só.
with base as (
    select * from {{ ref('stg_apif__jogadores') }}
)

select
    jogador_id,
    time_id,
    liga_id,
    temporada,
    nome,
    time,
    posicao,
    idade_na_temporada,
    jogos,
    jogos_titular,
    minutos,
    rating,
    minutos >= {{ var('minutos_minimos') }} as amostra_suficiente,

    gols, assistencias, chutes, chutes_alvo, passes, passes_chave,
    desarmes, interceptacoes, bloqueios, duelos, duelos_ganhos,
    dribles_tentados, dribles_certos, faltas_sofridas, faltas_cometidas,

    {{ por_90('gols') }}              as gols_90,
    {{ por_90('assistencias') }}      as assistencias_90,
    {{ por_90('gols + assistencias') }} as participacoes_gol_90,
    {{ por_90('chutes') }}            as chutes_90,
    {{ por_90('chutes_alvo') }}       as chutes_alvo_90,
    {{ por_90('passes') }}            as passes_90,
    {{ por_90('passes_chave') }}      as passes_chave_90,
    {{ por_90('desarmes') }}          as desarmes_90,
    {{ por_90('interceptacoes') }}    as interceptacoes_90,
    {{ por_90('bloqueios') }}         as bloqueios_90,
    {{ por_90('duelos_ganhos') }}     as duelos_ganhos_90,
    {{ por_90('dribles_certos') }}    as dribles_certos_90,
    {{ por_90('faltas_sofridas') }}   as faltas_sofridas_90,
    {{ por_90('faltas_cometidas') }}  as faltas_cometidas_90,

    round(chutes_alvo / nullif(chutes, 0), 3)            as taxa_chutes_no_alvo,
    round(gols / nullif(chutes, 0), 3)                   as taxa_conversao,
    round(duelos_ganhos / nullif(duelos, 0), 3)          as taxa_duelos_ganhos,
    round(dribles_certos / nullif(dribles_tentados, 0), 3) as taxa_dribles_certos
from base
