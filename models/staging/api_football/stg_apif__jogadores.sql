-- Jogador x time x liga x temporada, com tipos corrigidos e posição em português.
-- As colunas "_90" da origem são descartadas: os marts recalculam a partir dos totais.
--
-- Idade: a origem tem cerca de 250 valores impossíveis (um ano no lugar da idade, ou jogador
-- de 7 a 13 anos na Série A). Idade atual fora de 15-50 e idade na temporada fora de 14-45 viram nulo.
with origem as (
    select * from {{ source('api_football', 'jogadores') }}
),

idades as (
    select
        *,
        case when idade between 15 and 50 then idade::int end as idade_valida
    from origem
)

select
    jogador_id::bigint                                   as jogador_id,
    time_id::bigint                                      as time_id,
    liga_id::bigint                                      as liga_id,
    temporada::int                                       as temporada,
    trim(nome)                                           as nome,
    trim(time)                                           as time,
    nacionalidade,
    try_cast(regexp_extract(altura, '(\d+)', 1) as int)  as altura_cm,
    idade_valida                                         as idade_atual,
    case
        when idade_valida - ({{ var('ano_coleta') }} - temporada) between 14 and 45
        then idade_valida - ({{ var('ano_coleta') }} - temporada)
    end                                                  as idade_na_temporada,
    case posicao
        when 'Goalkeeper' then 'Goleiro'
        when 'Defender'   then 'Defensor'
        when 'Midfielder' then 'Meio-campista'
        when 'Attacker'   then 'Atacante'
        when 'Forward'    then 'Atacante'
    end                                                  as posicao,
    coalesce(jogos, 0)::int             as jogos,
    coalesce(titular, 0)::int           as jogos_titular,
    coalesce(minutos, 0)::int           as minutos,
    rating::double                      as rating,
    coalesce(gols, 0)::int              as gols,
    coalesce(assistencias, 0)::int      as assistencias,
    coalesce(chutes, 0)::int            as chutes,
    coalesce(chutes_alvo, 0)::int       as chutes_alvo,
    coalesce(passes, 0)::int            as passes,
    coalesce(passes_chave, 0)::int      as passes_chave,
    coalesce(desarmes, 0)::int          as desarmes,
    coalesce(interceptacoes, 0)::int    as interceptacoes,
    coalesce(bloqueios, 0)::int         as bloqueios,
    coalesce(duelos, 0)::int            as duelos,
    coalesce(duelos_ganhos, 0)::int     as duelos_ganhos,
    coalesce(dribles_tentados, 0)::int  as dribles_tentados,
    coalesce(dribles_certos, 0)::int    as dribles_certos,
    coalesce(faltas_sofridas, 0)::int   as faltas_sofridas,
    coalesce(faltas_cometidas, 0)::int  as faltas_cometidas
from idades
