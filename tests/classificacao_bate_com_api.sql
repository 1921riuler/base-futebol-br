-- Prova cruzada entre fontes: a tabela recalculada com os jogos do Transfermarkt
-- tem de bater com a classificação oficial da API-Football.
-- Só compara quando as duas fontes têm o mesmo número de jogos para o time
-- (a classificação da API de uma temporada em andamento pode ser de outra rodada).
-- Retorna as linhas que divergem; o teste passa se não houver nenhuma.
select
    c.temporada,
    c.time_id,
    c.time_tm,
    c.jogos,
    c.pontos      as pontos_calculados,
    a.pontos      as pontos_api,
    c.saldo_gols  as saldo_calculado,
    a.saldo_gols  as saldo_api
from {{ ref('classificacao_calculada') }} c
join {{ ref('stg_apif__classificacao') }} a
  on a.time_id = c.time_id
 and a.temporada = c.temporada
where a.jogos = c.jogos
  and (a.pontos <> c.pontos or a.saldo_gols <> c.saldo_gols)
