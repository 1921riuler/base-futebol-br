-- Tabela do Brasileirão recalculada jogo a jogo a partir do Transfermarkt.
-- Critérios de desempate da CBF: pontos, vitórias, saldo de gols, gols pró.
-- Um teste compara o resultado com a classificação oficial da API-Football.
with jogos as (
    select * from {{ ref('int_partidas_por_time') }}
),

agregado as (
    select
        temporada,
        time_id,
        any_value(time_tm)                   as time_tm,
        count(*)                             as jogos,
        sum(pontos)                          as pontos,
        count(*) filter (where resultado = 'V') as vitorias,
        count(*) filter (where resultado = 'E') as empates,
        count(*) filter (where resultado = 'D') as derrotas,
        sum(gols_pro)                        as gols_pro,
        sum(gols_contra)                     as gols_contra,
        sum(gols_pro) - sum(gols_contra)     as saldo_gols
    from jogos
    group by temporada, time_id
)

select
    *,
    row_number() over (
        partition by temporada
        order by pontos desc, vitorias desc, saldo_gols desc, gols_pro desc
    ) as posicao,
    round(pontos / (jogos * 3.0), 3) as aproveitamento
from agregado
