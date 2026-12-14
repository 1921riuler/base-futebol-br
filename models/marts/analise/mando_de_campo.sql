-- Desempenho em casa e fora por time e temporada.
-- 2020 (portões fechados na pandemia) serve de comparação natural para o efeito da torcida.
with jogos as (
    select * from {{ ref('int_partidas_por_time') }}
)

select
    temporada,
    time_id,
    any_value(time_tm) as time_tm,
    round(avg(pontos) filter (where mando = 'mandante'), 3)  as pontos_por_jogo_casa,
    round(avg(pontos) filter (where mando = 'visitante'), 3) as pontos_por_jogo_fora,
    round(avg(pontos) filter (where mando = 'mandante')
        - avg(pontos) filter (where mando = 'visitante'), 3) as vantagem_casa,
    round(avg(gols_pro) filter (where mando = 'mandante'), 3)  as gols_pro_casa,
    round(avg(gols_pro) filter (where mando = 'visitante'), 3) as gols_pro_fora,
    count(*) filter (where mando = 'mandante')  as jogos_casa,
    count(*) filter (where mando = 'visitante') as jogos_fora
from jogos
group by temporada, time_id
