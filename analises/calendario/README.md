# Calendário e desgaste (2019-2026)

Quantos jogos cada clube da Série A fez, com quanto descanso e quanta viagem, e se isso muda o resultado.

Página: https://1921riuler.github.io/calendario-e-desgaste/

## Dados

- **Jogos:** `fut_data/dados/calendario.csv`, gerado por `fut_data/coleta/coletar_calendario.py`, da API-Football.
  - Competições: Série A, Copa do Brasil, Libertadores, Sul-Americana, Recopa, Mundial de Clubes e Intercontinental.
  - Cada jogo tem data, hora e cidade do estádio. A coleta custa 1 requisição por competição e temporada.
  - A API só tem as copas sul-americanas a partir de 2019. Os Estaduais não entram.
- **Coordenadas:** `cidades.csv`, uma tabela feita à mão com cerca de 210 cidades, com altitude nas cidades altas.
- **Escalações de 2026:** `staging.stg_apif__notas_partida`, usadas para medir o rodízio de titulares.

## Método

- **Descanso:** horas desde o jogo anterior do clube na mesma temporada (a de 2020 vai até fevereiro de 2021).
- **Viagem:** distância em linha reta entre as cidades de dois jogos seguidos. Sem cidade, vale a cidade de mando mais comum do mandante.
- **Modelo:** saldo de gols e pontos de cada jogo da Série A (3.040 jogos).
  - Explica o resultado pela força de cada clube na temporada (encolhida, λ = 2), pelo mando, pela diferença de faixa de descanso, pela diferença de quilômetros e pela volta de um jogo fora do país.
  - As faixas de descanso são menos de 72 h, 3 a 4 dias, 4 a 6 dias (referência) e 6 dias ou mais.
  - Os erros-padrão são robustos (HC1).
  - O modelo foi rodado de novo sem 2020.
- **Rodízio (2026):** quantos dos 11 jogadores com mais partidas como titular na Série A começaram cada jogo, por faixa de descanso.
- **Altitude:** pontos por jogo dos clubes brasileiros fora de casa na Libertadores e na Sul-Americana, acima e abaixo de 2.500 m.

## Resultados

- **Volume:** em 2026, a média foi de 50 jogos por clube. O Palmeiras fez 62. Em 2026, 19% dos jogos da Série A tiveram um dos times com menos de 72 h de descanso.
- **Descanso curto:** o efeito estimado é de +0,00 gol por jogo (IC 90% de −0,11 a +0,11), contra +0,40 do mando.
- **Viagem e jogo no exterior:** também não mostram efeito.
- **Sem 2020:** os resultados ficam iguais.
- **Rodízio:** os titulares habituais em campo quase não variam com o descanso (7,3 de 11 com menos de 72 h; 7,4 com 6 dias ou mais).
- **Altitude:** fora de casa, acima de 2.500 m, os clubes brasileiros fizeram 1,13 ponto por jogo, contra 1,58 abaixo disso. É uma comparação simples, sem controlar a força do adversário.

## Como rodar

```bash
python analises/calendario/analise.py saida.json   # ~5 s
```
