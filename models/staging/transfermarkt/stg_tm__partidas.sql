-- Uma linha por jogo da Série A no Transfermarkt, já com o time_id da API-Football.
with origem as (
    select * from {{ source('transfermarkt', 'jogos_arbitragem') }}
),

de_para as (
    select * from {{ ref('de_para_times_tm') }}
)

select
    o.id::bigint                        as partida_id,
    o.temporada::int                    as temporada,
    o.data::date                        as data_jogo,
    try_cast(regexp_extract(o.rodada::varchar, '(\d+)', 1) as int) as rodada,
    trim(o.arbitro)                     as arbitro,
    o.mandante                          as mandante_tm,
    dm.time_id                          as mandante_id,
    o.visitante                         as visitante_tm,
    dv.time_id                          as visitante_id,
    o.gols_mandante::int                as gols_mandante,
    o.gols_visitante::int               as gols_visitante,
    o.amarelos_mandante::int            as amarelos_mandante,
    o.segundo_amarelo_mandante::int     as segundo_amarelo_mandante,
    o.vermelhos_mandante::int           as vermelhos_mandante,
    o.penaltis_mandante::int            as penaltis_mandante,
    o.amarelos_visitante::int           as amarelos_visitante,
    o.segundo_amarelo_visitante::int    as segundo_amarelo_visitante,
    o.vermelhos_visitante::int          as vermelhos_visitante,
    o.penaltis_visitante::int           as penaltis_visitante
from origem o
left join de_para dm on dm.time_tm = o.mandante
left join de_para dv on dv.time_tm = o.visitante
