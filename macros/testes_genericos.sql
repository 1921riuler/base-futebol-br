-- Falha nas linhas em que a coluna é negativa.
{% test nao_negativo(model, column_name) %}
select * from {{ model }} where {{ column_name }} < 0
{% endtest %}

-- Falha quando a combinação de colunas se repete (chave composta).
{% test combinacao_unica(model, colunas) %}
select {{ colunas | join(', ') }}, count(*) as repeticoes
from {{ model }}
group by {{ colunas | join(', ') }}
having count(*) > 1
{% endtest %}

-- Falha quando a coluna sai do intervalo [minimo, maximo].
{% test entre(model, column_name, minimo, maximo) %}
select * from {{ model }}
where {{ column_name }} < {{ minimo }} or {{ column_name }} > {{ maximo }}
{% endtest %}
