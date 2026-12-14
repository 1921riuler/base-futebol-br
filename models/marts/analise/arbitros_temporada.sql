-- Perfil de cada árbitro por temporada da Série A: rigor disciplinar, pênaltis e resultado.
select
    arbitro,
    temporada,
    count(*)                                        as jogos,
    round(avg(amarelos), 2)                         as amarelos_por_jogo,
    round(avg(expulsoes), 2)                        as expulsoes_por_jogo,
    round(avg(penaltis), 2)                         as penaltis_por_jogo,
    round(avg(case when vencedor = 'mandante' then 1.0 else 0 end), 3) as taxa_vitoria_mandante
from {{ ref('fct_partidas') }}
where arbitro is not null
group by arbitro, temporada
