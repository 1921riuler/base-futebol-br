"""Chances do Brasileirão: força dos times (Poisson) + simulação de Monte Carlo do que falta.

Modelo
------
Gols de cada lado seguem uma Poisson independente:
    gols do mandante  ~ Poisson(mu * h * ataque[mandante] * defesa[visitante])
    gols do visitante ~ Poisson(mu * ataque[visitante] * defesa[mandante])
ataque > 1 marca mais que a média; defesa > 1 sofre mais que a média; h é o mando de campo.

Os parâmetros são ajustados só com jogos ANTERIORES à data da previsão, com peso que cai pela
metade a cada `meia_vida` dias (jogo recente vale mais). Cada time começa de uma referência
(prior) equivalente a `k` jogos fictícios: 1,0 para quem estava na Série A no ano anterior e uma
referência mais fraca para promovidos, que não têm histórico nesta base.

Para uma data, o modelo prevê todos os jogos que faltam, simula o campeonato N vezes e conta em
quantas simulações cada time terminou campeão, no G4, no G6 ou no Z4 (critérios de desempate da
CBF: pontos, vitórias, saldo, gols pró; empate restante decidido ao acaso).

Dados: core.fct_partidas da base dbt (Transfermarkt, Série A 2020-2026).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
BANCO = RAIZ / "futebol.duckdb"
MAX_GOLS = 11


@dataclass(frozen=True)
class Parametros:
    meia_vida: float = 180.0      # dias para o peso de um jogo cair pela metade
    k: float = 5.0                # força do prior, em jogos fictícios
    promo_ataque: float = 0.85    # prior de ataque de um promovido
    promo_defesa: float = 1.15    # prior de defesa de um promovido (sofre mais)


@dataclass
class Jogos:
    temporada: np.ndarray
    dia: np.ndarray        # data como ordinal (date.toordinal)
    mand: np.ndarray       # time_id
    vis: np.ndarray
    gm: np.ndarray         # gols do mandante
    gv: np.ndarray

    def filtro(self, m: np.ndarray) -> "Jogos":
        return Jogos(*(getattr(self, c)[m] for c in ("temporada", "dia", "mand", "vis", "gm", "gv")))


def carregar(banco: Path = BANCO) -> tuple[Jogos, dict[int, str]]:
    con = duckdb.connect(str(banco), read_only=True)
    linhas = con.execute(
        """
        select temporada, data_jogo, mandante_id, visitante_id, gols_mandante, gols_visitante
        from core.fct_partidas
        order by data_jogo, partida_id
        """
    ).fetchall()
    nomes = dict(con.execute("select time_id, nome_exibicao from core.dim_times").fetchall())
    con.close()
    t, d, m, v, gm, gv = zip(*linhas)
    jogos = Jogos(
        np.array(t), np.array([x.toordinal() for x in d]), np.array(m), np.array(v),
        np.array(gm, dtype=float), np.array(gv, dtype=float),
    )
    return jogos, nomes


def promovidos(jogos: Jogos, temporada: int) -> set[int]:
    """Times da temporada que não jogaram a Série A na temporada anterior (sem histórico)."""
    atuais = set(jogos.mand[jogos.temporada == temporada])
    anteriores = set(jogos.mand[jogos.temporada == temporada - 1])
    return atuais - anteriores


def ajustar(jogos: Jogos, corte: int, times: list[int], promo: set[int], p: Parametros, iteracoes: int = 60):
    """Ajusta ataque/defesa com os jogos antes do dia `corte`. Devolve (ataque, defesa, h, mu) por time_id."""
    m = jogos.dia < corte
    w = 0.5 ** ((corte - jogos.dia[m]) / p.meia_vida)
    usar = w > 0.01
    w = w[usar]
    mand, vis = jogos.mand[m][usar], jogos.vis[m][usar]
    gm, gv = jogos.gm[m][usar], jogos.gv[m][usar]

    ids = np.array(sorted(set(times) | set(mand) | set(vis)))
    n = len(ids)
    hi, ai = np.searchsorted(ids, mand), np.searchsorted(ids, vis)
    pa = np.array([p.promo_ataque if t in promo else 1.0 for t in ids])
    pd = np.array([p.promo_defesa if t in promo else 1.0 for t in ids])
    a, d = pa.copy(), pd.copy()

    if len(w) == 0:
        return dict(zip(ids, a)), dict(zip(ids, d)), 1.25, 1.2

    mu = float((w * (gm + gv)).sum() / (2 * w.sum()))
    h = 1.25
    km = p.k * mu
    for _ in range(iteracoes):
        # ataque: gols marcados / gols esperados sem o próprio ataque
        num = np.bincount(hi, w * gm, n) + np.bincount(ai, w * gv, n) + km * pa
        den = np.bincount(hi, w * mu * h * d[ai], n) + np.bincount(ai, w * mu * d[hi], n) + km
        a = num / den
        # defesa: gols sofridos / gols esperados sem a própria defesa
        num = np.bincount(hi, w * gv, n) + np.bincount(ai, w * gm, n) + km * pd
        den = np.bincount(hi, w * mu * a[ai], n) + np.bincount(ai, w * mu * h * a[hi], n) + km
        d = num / den
        h = float((w * gm).sum() / (w * mu * a[hi] * d[ai]).sum())
    return dict(zip(ids, a)), dict(zip(ids, d)), h, mu


def lambdas(mand, vis, forca):
    ataque, defesa, h, mu = forca
    lm = np.array([mu * h * ataque[x] * defesa[y] for x, y in zip(mand, vis)])
    lv = np.array([mu * ataque[y] * defesa[x] for x, y in zip(mand, vis)])
    return lm, lv


def prob_resultado(lm: np.ndarray, lv: np.ndarray) -> np.ndarray:
    """Probabilidades [vitória mandante, empate, vitória visitante] para cada jogo."""
    g = np.arange(MAX_GOLS)
    fat = np.array([math.factorial(i) for i in g], dtype=float)
    pm = np.exp(-lm)[:, None] * lm[:, None] ** g / fat
    pv = np.exp(-lv)[:, None] * lv[:, None] ** g / fat
    placar = pm[:, :, None] * pv[:, None, :]
    casa = np.tril(placar, -1).sum(axis=(1, 2))
    empate = np.trace(placar, axis1=1, axis2=2)
    fora = np.triu(placar, 1).sum(axis=(1, 2))
    tot = casa + empate + fora
    return np.stack([casa, empate, fora], axis=1) / tot[:, None]


def tabela_atual(times, mand, vis, gm, gv):
    idx = {t: i for i, t in enumerate(times)}
    n = len(times)
    pts, vit, sg, gp, jg = (np.zeros(n) for _ in range(5))
    for x, y, a, b in zip(mand, vis, gm, gv):
        i, j = idx[x], idx[y]
        jg[i] += 1; jg[j] += 1
        gp[i] += a; gp[j] += b
        sg[i] += a - b; sg[j] += b - a
        if a > b:
            pts[i] += 3; vit[i] += 1
        elif a < b:
            pts[j] += 3; vit[j] += 1
        else:
            pts[i] += 1; pts[j] += 1
    return pts, vit, sg, gp, jg


def simular(jogos: Jogos, temporada: int, corte: int, p: Parametros, n_sim: int, rng: np.random.Generator,
            incerteza: float = 0.0):
    """Simula o restante da temporada a partir do dia `corte`. Devolve um dict por time_id.

    `incerteza` é o desvio (em escala log) da força de cada time em cada simulação: a força
    estimada não é certa e muda ao longo do ano. Sem isso o modelo fica confiante demais.
    """
    s = jogos.filtro(jogos.temporada == temporada)
    times = sorted(set(s.mand) | set(s.vis))
    T = len(times)
    idx = {t: i for i, t in enumerate(times)}
    feito = s.dia < corte
    pts, vit, sg, gp, jg = tabela_atual(times, s.mand[feito], s.vis[feito], s.gm[feito], s.gv[feito])

    resto = ~feito
    R = int(resto.sum())
    if R:
        ataque, defesa, h, mu = ajustar(jogos, corte, times, promovidos(jogos, temporada), p)
        a = np.array([ataque[t] for t in times])
        d = np.array([defesa[t] for t in times])
        if incerteza > 0:  # uma força diferente por simulação, com a mesma média
            ruido = lambda: np.exp(incerteza * rng.standard_normal((n_sim, T)) - incerteza ** 2 / 2)
            A, D = a * ruido(), d * ruido()
        else:
            A, D = np.broadcast_to(a, (n_sim, T)), np.broadcast_to(d, (n_sim, T))
        im = np.array([idx[t] for t in s.mand[resto]])
        iv = np.array([idx[t] for t in s.vis[resto]])
        gm_s = rng.poisson(mu * h * A[:, im] * D[:, iv]).astype(np.float32)
        gv_s = rng.poisson(mu * A[:, iv] * D[:, im]).astype(np.float32)
        OM = np.zeros((R, T), np.float32)
        OV = np.zeros((R, T), np.float32)
        OM[np.arange(R), [idx[t] for t in s.mand[resto]]] = 1
        OV[np.arange(R), [idx[t] for t in s.vis[resto]]] = 1
        vm, vv, em = (gm_s > gv_s), (gv_s > gm_s), (gm_s == gv_s)
        P = pts + (3 * vm + em) @ OM + (3 * vv + em) @ OV
        V = vit + vm @ OM + vv @ OV
        S = sg + (gm_s - gv_s) @ OM + (gv_s - gm_s) @ OV
        G = gp + gm_s @ OM + gv_s @ OV
    else:
        P, V, S, G = (np.broadcast_to(x, (n_sim, T)) for x in (pts, vit, sg, gp))

    chave = P * 1e7 + V * 1e5 + (S + 500) * 1e2 + G + rng.random((n_sim, T)) * 0.5
    ordem = np.argsort(-chave, axis=1)
    pos = np.empty_like(ordem)
    np.put_along_axis(pos, ordem, np.broadcast_to(np.arange(1, T + 1), (n_sim, T)), axis=1)

    out = {}
    for t, i in idx.items():
        pi = pos[:, i]
        out[t] = dict(
            pontos=int(pts[i]), jogos=int(jg[i]), saldo=int(sg[i]),
            titulo=float((pi == 1).mean()), g4=float((pi <= 4).mean()),
            g6=float((pi <= 6).mean()), z4=float((pi > T - 4).mean()),
            pts_esperados=float(P[:, i].mean()), pos_media=float(pi.mean()),
        )
    return out


def semanas(jogos: Jogos, temporada: int) -> list[int]:
    """Datas de corte: o dia do primeiro jogo (pré-temporada), depois a cada 7 dias, e o fim."""
    dias = jogos.dia[jogos.temporada == temporada]
    ini, fim = int(dias.min()), int(dias.max())
    cortes = list(range(ini, fim + 1, 7))
    return cortes + [fim + 1]


def para_data(dia: int) -> str:
    return date.fromordinal(dia).isoformat()
