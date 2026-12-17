"""Previsão com checagem de acerto: o modelo do "Chances do Brasileirão" contra o mercado.

Para cada jogo da Série A de 2021 a 2026, o modelo de Poisson (analises/chances/modelo.py) é
ajustado só com os jogos anteriores ao dia do jogo e dá a chance de vitória do mandante, empate
e vitória do visitante. A mesma chance é tirada das odds de fechamento (média das casas, do
football-data.co.uk), sem a margem da casa.

Mede-se:
- acerto: log-loss, Brier e RPS do modelo, do mercado e de uma referência ingênua;
- calibração: das vezes em que se deu X% a um resultado, em quantas ele aconteceu;
- se o modelo soma informação ao mercado: mistura log-linear com peso escolhido em 2021-2024 e
  conferido em 2025-2026;
- se daria lucro: aposta de 1 unidade quando o modelo vê valor contra a odd média de fechamento;
- clubes em que o modelo e o mercado mais discordaram, e quem acertou.

Dados: core.fct_partidas (base dbt) e fut_data/dados/externo/football_data/BRA.csv
(https://www.football-data.co.uk/new/BRA.csv). Publica só métricas derivadas, nunca as odds.

Uso: python analises/previsao/analise.py [saida.json]
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import duckdb
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "chances"))
from modelo import Parametros, ajustar, carregar, lambdas, prob_resultado, promovidos  # noqa: E402

FUT_DADOS = Path(os.environ.get("FUT_DADOS", "C:/Users/riule/OneDrive/Área de Trabalho/Riuler/fut_data/dados"))
ODDS = FUT_DADOS / "externo" / "football_data" / "BRA.csv"
TEMPORADAS = list(range(2021, 2027))
TREINO = [2021, 2022, 2023, 2024]
VALIDACAO = [2025, 2026]
BOOT = 2000
rng = np.random.default_rng(1921)


def resultado(gm, gv):
    return np.where(gm > gv, 0, np.where(gm == gv, 1, 2))


# ---------------------------------------------------------------- previsões do modelo

def previsoes_modelo(jogos, p):
    """Probabilidade de cada jogo das TEMPORADAS, com o modelo ajustado até a véspera."""
    out = {}
    for temp in TEMPORADAS:
        s = jogos.temporada == temp
        times = sorted(set(jogos.mand[s]))
        promo = promovidos(jogos, temp)
        for dia in sorted(set(jogos.dia[s])):
            m = s & (jogos.dia == dia)
            forca = ajustar(jogos, int(dia), times, promo, p)
            lm, lv = lambdas(jogos.mand[m], jogos.vis[m], forca)
            pr = prob_resultado(lm, lv)
            for x, y, q in zip(jogos.mand[m], jogos.vis[m], pr):
                out[(temp, int(x), int(y))] = q
    return out


# ---------------------------------------------------------------- odds e ligação dos nomes

def ler_odds():
    linhas = []
    with open(ODDS, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not r["Season"].isdigit() or int(r["Season"]) not in TEMPORADAS:
                continue
            try:
                o = [float(r[c]) for c in ("AvgCH", "AvgCD", "AvgCA")]
            except ValueError:
                continue
            mx = [float(r[c]) if r.get(c) else None for c in ("MaxCH", "MaxCD", "MaxCA")]
            linhas.append(dict(
                temporada=int(r["Season"]), dia=datetime.strptime(r["Date"], "%d/%m/%Y").date().toordinal(),
                casa=r["Home"], fora=r["Away"], gm=int(r["HG"]), gv=int(r["AG"]), odd=o, odd_max=mx,
            ))
    return linhas


def ligar_nomes(odds, con):
    """Nome do football-data -> time_id, por voto: mesmo dia (±1, por fuso), mesmo placar."""
    base = con.execute(
        "select temporada, data_jogo, mandante_id, visitante_id, gols_mandante, gols_visitante "
        "from core.fct_partidas where temporada >= 2021"
    ).fetchall()
    idx = defaultdict(list)
    for t, d, m, v, gm, gv in base:
        idx[(t, d.toordinal(), gm, gv)].append((m, v))
    votos = defaultdict(Counter)
    for o in odds:
        for dd in (-1, 0, 1):
            for m, v in idx.get((o["temporada"], o["dia"] + dd, o["gm"], o["gv"]), []):
                votos[o["casa"]][m] += 1
                votos[o["fora"]][v] += 1
    mapa = {}
    for nome, c in votos.items():
        tid, n = c.most_common(1)[0]
        if n >= 5 and n >= 0.5 * sum(c.values()):
            mapa[nome] = tid
    return mapa


# ---------------------------------------------------------------- métricas

def log_loss(P, y):
    return -np.log(np.clip(P[np.arange(len(y)), y], 1e-12, 1))


def brier(P, y):
    return ((P - np.eye(3)[y]) ** 2).sum(axis=1)


def rps(P, y):
    c = np.cumsum(P, axis=1)[:, :2]
    o = np.cumsum(np.eye(3)[y], axis=1)[:, :2]
    return ((c - o) ** 2).sum(axis=1) / 2


def boot_ci(v, grupos):
    """IC 90% da média de v, reamostrando grupos (semanas) inteiros."""
    gs = np.unique(grupos)
    por = [v[grupos == g] for g in gs]
    soma = np.array([x.sum() for x in por])
    n = np.array([len(x) for x in por])
    medias = []
    for _ in range(BOOT):
        k = rng.integers(0, len(gs), len(gs))
        medias.append(soma[k].sum() / n[k].sum())
    return [float(np.percentile(medias, 5)), float(np.percentile(medias, 95))]


def misturar(Pm, Pk, w):
    """Mistura log-linear: w = 0 é só o mercado, w = 1 é só o modelo."""
    z = (1 - w) * np.log(np.clip(Pk, 1e-9, 1)) + w * np.log(np.clip(Pm, 1e-9, 1))
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def calibracao(P, y, faixas=np.arange(0, 1.0001, 0.1)):
    p = P.ravel()
    o = np.eye(3)[y].ravel()
    out = []
    for lo, hi in zip(faixas[:-1], faixas[1:]):
        m = (p >= lo) & (p < hi + (1e-9 if hi >= 1 else 0))
        if m.sum() >= 20:
            out.append(dict(faixa=[round(lo, 2), round(hi, 2)], n=int(m.sum()),
                            previsto=round(float(p[m].mean()), 3), observado=round(float(o[m].mean()), 3)))
    return out


def apostas(Pm, odd, y, limiar, sem):
    """Aposta 1 unidade no resultado de maior valor (p * odd - 1 > limiar). Devolve resumo."""
    valor = Pm * odd - 1
    k = valor.argmax(axis=1)
    escolhe = valor[np.arange(len(y)), k] > limiar
    lucro = np.where(k == y, odd[np.arange(len(y)), k] - 1, -1.0)[escolhe]
    if not escolhe.sum():
        return None
    return dict(limiar=limiar, apostas=int(escolhe.sum()), roi=round(float(lucro.mean()), 4),
                ic90=[round(x, 4) for x in boot_ci(lucro, sem[escolhe])],
                acerto=round(float((k == y)[escolhe].mean()), 3),
                odd_media=round(float(odd[np.arange(len(y)), k][escolhe].mean()), 2))


# ---------------------------------------------------------------- principal

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"
    params = json.loads((AQUI.parent / "chances" / "avaliacao.json").read_text(encoding="utf-8"))["parametros"]
    p = Parametros(**params)
    jogos, nomes = carregar()
    con = duckdb.connect(str(AQUI.parents[1] / "futebol.duckdb"), read_only=True)

    print("Previsões do modelo jogo a jogo...")
    prev = previsoes_modelo(jogos, p)
    odds = ler_odds()
    mapa = ligar_nomes(odds, con)
    faltam = sorted({o["casa"] for o in odds} - set(mapa))
    if faltam:
        print("Nomes sem ligação:", faltam)

    L = []
    for o in odds:
        ch = (o["temporada"], mapa.get(o["casa"]), mapa.get(o["fora"]))
        if ch not in prev:
            continue
        L.append(dict(o, chave=ch, pm=prev[ch]))
    # odds invertidas na fonte (mandante e visitante trocados): o mercado discorda muito do modelo,
    # mas concordaria se as odds de casa e fora fossem trocadas
    invertidos = []
    for x in L:
        o = np.array(x["odd"]); q = (1 / o) / (1 / o).sum()
        if np.abs(x["pm"] - q).max() >= 0.3 and np.abs(x["pm"] - q[::-1]).max() <= 0.12:
            invertidos.append(dict(data=date.fromordinal(x["dia"]).isoformat(), mandante=nomes.get(x["chave"][1]),
                                   visitante=nomes.get(x["chave"][2])))
    ruins = {(i["data"], i["mandante"]) for i in invertidos}
    L = [x for x in L if (date.fromordinal(x["dia"]).isoformat(), nomes.get(x["chave"][1])) not in ruins]
    print(f"Odds invertidas na fonte, fora da conta: {invertidos}")
    print(f"Jogos ligados: {len(L)} de {len(odds)} com odds, {len(prev)} previstos")
    for t in TEMPORADAS:
        print(" ", t, sum(1 for x in L if x["temporada"] == t))

    temp = np.array([x["temporada"] for x in L])
    sem = np.array([x["temporada"] * 100 + (x["dia"] - 0) // 7 % 100 for x in L])
    y = resultado(np.array([x["gm"] for x in L]), np.array([x["gv"] for x in L]))
    Pm = np.array([x["pm"] for x in L])
    odd = np.array([x["odd"] for x in L])
    imp = 1 / odd
    margem = imp.sum(axis=1) - 1
    Pk = imp / imp.sum(axis=1, keepdims=True)
    # rodada aproximada: média do número do jogo de cada time na temporada (a base não tem rodada)
    rod = np.zeros(len(L))
    for t in TEMPORADAS:
        cont = Counter()
        for i in sorted(np.where(temp == t)[0], key=lambda i: L[i]["dia"]):
            _, mid, vid = L[i]["chave"]
            cont[mid] += 1; cont[vid] += 1
            rod[i] = (cont[mid] + cont[vid]) / 2
    # referência ingênua: frequência de casa/empate/fora nas temporadas anteriores (base desde 2020)
    Pr = np.zeros_like(Pm)
    for t in TEMPORADAS:
        ant = jogos.temporada < t
        f = np.bincount(resultado(jogos.gm[ant], jogos.gv[ant]), minlength=3) / ant.sum()
        Pr[temp == t] = f

    def bloco(m):
        r = {}
        for nome, P in (("modelo", Pm), ("mercado", Pk), ("referencia", Pr)):
            r[nome] = dict(log_loss=round(float(log_loss(P[m], y[m]).mean()), 4),
                           brier=round(float(brier(P[m], y[m]).mean()), 4),
                           rps=round(float(rps(P[m], y[m]).mean()), 4),
                           acerto_favorito=round(float((P[m].argmax(1) == y[m]).mean()), 3))
        d = log_loss(Pm[m], y[m]) - log_loss(Pk[m], y[m])
        r["diferenca_log_loss"] = dict(media=round(float(d.mean()), 4), ic90=[round(x, 4) for x in boot_ci(d, sem[m])])
        r["jogos"] = int(m.sum())
        return r

    tudo = np.ones(len(L), bool)
    tr, va = np.isin(temp, TREINO), np.isin(temp, VALIDACAO)
    acerto = dict(total=bloco(tudo), treino=bloco(tr), validacao=bloco(va),
                  por_ano=[dict(ano=t, **bloco(temp == t)) for t in TEMPORADAS])

    # fases do campeonato
    fases = []
    for lo, hi, rot in ((1, 10, "Rodadas 1 a 10"), (11, 19, "11 a 19"), (20, 29, "20 a 29"), (30, 38, "30 a 38")):
        m = (rod >= lo) & (rod <= hi)
        d = log_loss(Pm[m], y[m]) - log_loss(Pk[m], y[m])
        fases.append(dict(fase=rot, jogos=int(m.sum()),
                          modelo=round(float(log_loss(Pm[m], y[m]).mean()), 4),
                          mercado=round(float(log_loss(Pk[m], y[m]).mean()), 4),
                          diferenca=round(float(d.mean()), 4), ic90=[round(x, 4) for x in boot_ci(d, sem[m])]))

    # médias previstas x observadas (viés do mando)
    medias = dict(observado=[round(float(x), 3) for x in np.bincount(y, minlength=3) / len(y)],
                  modelo=[round(float(x), 3) for x in Pm.mean(0)],
                  mercado=[round(float(x), 3) for x in Pk.mean(0)])

    # mistura
    grade = np.round(np.arange(0, 1.0001, 0.05), 2)
    ll_tr = [float(log_loss(misturar(Pm[tr], Pk[tr], w), y[tr]).mean()) for w in grade]
    w_best = float(grade[int(np.argmin(ll_tr))])
    Pmix = misturar(Pm, Pk, w_best)
    d_mix = log_loss(Pmix[va], y[va]) - log_loss(Pk[va], y[va])
    mistura = dict(peso_modelo=w_best,
                   curva_treino=[dict(w=float(w), log_loss=round(v, 4)) for w, v in zip(grade, ll_tr)],
                   validacao=dict(mistura=round(float(log_loss(Pmix[va], y[va]).mean()), 4),
                                  mercado=round(float(log_loss(Pk[va], y[va]).mean()), 4),
                                  diferenca=round(float(d_mix.mean()), 4),
                                  ic90=[round(x, 4) for x in boot_ci(d_mix, sem[va])]))

    # apostas contra a odd média de fechamento (e a melhor odd, quando houver)
    oddmax = np.array([[v if v else np.nan for v in x["odd_max"]] for x in L])
    tem_max = ~np.isnan(oddmax).any(axis=1)
    aposta = dict(
        media=[a for a in (apostas(Pm, odd, y, l, sem) for l in (0.0, 0.05, 0.1, 0.2)) if a],
        melhor=[a for a in (apostas(Pm[tem_max], oddmax[tem_max], y[tem_max], l, sem[tem_max])
                            for l in (0.0, 0.05, 0.1, 0.2)) if a],
        margem_media=round(float(margem.mean()), 4),
        validacao_media=apostas(Pm[va], odd[va], y[va], 0.05, sem[va]),
    )

    # clubes: pontos esperados pelo modelo e pelo mercado x pontos reais
    def pts_esp(P):  # (mandante, visitante)
        return 3 * P[:, 0] + P[:, 1], 3 * P[:, 2] + P[:, 1]
    reais_m = np.where(y == 0, 3, np.where(y == 1, 1, 0))
    reais_v = np.where(y == 2, 3, np.where(y == 1, 1, 0))
    em, ev = pts_esp(Pm)
    km_, kv = pts_esp(Pk)
    clubes = []
    for t in TEMPORADAS:
        agg = defaultdict(lambda: np.zeros(4))
        for i in np.where(temp == t)[0]:
            _, mid, vid = L[i]["chave"]
            agg[mid] += [em[i], km_[i], reais_m[i], 1]
            agg[vid] += [ev[i], kv[i], reais_v[i], 1]
        for tid, (a, b, c, n) in agg.items():
            clubes.append(dict(ano=t, time=nomes.get(tid, str(tid)), jogos=int(n),
                               modelo=round(float(a), 1), mercado=round(float(b), 1), real=int(c),
                               diferenca=round(float(a - b), 1)))
    discord = sorted(clubes, key=lambda c: -abs(c["diferenca"]))[:16]
    quem = Counter(("mercado" if abs(c["real"] - c["mercado"]) < abs(c["real"] - c["modelo"]) else "modelo")
                   for c in clubes if abs(c["diferenca"]) >= 3)

    # jogos com maior desacordo (sem odds, só as probabilidades derivadas)
    dif = np.abs(Pm - Pk).max(axis=1)
    top = []
    for i in np.argsort(-dif)[:12]:
        x = L[i]
        top.append(dict(data=date.fromordinal(x["dia"]).isoformat(), mandante=nomes.get(x["chave"][1]),
                        visitante=nomes.get(x["chave"][2]), placar=f'{x["gm"]}-{x["gv"]}',
                        modelo=[round(float(v), 3) for v in Pm[i]], mercado=[round(float(v), 3) for v in Pk[i]]))
    acerto_desacordo = {}
    for lim in (0.1, 0.15):
        m = dif >= lim
        acerto_desacordo[str(lim)] = dict(
            jogos=int(m.sum()),
            modelo=round(float(log_loss(Pm[m], y[m]).mean()), 4),
            mercado=round(float(log_loss(Pk[m], y[m]).mean()), 4))

    dados = dict(
        atualizado=date.today().isoformat(), parametros=params, jogos=len(L), invertidos=invertidos,
        acerto=acerto, fases=fases, medias=medias,
        calibracao=dict(modelo=calibracao(Pm, y), mercado=calibracao(Pk, y)),
        mistura=mistura, apostas=aposta, clubes=clubes, discordancias=discord,
        quem_acertou_discordancia=dict(quem), jogos_desacordo=top, desacordo=acerto_desacordo,
    )
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    a = acerto["total"]
    print(f"\nLog-loss 2021-2026: modelo {a['modelo']['log_loss']}  mercado {a['mercado']['log_loss']}  "
          f"ref {a['referencia']['log_loss']}  dif {a['diferenca_log_loss']}")
    for k in ("treino", "validacao"):
        print(k, {n: acerto[k][n]["log_loss"] for n in ("modelo", "mercado", "referencia")}, acerto[k]["diferenca_log_loss"])
    print("Favorito acertou:", {n: a[n]["acerto_favorito"] for n in ("modelo", "mercado", "referencia")})
    print("Médias:", medias)
    print("Fases:", fases)
    print("Mistura:", w_best, mistura["validacao"])
    print("Apostas (média):", aposta["media"])
    print("Apostas (melhor):", aposta["melhor"])
    print("Apostas validação:", aposta["validacao_media"], "margem", aposta["margem_media"])
    print("Discordâncias ≥3 pts, quem chegou mais perto:", dict(quem))
    for c in discord[:8]:
        print("  ", c)
    print("Desacordo:", acerto_desacordo)
    print(f"-> {saida} {saida.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
