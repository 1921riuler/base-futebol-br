# Monitor de convocáveis 2030

Jogadores brasileiros (nacionalidade principal da API) em todas as ligas da base, numa escala comum.

Página: https://1921riuler.github.io/convocaveis-2030/

## Método

- **Janela:** as duas temporadas mais recentes de cada liga, 2025 e 2026. Na Europa são a 2025/26 e a 2026/27 em andamento. A temporada mais antiga pesa 0,6. É preciso ter 900+ minutos somados.
- **Escala comum:** nota na escala da Série A = nota na liga − efeito da liga, com os fatores de `analises/ligas/fatores.json`. O resultado é comparado com a média da posição na Série A 2025-2026 e encolhido por minutos / (minutos + 625).
- **Idade em 2030:** 2030 − ano de nascimento aproximado. O erro é de até um ano.
- **Posição:** a da API na temporada. Quando ela vem vazia, usa a posição principal do jogador (`dim_jogadores`).

## Resultados (dezembro de 2026)

- São 1.207 brasileiros com 900+ minutos.
- O nível de um mesmo jogador entre 2025 e 2026 tem correlação de 0,61 (3.366 jogadores de todas as nacionalidades).
- Entre os 85 melhores (10 goleiros e 25 de cada posição de linha, até 34 anos em 2030), 47% jogam fora do Brasil. A liga com mais deles é a Série A (37), seguida da Premier League (9).

## Limitações

- O fator de liga é a média de quem trocou de liga. Quem domina uma liga mais fraca (MLS, Catar, Arábia) tende a aparecer acima do que renderia numa liga forte.
- A posição tem só 4 categorias (não separa lateral de zagueiro).
- Ficam fora ligas que não estão na base (Rússia, Ucrânia, Grécia etc.).

## Como rodar

```bash
python analises/ligas/fatores.py analises/ligas/fatores.json
python analises/convocaveis/analise.py saida.json
```
