# Bola parada (2020-2026)

Quanto dos gols da Série A vem de bola parada, quais times criam e sofrem mais e se isso se repete de um ano para o outro.

Página: https://1921riuler.github.io/bola-parada/

## Dados

- Chutes do Sofascore (`fut_data/dados/raw/chutes/sofascore_chutes_todos.json`), os mesmos do [xG próprio](../xg/README.md). Os chutes um a um não são publicados.
- xG de cada chute vem de `../xg/modelo.py`, validado deixando uma temporada de fora.
- **Bola parada:** escanteio, falta, segunda bola de bola parada e lateral longo, como o Sofascore classifica. Pênalti fica de fora.

## Método

- Participação de bola parada nos gols e no xG, por temporada e por tipo de jogada.
- Gols e xG de bola parada, feitos e sofridos, por time e temporada.
- Persistência: correlação de um ano para o seguinte (96 pares com 25+ jogos nos dois anos), com faixa de 90% por reamostragem.
- Cabeceadores (escanteio, segunda bola e lateral) e batedores de falta direta (chute de pé de falta, 16 a 32 m), com o z de (gols − xG) / raiz da soma de p(1−p).

## Resultados

- 1.360 gols de 19.365 chutes de bola parada, 23,7% dos gols sem pênalti (22,5% a 24,7% por temporada).
- Escanteio: 7,4% dos chutes viram gol; falta, 4,4%.
- xG de bola parada por jogo se repete pouco (r 0,27, contra 0,51 da bola rolando). Gols − xG, quase nada (r 0,05).
- Batedores de falta: poucos chutes por jogador, e a persistência (9 batedores com 30+) não é conclusiva.

## Como rodar

```bash
python analises/bola_parada/analise.py saida.json   # ~10 s
```
