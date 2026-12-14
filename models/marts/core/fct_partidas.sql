-- Um jogo da Série A por linha (2020-2026, Transfermarkt), com resultado e totais de cartões.
select
    partida_id,
    temporada,
    data_jogo,
    rodada,
    arbitro,
    mandante_id,
    visitante_id,
    mandante_tm,
    visitante_tm,
    gols_mandante,
    gols_visitante,
    case
        when gols_mandante > gols_visitante then 'mandante'
        when gols_mandante = gols_visitante then 'empate'
        else 'visitante'
    end as vencedor,
    amarelos_mandante + amarelos_visitante                    as amarelos,
    vermelhos_mandante + vermelhos_visitante
      + segundo_amarelo_mandante + segundo_amarelo_visitante  as expulsoes,
    penaltis_mandante + penaltis_visitante                    as penaltis
from {{ ref('stg_tm__partidas') }}
