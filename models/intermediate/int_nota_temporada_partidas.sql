-- Nota da temporada recalculada a partir das notas por partida: média simples dos jogos em que o jogador
-- entrou em campo e foi avaliado (a mesma regra que a API usava até 2025).
select
    jogador_id,
    time_id,
    liga_id,
    temporada,
    round(avg(rating), 4)  as rating_partidas,
    count(rating)          as jogos_com_nota
from {{ ref('stg_apif__notas_partida') }}
group by 1, 2, 3, 4
having count(rating) > 0
