# Efeito da troca de técnico

Esta análise mede se trocar de técnico no meio da temporada melhora o time na Série A, de 2020 a 2026, ou se a melhora viria de qualquer jeito pela volta à média.

Página: https://1921riuler.github.io/troca-de-tecnico/

## Dados

- **Jogos:** `core.fct_partidas` (Transfermarkt).
- **Técnicos:** `dados/tecnicos_tm.csv`, gerado por `coleta/coletar_tecnicos_tm.py` no fut_data. São páginas públicas do Transfermarkt com o histórico de técnicos de cada clube: uma página por clube e uma por temporada para a lista de clubes. Cada passagem tem data de entrada, data de saída e número de jogos.
- **Fonte descartada:** a API-Football (`/coachs`) foi testada primeiro, mas o histórico dela é muito incompleto; no Flamengo, por exemplo, faltam Jorge Jesus, Tite e Filipe Luís.

## Regras

- **Técnico de cada jogo:** a passagem do clube que cobre a data. Passagens com 0 jogos são ignoradas. Se duas se sobrepõem, vale a mais curta. Jogo sem passagem vira "interino (sem registro)"; são 36 de 5.320 jogos de time, quase todos do Fluminense no 2º semestre de 2021.
- **Troca:** é o primeiro jogo de um técnico novo na mesma temporada, quando o anterior dirigiu pelo menos 5 jogos seguidos. Um interino seguido do contratado conta como uma troca só. São 142 trocas.

## Método

O efeito compara os pontos do time nos K jogos depois da troca com o que times de **controle** fizeram. O controle são todos os momentos em que um time não trocou de técnico.

Uma regressão no controle prevê os pontos dos K jogos seguintes a partir de três fatores:
- os pontos nos K jogos anteriores;
- a força do time, medida pelo aproveitamento nos jogos anteriores da temporada, sem usar jogos do futuro;
- a dificuldade da tabela à frente, pelo mando e pelo aproveitamento dos adversários.

## Resultado

| Janela | Antes | Depois | Previsto sem troca | Efeito (IC90) |
|---|---|---|---|---|
| 5 jogos (114 trocas) | 4,2 | 5,8 | 6,7 | −0,9 (−1,3 a −0,5) |
| 10 jogos (76 trocas) | 10,1 | 11,7 | 13,9 | −2,2 (−3,1 a −1,5) |

## Robustez

- **Placebo:** aplicado a momentos de má fase sem troca, o mesmo método dá 0,0. Ou seja, o método não tem viés embutido.
- **Categorias:** com uma categoria para cada pontuação anterior, o efeito é de −0,94.
- **Pareamento:** comparando cada troca com os 20 vizinhos mais parecidos, o efeito é de −1,06.
- **Interinos:** com interino no meio, −1,1; direto para o contratado, −0,8.

**Leitura:** a troca não traz melhora além da volta à média. O número negativo pode refletir crises que motivaram a demissão e continuam depois dela (lesões, salários, ambiente), que o controle não enxerga. Não é prova de que o técnico novo piora o time.

## Como rodar

```bash
python coleta/coletar_tecnicos_tm.py              # no fut_data; cerca de 40 páginas, com cache
python analises/tecnicos/analise.py saida.json   # lê FUT_DADOS/tecnicos_tm.csv e o futebol.duckdb
```
