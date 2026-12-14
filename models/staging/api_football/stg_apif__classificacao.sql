select
    time_id::bigint     as time_id,
    temporada::int      as temporada,
    trim(time)          as time,
    posicao::int        as posicao,
    pontos::int         as pontos,
    jogos::int          as jogos,
    vitorias::int       as vitorias,
    empates::int        as empates,
    derrotas::int       as derrotas,
    gols_pro::int       as gols_pro,
    gols_contra::int    as gols_contra,
    saldo_gols::int     as saldo_gols,
    forma               as ultimos_resultados
from {{ source('api_football', 'classificacao') }}
