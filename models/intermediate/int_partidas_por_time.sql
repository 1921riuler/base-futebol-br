-- Cada jogo vira duas linhas: uma do ponto de vista do mandante e outra do visitante.
-- É a base para tabela de classificação, mando de campo e qualquer métrica por time.
with partidas as (
    select * from {{ ref('stg_tm__partidas') }}
),

por_time as (
    select
        partida_id, temporada, data_jogo, rodada, arbitro,
        'mandante'            as mando,
        mandante_id           as time_id,
        mandante_tm           as time_tm,
        visitante_id          as adversario_id,
        gols_mandante         as gols_pro,
        gols_visitante        as gols_contra,
        amarelos_mandante     as amarelos,
        vermelhos_mandante + segundo_amarelo_mandante as expulsoes,
        penaltis_mandante     as penaltis_a_favor
    from partidas

    union all

    select
        partida_id, temporada, data_jogo, rodada, arbitro,
        'visitante',
        visitante_id,
        visitante_tm,
        mandante_id,
        gols_visitante,
        gols_mandante,
        amarelos_visitante,
        vermelhos_visitante + segundo_amarelo_visitante,
        penaltis_visitante
    from partidas
)

select
    *,
    case
        when gols_pro > gols_contra then 'V'
        when gols_pro = gols_contra then 'E'
        else 'D'
    end as resultado,
    case
        when gols_pro > gols_contra then 3
        when gols_pro = gols_contra then 1
        else 0
    end as pontos
from por_time
