# Vantagem de jogar em casa

Mando de campo na Série A de 2020 a 2026. A análise mostra o ano sem público, o efeito da distância de viagem e da altitude, os clássicos da mesma cidade, o tamanho da torcida e a vantagem de cada clube.

Página: https://1921riuler.github.io/mando-de-campo/

## Dados

- **Jogos:** `core.fct_partidas` (Transfermarkt), de 2020 a 2026.
- **Público por jogo:** `publico_horario/publico_jogos.json` no fut_data (Transfermarkt), de 2025 a 2026. Use a variável `PUBLICO_JOGOS` para apontar outro arquivo.
- **Cidades:** `cidades.csv` traz a cidade, as coordenadas e a altitude aproximada de cada clube. Foi montado à mão. Os jogos com mando em outra cidade (por exemplo, em Brasília) não são tratados à parte.

## Resultados

- **Sem público (2020):** o mandante fez 0,55 ponto por jogo a mais que o visitante. Com público (2022 a 2026), fez 0,65. Sem torcida, ele manteve 85% da vantagem. A diferença atribuível à torcida é de +0,10, com IC90 de −0,14 a +0,32. Como há uma única temporada sem público, não dá para distinguir de zero.
- **Viagem:** já descontada a força dos times, o saldo do mandante é de +0,18 nos clássicos da mesma cidade e de 0,37 a 0,52 nas outras faixas de distância. Ir de 100 para 2.000 km acrescenta cerca de +0,15 gol de saldo.
- **Altitude:** não há efeito mensurável. No Brasil, a maior diferença entre as cidades é de cerca de 900 m.
- **Público:** dobrar o público muda o saldo do mandante em +0,002 gol, ou seja, não há relação.
- **Clubes:** a vantagem de um clube numa temporada quase não prevê a da seguinte (correlação de 0,09). A diferença observada entre os clubes, de ±0,42 ponto por jogo, é quase toda ruído de 19 jogos. Descontado o ruído, os clubes variam cerca de ±0,13 em torno da média. A estimativa por clube encolhe a média de cada um em direção à média da liga.

## Como rodar

```bash
python analises/mando/analise.py saida.json
```
