# Quem é insubstituível (Série A 2022-2026)

Mede o saldo de gols do time com e sem cada titular habitual, descontando a força dos dois times e o mando. Também mede se dá para apontar jogadores que fazem mais falta que a média da posição.

Página: https://1921riuler.github.io/quem-e-insubstituivel/

## Dados

Os dados são da API-Football e ficam no cache do fut_data, em `dados/raw`:

- `fixtures_71_<ano>.json`: jogos e placares.
- `fixplayers_<id>.json`: quem começou cada jogo, quem entrou, os minutos e a posição.
  - 2022 a 2025 foram coletados em 17/12/2026 com `coleta/coletar_notas_partida.py`. As linhas desses anos estão em `dados/notas_partida_71_2022_2025.csv`; o `notas_partida.csv` da base não mudou.
- `injuries_71_<ano>.json`: desfalques por jogo. A API não tem esses dados da Série A em 2022 e 2023.

## Método

- **Titular habitual:** começou pelo menos 10 jogos e 40% dos jogos do time na temporada.
  - Só conta como fora entre o primeiro e o último jogo que começou pelo time naquela temporada.
- **Motivo da ausência:**
  - desfalque: não foi relacionado ou consta em `/injuries`;
  - banco: foi relacionado e começou entre os reservas.
- **Modelo:** uma linha por jogo, com o saldo de gols do mandante. Os termos são:
  - o mando;
  - a força de cada time na temporada (ridge leve);
  - o número de titulares fora em cada posição, sem encolhimento;
  - o desvio de cada jogador em relação à média da posição, encolhido para zero.
- **Validação:** o encolhimento é escolhido por validação cruzada em 10 partes.
- **Erros-padrão:** robustos (HC1) nos efeitos por posição.

## Resultados

São 1.898 jogos e 1.163 titulares habituais (contando cada temporada de cada jogador).

- **Por posição:** cada titular habitual fora custa cerca de −0,10 gol de saldo por jogo.
  - Goleiro: −0,21 ± 0,09.
  - Defensor: −0,12 ± 0,03.
  - Meio-campista: −0,07 ± 0,03.
  - Atacante: −0,14 ± 0,05.
- **Por motivo:** desfalque e banco custam quase o mesmo.
- **Efeito de cada jogador:** não melhora a previsão.
  - Erro fora da amostra: 2,206 só com as posições, contra 2,208 com o efeito de cada jogador.
  - Sem contar as ausências, o erro é 2,250.
  - O melhor encolhimento é o mais forte testado.
- **De um ano para o outro:** o efeito de cada jogador não se repete (correlação −0,06, IC 90% de −0,15 a 0,03, em 296 pares de temporadas).
- **Nota:** o efeito de cada jogador também não tem relação com a nota média dele.

## Como rodar

```bash
python analises/insubstituiveis/analise.py ../quem-e-insubstituivel/dados.json   # ~1 min (lê ~1.900 JSONs)
```
