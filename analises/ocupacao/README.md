# Ocupação de estádios (2025-2026)

Público dividido pela capacidade em jogos da Série A: quais clubes enchem o estádio, quantos jogos lotam e o que muda com o horário e com a campanha.

Página: https://1921riuler.github.io/ocupacao-de-estadios/

## Dados

- **Público:** Transfermarkt, calendário de cada clube (`fut_data/publico_horario/publico_jogos.json`, 748 jogos de 2025 e 2026). Os anos anteriores não têm público por jogo na fonte e 2020-2021 foram sem torcida.
- **Estádio de cada jogo:** API-Football (`fut_data/dados/calendario.csv`).
- **Capacidade:** `estadios.csv`. Vem da API-Football (`/venues?country=Brazil`, coletado por `fut_data/coleta/coletar_estadios.py`), com três valores ajustados à mão (Vila Belmiro, Mangueirão, Mané Garrincha), marcados na coluna `fonte`.

## Método

- Ocupação = público / capacidade (no máximo 1).
- O nome do estádio na API é ruidoso. Entram só estádios onde o clube mandou 20% ou mais dos jogos, e jogo com público acima de 105% da capacidade é descartado.
- Horário: ocupação menos a média do mesmo clube no mesmo estádio, por grupo de horário.
- Público × capacidade: inclinação da regressão de log(público médio) em log(capacidade média), 24 clubes, com faixa de 90% por reamostragem.

## Resultados

- 718 jogos usados: ocupação média de 55%, 25.726 pessoas por jogo, 5,2% dos jogos com 90% ou mais, 14,7 milhões de lugares vazios.
- Mais cheios: Corinthians (82%), Flamengo (80%), Palmeiras (79%), Santos (76%). Mais vazios: Bragantino (27%), Fluminense (31%), Botafogo (37%).
- Tarde de fim de semana +5 pp, meio de semana −4 pp.
- Ocupação × pontos por jogo: r 0,36 (0,12 a 0,56).

## Limites

Capacidade de hoje, não a do dia do jogo; público pagante ou presente conforme a súmula.

## Como rodar

```bash
python analises/ocupacao/analise.py saida.json
```
