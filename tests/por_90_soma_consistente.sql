-- participacoes_gol_90 tem de ser gols_90 + assistencias_90 (com folga de arredondamento).
-- Pega erro de precedência na macro por_90 quando a expressão é uma soma.
select jogador_id, time_id, liga_id, temporada, participacoes_gol_90, gols_90, assistencias_90
from {{ ref('fct_jogador_temporada') }}
where minutos > 0
  and abs(participacoes_gol_90 - (gols_90 + assistencias_90)) > 0.01
