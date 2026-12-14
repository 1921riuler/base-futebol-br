-- Um desfalque por jogador e jogo, já sem duplicatas e com motivo agrupado em categorias.
select
    jogador_id,
    time_id,
    liga_id,
    temporada,
    data_jogo,
    categoria,
    motivo_original,
    suspensao
from {{ ref('stg_apif__ausencias') }}
