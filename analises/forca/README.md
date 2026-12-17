# Força comparada de clubes e ligas

Uma nota para os times de todas as ligas da base, ligadas pelas copas internacionais.

Página: https://1921riuler.github.io/forca-de-clubes/

## Dados

O arquivo `jogos_ligas.csv` sai do coletor `fut_data/coleta/coletar_jogos_ligas.py` e tem 28.394 jogos encerrados de 2024 a dezembro de 2026. Custa 1 requisição por competição e temporada.

- Ligas: as 29 ligas da base, em 27 grupos, porque Apertura e Clausura do mesmo país contam como uma liga.
- Copas: Libertadores, Sul-Americana, Recopa, Champions, Europa League, Conference, Supercopa da UEFA, Mundial de Clubes, Intercontinental, Concacaf Champions Cup, Leagues Cup e AFC Champions.

## Modelo

saldo = mando + (força da liga + força própria) do mandante − (idem) do visitante.

- O saldo é limitado a ±3.
- Os jogos têm peso 0,5^(idade/180 dias).
- A força própria é puxada para a média da liga (λ = 3).
- Os jogos em campo neutro não têm mando: Mundial, Intercontinental, Supercopa e finais únicas.
- A liga de um time é a da temporada mais recente.
- Times que só aparecem em copas formam grupos "outras ligas" por confederação.
- Times promovidos e rebaixados também ligam as divisões.

## Validação

A meia-vida e o λ foram escolhidos prevendo 2025 mês a mês. O teste foi feito em 2026, com 995 jogos entre ligas e 8.605 dentro das ligas.

| Modelo | Acerto entre ligas | Log-loss entre ligas |
|---|---|---|
| Completo | 55,5% | 0,963 |
| Sem os jogos de copa (ligas iguais) | 51,5% | 1,011 |
| Só mando | 49,2% | 1,044 |

Calibração nos jogos entre ligas: quando o favorito tinha 77% de chance prevista, venceu em 74% dos casos.

## Resultados (dezembro de 2026)

As forças estão em gols de saldo contra o time médio da Série A.

- **Premier League:** +0,74, sozinha na frente.
- **Logo atrás:** La Liga (+0,22), Bundesliga (+0,15) e Serie A italiana (+0,14). As faixas de 90% incluem o zero.
- **Série A:** em 5º lugar, à frente da Ligue 1 (−0,05) e da Argentina (−0,16). A Série B fica em −0,76.
- **Comparação com a nota de jogador:** a correlação entre a força da liga e o fator de nota do Quanto rende é de −0,69. Nas ligas mais fortes, a nota do jogador é mais difícil.

## Como rodar

```bash
python analises/forca/analise.py saida.json   # ~1 min
```
