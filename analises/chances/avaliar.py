"""Avalia o modelo jogo a jogo, sem olhar o futuro, e escolhe os parâmetros.

Para cada semana de cada temporada, ajusta o modelo com os jogos anteriores e prevê os jogos
daquela semana. Mede log-loss (quanto menor, melhor) contra uma referência ingênua: a frequência
de vitória do mandante, empate e vitória do visitante nas temporadas anteriores.

Os parâmetros são escolhidos em 2021-2024 (treino) e conferidos em 2025-2026 (validação).
2020 não é avaliada: é a primeira temporada da base, e nenhum time tem histórico.

Uso: python analises/chances/avaliar.py
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelo import Parametros, ajustar, carregar, lambdas, prob_resultado, promovidos, semanas  # noqa: E402

TREINO = [2021, 2022, 2023, 2024]
VALIDACAO = [2025, 2026]


def resultado(gm, gv):
    return np.where(gm > gv, 0, np.where(gm == gv, 1, 2))


def previsoes(jogos, temporadas, p: Parametros):
    """Probabilidades previstas e resultados reais, jogo a jogo, para as temporadas dadas."""
    probs, reais, base = [], [], []
    for temp in temporadas:
        s = jogos.temporada == temp
        times = sorted(set(jogos.mand[s]))
        promo = promovidos(jogos, temp)
        ant = jogos.temporada < temp
        freq = np.bincount(resultado(jogos.gm[ant], jogos.gv[ant]), minlength=3) / ant.sum()
        cortes = semanas(jogos, temp)
        for ini, fim in zip(cortes[:-1], cortes[1:]):
            m = s & (jogos.dia >= ini) & (jogos.dia < fim)
            if not m.any():
                continue
            forca = ajustar(jogos, ini, times, promo, p)
            lm, lv = lambdas(jogos.mand[m], jogos.vis[m], forca)
            probs.append(prob_resultado(lm, lv))
            reais.append(resultado(jogos.gm[m], jogos.gv[m]))
            base.append(np.tile(freq, (int(m.sum()), 1)))
    return np.vstack(probs), np.concatenate(reais), np.vstack(base)


def log_loss(probs, reais):
    return float(-np.log(np.clip(probs[np.arange(len(reais)), reais], 1e-12, 1)).mean())


def brier(probs, reais):
    alvo = np.eye(3)[reais]
    return float(((probs - alvo) ** 2).sum(axis=1).mean())


def resumo(jogos, temporadas, p):
    pr, re, ba = previsoes(jogos, temporadas, p)
    return dict(
        jogos=len(re),
        log_loss=round(log_loss(pr, re), 4),
        log_loss_referencia=round(log_loss(ba, re), 4),
        brier=round(brier(pr, re), 4),
        brier_referencia=round(brier(ba, re), 4),
        previsto=[round(float(x), 3) for x in pr.mean(axis=0)],
        observado=[round(float(x), 3) for x in np.bincount(re, minlength=3) / len(re)],
    )


def escolher(jogos):
    grade = itertools.product([90, 180, 365, 540], [2, 5, 10, 20], [0.8, 0.9], [1.1, 1.2])
    resultados = []
    for mv, k, pa, pd in grade:
        p = Parametros(mv, k, pa, pd)
        pr, re, _ = previsoes(jogos, TREINO, p)
        resultados.append((log_loss(pr, re), p))
    resultados.sort(key=lambda x: x[0])
    return resultados


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    jogos, _ = carregar()
    ranking = escolher(jogos)
    print("Melhores parâmetros no treino (2021-2024):")
    for ll, p in ranking[:5]:
        print(f"  log-loss {ll:.4f}  {p}")
    melhor = ranking[0][1]
    saida = dict(
        parametros=melhor.__dict__,
        treino=resumo(jogos, TREINO, melhor),
        validacao=resumo(jogos, VALIDACAO, melhor),
    )
    print(json.dumps(saida, indent=2, ensure_ascii=False))
    (Path(__file__).parent / "avaliacao.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
