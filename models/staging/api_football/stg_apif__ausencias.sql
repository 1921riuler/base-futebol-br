-- Um desfalque por jogador e jogo. A origem traz cerca de 2,5 mil linhas repetidas por inteiro,
-- removidas aqui com DISTINCT.
with origem as (
    select distinct * from {{ source('api_football', 'ausencias_bruto') }}
)

select
    jogador_id::bigint         as jogador_id,
    time_id::bigint            as time_id,
    liga_id::bigint            as liga_id,
    temporada::int             as temporada,
    trim(nome)                 as nome,
    data::timestamptz          as data_hora,
    cast(timezone('America/Sao_Paulo', data::timestamptz) as date) as data_jogo,
    motivo                     as motivo_original,
    case
        when suspensao                         then 'Suspensão'
        when motivo ilike '%card%'             then 'Suspensão'
        when motivo ilike '%suspen%'           then 'Suspensão'
        when motivo ilike '%international%'    then 'Seleção'
        when motivo ilike '%inactive%'         then 'Inativo'
        when motivo ilike '%injur%'
          or motivo ilike '%knock%'
          or motivo ilike '%strain%'
          or motivo ilike '%fracture%'
          or motivo ilike '%surgery%'          then 'Lesão'
        else 'Outro'
    end                        as categoria,
    coalesce(suspensao, false) as suspensao
from origem
