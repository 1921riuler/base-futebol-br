# Radar de jovens promessas

Jovens de até 21 anos com 450+ minutos na Série A (2015-2026) e na Série B (2017-2026; antes disso a B não tem nota).

Página: https://1921riuler.github.io/jovens-promessas/

## Método

- **Escala:** a nota (rating da API-Football) é comparada com a média da mesma posição, série e temporada. A Série B é posta na escala da A pelos jogadores que passaram pelas duas em temporadas vizinhas. A média das idas e das voltas cancela a evolução do jogador e dá −0,14 para quem joga a B.
- **Ruído:** a nota se repete mais na temporada seguinte quanto mais minutos o jogador teve. Pela repetição por faixa de minutos, a nota é encolhida por minutos / (minutos + 625).
- **Modelo:** uma regressão linear para o nível duas temporadas depois e uma logística para virar titular da Série A (1.500+ minutos na A em t+1 ou t+2). As variáveis são a nota ajustada, a idade, o log dos minutos e a série. A validação estima o modelo sem a temporada testada.
- **Radar de 2025 x 2026:** a titularidade vem jogo a jogo (`stg_apif__notas_partida`). É titular quem começou jogando em pelo menos metade dos jogos do clube entre a primeira e a última partida dele (no mínimo 8). Quem parou de jogar mais de 45 dias antes do fim da temporada aparece com a data do último jogo; é o caso de uma venda no meio do ano.

## Resultados (dezembro de 2026)

- **Jovens que ainda não eram titulares da A (1.106 jovens-temporada):** 17% viraram titulares em até dois anos.
  - O modelo ordena quem vira titular com AUC de 0,68. A nota crua fica em 0,58, os minutos sozinhos em 0,59 e a nota ajustada em 0,62.
  - A vantagem do modelo sobre a nota crua vai de +0,06 a +0,14 (IC90, bootstrap por jogador).
  - A calibração é boa: nos quintis, a chance prevista vai de 6% a 47%, e a real de 7% a 45%.
- **Nível duas temporadas depois** (de quem continuou jogando): a correlação é de 0,25 com o modelo e de 0,23 com a nota crua. A nota de um jovem prevê pouco.
- **Idade:** com a mesma nota e os mesmos minutos, ser mais novo não aumenta o nível previsto (−0,003 por ano). Aos 19 anos, o jogador rende −0,09 em relação a quem tem de 24 a 29 anos.

## Correção na base: nota de 2026

Em 2026, a nota de temporada de `/players` passou a contar com 0 os jogos em que o jogador ficou no banco sem entrar. Um exemplo é o goleiro Anthoni: 4,29 em 1.106 minutos. A coleta das notas por partida (`fut_data/coleta/coletar_notas_partida.py`) gera `notas_partida.csv`. Com ele, o `fct_jogador_temporada` usa a média das partidas (`origem_rating = 'partidas'`) e guarda o valor original em `rating_api`. O teste `rating_plausivel` acusa nota abaixo de 5,5 com 900+ minutos.

## Limitações

- A idade é aproximada: a API só dá a idade atual, então a idade pode estar deslocada em até um ano.
- A base não tem as grandes ligas europeias. Quem foi vendido para lá antes de virar titular conta como quem não se firmou.
- Na validação histórica, titular é ter 1.500+ minutos na temporada. Quem foi vendido no meio do ano depois de começar como titular pode ficar de fora.

## Como rodar

```bash
python analises/promessas/analise.py saida.json
```
