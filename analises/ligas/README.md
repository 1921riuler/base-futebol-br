# Quanto rende quem chega de outra liga

Fator de conversão da nota (rating da API-Football) entre 28 ligas e a Série A (as cinco grandes da Europa entraram em dezembro de 2026).
Página: https://1921riuler.github.io/quanto-rende/

## Método

- **Modelo de efeitos fixos:** nota[jogador, liga, temporada] = nível do jogador + efeito da liga +
  tempo. O nível do jogador se cancela ao comparar o mesmo jogador em ligas diferentes. Jogadores
  com 450+ minutos; Apertura e Clausura do mesmo país contam como uma liga; peso pelos minutos.
- **Rede de ligas:** quem passou por duas ou mais ligas liga todas elas, então ligas com poucos
  jogadores vindos direto ao Brasil ainda têm estimativa (com faixa larga).
- **Incerteza:** 300 reamostragens de jogadores (bootstrap), faixa de 90%.

## Escolha da especificação, sem olhar o futuro

A Série A 2026 dos jogadores que chegaram de outra liga em 2025 é escondida; os fatores são
estimados sem ela e a previsão é comparada com a nota real. Foram testadas 4 especificações
(dados desde 2022 ou 2024, com ou sem termo de tempo) para duas métricas:

| Métrica | Melhor erro do modelo | "Rende igual" | Uso |
|---|---|---|---|
| Nota | 0,195 (desde 2022, com tempo) | 0,253 | Fatores e simulador |
| G+A por 90 | 0,160 | 0,162 | Empate: fica fora do simulador |

Os reforços de 2026 renderam 0,10 de nota abaixo da previsão: o fator ainda é um pouco otimista.

Até 16/12/2026 a nota de 2026 vinha com o erro da API (jogos no banco contados como 0), e a validação dava
erro de 0,333 contra 0,397 e viés de −0,24. Com a nota recalculada pelas partidas (`notas_partida`), ficou como acima.

## Limitações

- A escala da nota depende da cobertura de estatísticas de cada liga. O Paraguai parecia tão difícil
  quanto a Série A por causa do erro de 2026; corrigido, ficou em +0,24.
- Quem troca de liga não é aleatório (seleção e regressão à média).
- A API só dá a idade atual: dentro do jogador, idade e ano se confundem.

## Rodar

```bash
python analises/ligas/fatores.py ../quanto-rende/dados.json   # ~1 min
```

Bug encontrado aqui e corrigido na base: a macro `por_90` não punha parênteses na expressão, e
`participacoes_gol_90` saía como gols + assistências/90 (teste `por_90_soma_consistente`).
