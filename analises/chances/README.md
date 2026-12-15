# Chances do Brasileirão

Probabilidade de título, G4, G6 e rebaixamento da Série A, semana a semana, a partir de
`core.fct_partidas` desta base. Página: https://1921riuler.github.io/chances-brasileirao/

## Modelo

- **Força dos times:** ataque e defesa de cada clube num modelo de Poisson, ajustados só com jogos
  anteriores à data. O peso de um jogo cai pela metade a cada `meia_vida` dias; promovidos começam
  de uma referência mais fraca (`promo_ataque`, `promo_defesa`), com força de `k` jogos fictícios.
- **Simulação:** os jogos que faltam são simulados 10.000 vezes. Em cada simulação a força dos
  times varia (`incerteza`, desvio em escala log), porque ela é uma estimativa. Desempate da CBF.

## Avaliação, sem olhar o futuro

| Etapa | Arquivo | O que mede |
|---|---|---|
| Jogo a jogo | `avaliar.py` → `avaliacao.json` | Log-loss e Brier contra a frequência histórica de casa/empate/fora. Escolhe `meia_vida`, `k` e os priors em 2021-2024 e confere em 2025-2026 |
| Temporada | `exportar.py` → `dados.json` | Calibração das chances de título, G4 e Z4. Escolhe `incerteza` em 2021-2024 e confere em 2025-2026 |

Resultado em 2025-2026 (fora do ajuste): log-loss 1,003 contra 1,045 da referência (4,1% menos erro).
Limitação conhecida: subestima um pouco a vitória do mandante.

## Rodar

```bash
pip install -r requirements-analise.txt
dbt build                                  # a base precisa estar atualizada
python analises/chances/avaliar.py         # ~1 min
python analises/chances/exportar.py ../chances-brasileirao/dados.json   # ~3 min
```

## Para 2027 ao vivo

A base só tem jogos já disputados. Para simular uma temporada em andamento é preciso a tabela de
jogos restantes (calendário da CBF ou do Transfermarkt), que ainda não é coletada.
