"""Modelo próprio de xG (gols esperados) para a Série A, a partir do mapa de finalizações do Sofascore.

Dados: fut_data/dados/raw/chutes/sofascore_chutes_todos.json (coleta/sofascore_shotmap.js, rodado no Chrome).
Cada chute tem posição, resultado, situação de jogo e parte do corpo. O Sofascore também entrega o xG dele;
aqui ele só serve de comparação, nunca entra no modelo.

Modelo: regressão logística da probabilidade de gol em cada chute.
- Pênaltis ficam fora da regressão; recebem a taxa de conversão dos anos de treino.
- Gols contra ficam fora de tudo.
- Variáveis: distância ao gol (m), ângulo em que o gol é visto, parte do corpo (cabeça, outra) e situação
  (jogada trabalhada, contra-ataque, escanteio, falta, bola parada, lateral), com algumas interações.
- Validação: deixa uma temporada de fora. Todo xG usado nas análises é de uma temporada que o modelo não viu.

Coordenadas do Sofascore: x = distância à linha de fundo do gol atacado, y = posição lateral, ambos em % do campo
(campo de 105 x 68 m).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

FUT_DADOS = Path(os.environ.get("FUT_DADOS", "C:/Users/riule/OneDrive/Área de Trabalho/Riuler/fut_data/dados"))
ARQ = FUT_DADOS / "raw" / "chutes" / "sofascore_chutes_todos.json"
ANOS = list(range(2020, 2027))
SITUACOES = ["assisted", "fast-break", "corner", "free-kick", "set-piece", "throw-in-set-piece"]  # base: regular
BOLA_PARADA = {"corner", "free-kick", "set-piece", "throw-in-set-piece"}
NOMES_VARIAVEIS = (["constante", "log(distância)", "distância (m)", "ângulo do gol", "cabeça", "outra parte do corpo"]
                   + [f"situação: {s}" for s in SITUACOES]
                   + ["cabeça × log(distância)", "cabeça × ângulo", "falta × log(distância)"])


NOME_CURTO = {"Red Bull Bragantino": "Bragantino", "Vasco da Gama": "Vasco", "Atlético Mineiro": "Atlético-MG",
              "Athletico": "Athletico-PR", "Atlético Goianiense": "Atlético-GO", "América Mineiro": "América-MG",
              "Sport Recife": "Sport"}


def carregar():
    """Devolve um dict de arrays, uma posição por chute (sem gols contra)."""
    d = json.loads(ARQ.read_text(encoding="utf-8"))
    cols = {k: [] for k in ("ano", "ev", "seg", "casa", "pid", "nome", "pos", "res", "sit", "parte", "x", "y", "xg_s",
                            "time", "adv", "ts", "gm", "gv")}
    for ano in ANOS:
        jogos = {j[0]: j for j in d[str(ano)]["jogos"]}
        for c in d[str(ano)]["chutes"]:
            if c[13] == "own":
                continue
            ev, seg, casa, pid, nome, pos, res, sit, parte, x, y, xg_s, _xgot, _ = c
            if x is None or y is None:
                continue
            j = jogos[ev]
            for k, v in (("ano", ano), ("ev", ev), ("seg", seg), ("casa", casa), ("pid", pid), ("nome", nome), ("pos", pos),
                         ("res", res), ("sit", sit), ("parte", parte), ("x", x), ("y", y), ("xg_s", xg_s),
                         ("time", NOME_CURTO.get(j[2] if casa else j[3], j[2] if casa else j[3])), ("adv", NOME_CURTO.get(j[3] if casa else j[2], j[3] if casa else j[2])), ("ts", j[1]), ("gm", j[4]), ("gv", j[5])):
                cols[k].append(v)
    out = {k: np.array(v, dtype=object if k in ("nome", "pos", "res", "sit", "parte", "time", "adv") else float)
           for k, v in cols.items()}
    out["gol"] = (out["res"] == "goal").astype(float)
    out["ano"] = out["ano"].astype(int)
    return out


def geometria(x, y):
    dx = x * 1.05
    dy = (y - 50) * 0.68
    dist = np.maximum(np.hypot(dx, dy), 1.0)
    ang = np.arctan2(7.32 * dx, dx ** 2 + dy ** 2 - 3.66 ** 2)
    return dist, ang


def variaveis(D, nivel=4):
    """Matriz de variáveis. nivel: 1 distância; 2 + ângulo; 3 + parte do corpo e situação; 4 + interações."""
    dist, ang = geometria(D["x"], D["y"])
    ld = np.log(dist)
    cab = (D["parte"] == "head").astype(float)
    outra = (D["parte"] == "other").astype(float)
    sits = [(D["sit"] == s).astype(float) for s in SITUACOES]
    colunas = [np.ones_like(ld), ld]
    if nivel >= 2:
        colunas += [dist, ang]
    if nivel >= 3:
        colunas += [cab, outra] + sits
    if nivel >= 4:
        colunas += [cab * ld, cab * ang, sits[3] * ld]
    return np.column_stack(colunas)


def ajustar(X, y, ridge=1e-3, it=60):
    b = np.zeros(X.shape[1])
    b[0] = np.log(y.mean() / (1 - y.mean()))
    for _ in range(it):
        p = 1 / (1 + np.exp(-(X @ b)))
        W = p * (1 - p)
        H = (X * W[:, None]).T @ X + ridge * np.eye(len(b))
        g = X.T @ (y - p) - ridge * b
        passo = np.linalg.solve(H, g)
        b += passo
        if np.abs(passo).max() < 1e-8:
            break
    return b


def prever(X, b):
    return 1 / (1 + np.exp(-(X @ b)))


def prob_penalti(D, treino):
    m = treino & (D["sit"] == "penalty")
    return float(D["gol"][m].mean())


def xg_validado(D, nivel=4):
    """xG de cada chute, calculado por um modelo treinado nas outras temporadas. Devolve (xg, coeficientes da última volta)."""
    X = variaveis(D, nivel)
    pen = D["sit"] == "penalty"
    xg = np.zeros(len(D["gol"]))
    for ano in ANOS:
        teste = D["ano"] == ano
        treino = ~teste
        b = ajustar(X[treino & ~pen], D["gol"][treino & ~pen])
        xg[teste & ~pen] = prever(X[teste & ~pen], b)
        xg[teste & pen] = prob_penalti(D, treino)
    return xg


def modelo_completo(D, nivel=4):
    X = variaveis(D, nivel)
    pen = D["sit"] == "penalty"
    b = ajustar(X[~pen], D["gol"][~pen])
    return b, prob_penalti(D, np.ones(len(pen), bool))


def prever_chute(b, p_pen, x, y, parte, sit, nivel=4):
    """xG de um chute avulso (para a calculadora da página)."""
    if sit == "penalty":
        return p_pen
    D = {"x": np.array([x], float), "y": np.array([y], float), "parte": np.array([parte], object), "sit": np.array([sit], object)}
    return float(prever(variaveis(D, nivel), b)[0])


# ---------------------------------------------------------------- métricas

def log_loss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def brier(p, y):
    return float(((p - y) ** 2).mean())


def auc(p, y):
    ordem = np.argsort(p, kind="mergesort")
    r = np.empty(len(p))
    r[ordem] = np.arange(1, len(p) + 1)
    # empates: média dos postos
    _, inv, cont = np.unique(p, return_inverse=True, return_counts=True)
    soma = np.bincount(inv, r)
    r = (soma / cont)[inv]
    n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def calibracao(p, y, n=10):
    """Faixas com o mesmo número de chutes (quantis) de probabilidade."""
    cortes = np.quantile(p, np.linspace(0, 1, n + 1))
    cortes[-1] += 1e-9
    out = []
    for lo, hi in zip(cortes[:-1], cortes[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append(dict(previsto=round(float(p[m].mean()), 4), observado=round(float(y[m].mean()), 4), n=int(m.sum())))
    return out
