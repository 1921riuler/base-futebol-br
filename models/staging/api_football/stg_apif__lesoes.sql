select
    jogador_id::bigint                 as jogador_id,
    temporada::int                     as temporada,
    trim(nome)                         as nome,
    trim(time)                         as time,
    jogos_perdidos_lesao::int          as jogos_perdidos_lesao,
    jogos_perdidos_suspensao::int      as jogos_perdidos_suspensao,
    motivo_mais_comum
from {{ source('api_football', 'lesoes') }}
