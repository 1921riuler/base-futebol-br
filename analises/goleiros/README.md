# Goleiros: gols evitados (2022-2026)

Quantos gols cada goleiro da Série A evitou em relação ao que os chutes no alvo pediam, e se isso se repete de um ano para o outro.

Página: https://1921riuler.github.io/goleiros/

## Dados

- **Chutes no alvo e xGOT:** mapa de finalizações do Sofascore (`fut_data/dados/raw/chutes/sofascore_chutes_todos.json`), 2022-2026. Pênaltis e gols contra ficam de fora; 23 chutes sem xGOT também.
- **Goleiro de cada jogo:** escalações do API-Football (`notas_partida*.csv`), cruzadas com `jogadores.csv` (posição de goleiro). Vale o goleiro do time com mais minutos, se jogou 80 ou mais.
- **Cruzamento:** jogo do Sofascore e jogo da API são ligados por times e data (±1 dia). 1.854 jogos casados; 46 ficaram de fora.
- 2020 e 2021 não entram (sem escalações).

## Método

- O xGOT do Sofascore passa dos gols (razão gols/xGOT de 0,87 a 0,93 por temporada). Cada xGOT é ajustado ao nível de gols da própria temporada.
- Gols evitados = xGOT ajustado − gols. O z divide o saldo pela variação esperada só pelo acaso (soma de p(1−p)).
- Persistência: mesmo goleiro em duas temporadas seguidas, 80+ chutes no alvo nas duas, com faixa de 90% por reamostragem.
- Estimativa encolhida: o saldo por 100 chutes é puxado para zero na proporção da incerteza de cada amostra, usando o desvio-padrão da habilidade (variância observada menos a da sorte).

## Resultados

- 16.021 chutes no alvo; 74% viraram defesa.
- Correlação de um ano para o seguinte: −0,12 (−0,32 a 0,09), 44 pares.
- Desvio-padrão por 100 chutes no alvo: 3,6 observado, 3,3 pela sorte, 1,4 de habilidade.
- No acumulado de 2022-2026, Walter (+27,8), Weverton (+19,6) e Fábio (+13,9) lideram; Gabriel Vasconcelos (−15,9), Rochet (−13,5) e Lucas Arcanjo (−12,0) fecham a lista.

## Como rodar

```bash
python analises/goleiros/analise.py saida.json   # ~15 s
```
