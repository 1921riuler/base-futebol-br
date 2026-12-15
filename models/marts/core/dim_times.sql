-- Um time por time_id, com o nome mais recente na API e o nome no Transfermarkt quando houver.
with jogadores as (
    select * from {{ ref('stg_apif__jogadores') }}
    where time_id is not null
),

times as (
    select
        time_id,
        arg_max(time, temporada)     as time,
        arg_max(liga_id, temporada)  as liga_id_mais_recente,
        min(temporada)               as primeira_temporada,
        max(temporada)               as ultima_temporada
    from jogadores
    group by time_id
)

select
    t.*,
    coalesce(ne.nome_exibicao, t.time) as nome_exibicao,
    dp.time_tm
from times t
left join {{ ref('de_para_times_tm') }} dp using (time_id)
left join {{ ref('nomes_exibicao') }} ne using (time_id)
