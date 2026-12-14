select
    id::bigint      as partida_id,
    temporada::int  as temporada,
    lado,
    tipo,
    motivo
from {{ source('transfermarkt', 'cartoes') }}
