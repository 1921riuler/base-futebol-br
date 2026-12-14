-- Um jogador por jogador_id (o mesmo ID em qualquer liga e temporada da API).
-- O ano de nascimento é aproximado: a API só dá a idade na data da coleta.
select
    jogador_id,
    arg_max(nome, temporada)                       as nome,
    arg_max(nacionalidade, temporada)              as nacionalidade,
    max(altura_cm)                                 as altura_cm,
    {{ var('ano_coleta') }} - max(idade_atual)     as ano_nascimento_aprox,
    arg_max(posicao, minutos)                      as posicao_principal,
    min(temporada)                                 as primeira_temporada,
    max(temporada)                                 as ultima_temporada,
    count(distinct liga_id)                        as ligas_disputadas,
    sum(minutos)                                   as minutos_carreira_na_base
from {{ ref('stg_apif__jogadores') }}
group by jogador_id
