-- Média de temporada abaixo de 5,5 com 900+ minutos não existe no futebol real (de 2015 a 2025 o mínimo foi ~6,4).
-- Pega o erro da API de 2026, que contava com 0 os jogos no banco, se uma liga ficar sem notas_partida.
select jogador_id, time_id, liga_id, temporada, minutos, rating, rating_api, origem_rating
from {{ ref('fct_jogador_temporada') }}
where minutos >= 900
  and rating < 5.5
