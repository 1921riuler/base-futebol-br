-- Nota de cada jogador em cada partida, só de quem entrou em campo.
-- Nota 0 ou vazia quer dizer que a API não avaliou o jogador naquele jogo: vira nula e não entra na média.
select
    fixture_id::bigint                                   as partida_id,
    liga_id::int                                         as liga_id,
    temporada::int                                       as temporada,
    data::date                                           as data,
    time_id::bigint                                      as time_id,
    jogador_id::bigint                                   as jogador_id,
    minutos::int                                         as minutos,
    titular::int = 1                                     as titular,
    case when try_cast(rating as double) > 0 then try_cast(rating as double) end as rating
from {{ source('api_football', 'notas_partida') }}
where minutos > 0
  and jogador_id > 0  -- a API usa id 0 para jogador não identificado
-- Em ~65 casos (de ~154 mil) a API repete o mesmo id em dois jogadores da mesma partida, com minutos e notas
-- diferentes; sem como saber qual é o certo, as duas linhas ficam de fora.
qualify count(*) over (partition by fixture_id, jogador_id) = 1
