# Previsão com checagem de acerto (2021-2026)

Compara o modelo do [Chances do Brasileirão](../chances) com o resultado real e com as odds de fechamento das casas de aposta, nos 2.279 jogos da Série A de 2021 a 2026.

Página: https://1921riuler.github.io/previsao-e-acerto/

## Dados

- **Previsões do modelo:** Poisson de `analises/chances/modelo.py`, com os parâmetros de `avaliacao.json`, ajustado só com os jogos anteriores ao dia de cada partida.
- **Odds:** `fut_data/dados/externo/football_data/BRA.csv`, baixado de https://www.football-data.co.uk/new/BRA.csv.
  - Usa a média das casas no fechamento (`AvgC*`), sem a margem (cada inverso dividido pela soma) e a melhor odd (`MaxC*`).
  - Os nomes dos times são ligados ao `time_id` por voto: mesmo dia (±1) e mesmo placar.
  - O arquivo não é versionado e as odds não são publicadas.
- **Odds invertidas na fonte:** saem da conta. O critério é discordar 30 pontos ou mais do modelo e concordar se mandante e visitante forem trocados. Hoje só Palmeiras x Bragantino, de 15/10/2025, cai nesse critério.

## Resultados

- **Log-loss 2021-2026:** modelo 1,025, mercado 0,998, chute ingênuo 1,058.
  - O modelo cobre 55% da distância entre o chute e o mercado.
  - A diferença entre modelo e mercado é +0,027 (IC 90% de 0,021 a 0,034, reamostrando semanas).
  - Em 2025-2026, os anos fora do ajuste, a diferença é +0,025 (de 0,013 a 0,037).
- **Calibração:** os dois estão bem calibrados. O modelo dá 29% ao visitante, que venceu 26%: ele subestima o mando.
- **Fase do campeonato:** a vantagem do mercado é maior nas rodadas 30-38 (+0,044) do que nas rodadas 1-10 (+0,025). As maiores discordâncias são jogos de fim de campeonato.
- **Mistura log-linear:** o peso ótimo do modelo em 2021-2024 é 0%. O modelo não acrescenta nada ao mercado.
- **Apostas em valor:** contra a odd média, o retorno é −15% (de −21% a −9%). Com a melhor odd, é −6%.
- **Clubes:** quando modelo e mercado divergem em 3 pontos ou mais na temporada, o mercado fica mais perto do resultado em 37 de 60 casos.

## Como rodar

```bash
python analises/previsao/analise.py ../previsao-e-acerto/dados.json   # ~20 s
```
