"""Bola parada na Série A (2020-2026): quanto do gol vem dela, quem é bom nisso e se isso se repete.

Usa o xG validado de ../xg/modelo.py (cada temporada prevista por um modelo que não a viu).
Bola parada = escanteio, falta, segunda bola de bola parada e lateral longo. Pênalti fica de fora e é contado à parte.
Uso: python analise.py [saida.json]
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "xg"))
import modelo as M  # noqa: E402

rng = np.random.default_rng(1921)
BOOT = 2000
ROT = {"corner": "Escanteio", "free-kick": "Falta", "set-piece": "Segunda bola de bola parada",
       "throw-in-set-piece": "Lateral longo", "regular": "Jogada de bola rolando", "assisted": "Jogada com passe",
       "fast-break": "Contra-ataque", "penalty": "Pênalti"}


def corr_ic(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    r = float(np.corrcoef(a, b)[0, 1])
    bs = []
    for _ in range(BOOT):
        i = rng.integers(0, len(a), len(a))
        if a[i].std() > 0 and b[i].std() > 0:
            bs.append(np.corrcoef(a[i], b[i])[0, 1])
    return dict(r=round(r, 3), ic90=[round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)], n=len(a))


def r2(v, n=2):
    return round(float(v), n)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"
    D = M.carregar()
    xg = M.xg_validado(D)
    y = D["gol"]
    sit = D["sit"]
    pen = sit == "penalty"
    bp = np.isin(sit, list(M.BOLA_PARADA))
    anos = D["ano"]
    dist = np.hypot(D["x"] * 1.05, (D["y"] - 50) * 0.68)
    cab = D["parte"] == "head"
    jogos_ano = {a: len(set(D["ev"][anos == a])) for a in M.ANOS}
    print(f"{len(y)} chutes; bola parada {int(bp.sum())} chutes, {int(y[bp].sum())} gols (sem pênalti)")

    # ---- liga por ano
    liga = []
    for a in M.ANOS:
        m = anos == a
        np_ = m & ~pen
        g_np = y[np_].sum()
        liga.append(dict(ano=a, jogos=jogos_ano[a], gols=int(g_np), gols_bp=int(y[m & bp].sum()),
                         xg_bp=r2(xg[m & bp].sum(), 1), chutes_bp=int((m & bp).sum()), chutes=int(np_.sum()),
                         gols_penalti=int(y[m & pen].sum()), penaltis=int((m & pen).sum()),
                         part_gols=r2(y[m & bp].sum() / g_np, 3), part_xg=r2(xg[m & bp].sum() / xg[np_].sum(), 3)))
    tot = dict(chutes=int(bp.sum()), gols=int(y[bp].sum()), xg=r2(xg[bp].sum(), 1),
               part_gols=r2(y[bp].sum() / y[~pen].sum(), 3), part_chutes=r2(bp.sum() / (~pen).sum(), 3))

    # ---- por situação
    situ = []
    for s in ["regular", "assisted", "fast-break", "corner", "free-kick", "set-piece", "throw-in-set-piece", "penalty"]:
        m = sit == s
        situ.append(dict(cod=s, nome=ROT[s], chutes=int(m.sum()), gols=int(y[m].sum()), xg=r2(xg[m].sum(), 1),
                         xg_chute=r2(xg[m].mean(), 3), conv=r2(y[m].mean(), 3), cabeca=r2(cab[m].mean(), 3),
                         dist=r2(np.median(dist[m]), 1)))
    # cabeça x pé na bola parada
    cabpe = []
    for s in ["corner", "free-kick", "set-piece", "throw-in-set-piece"]:
        for nome, mm in (("Cabeça", cab), ("Pé", ~cab)):
            m = (sit == s) & mm
            cabpe.append(dict(cod=s, situacao=ROT[s], parte=nome, chutes=int(m.sum()), gols=int(y[m].sum()),
                              xg=r2(xg[m].sum(), 1), conv=r2(y[m].mean(), 3) if m.sum() else None))

    # ---- times por temporada
    times = []
    chave = {}
    for a in M.ANOS:
        ma = anos == a
        for t in sorted(set(D["time"][ma])):
            mf = ma & (D["time"] == t)
            mc = ma & (D["adv"] == t)
            n = len(set(D["ev"][mf]) | set(D["ev"][mc]))

            def soma(m, v):
                return float(v[m].sum())
            r = dict(ano=a, time=t, jogos=n,
                     gp=soma(mf & bp, y), xp=soma(mf & bp, xg), gp_tot=soma(mf & ~pen, y), xp_tot=soma(mf & ~pen, xg),
                     gc=soma(mc & bp, y), xc=soma(mc & bp, xg), gc_tot=soma(mc & ~pen, y), xc_tot=soma(mc & ~pen, xg),
                     ch=int((mf & bp).sum()))
            chave[(a, t)] = r
            times.append(dict(ano=a, time=t, jogos=n, gols_bp=int(r["gp"]), xg_bp=r2(r["xp"], 1), gols_tot=int(r["gp_tot"]),
                              xg_tot=r2(r["xp_tot"], 1), sofr_bp=int(r["gc"]), xg_sofr_bp=r2(r["xc"], 1),
                              sofr_tot=int(r["gc_tot"]), chutes_bp=r["ch"],
                              part_pro=r2(r["gp"] / r["gp_tot"], 3) if r["gp_tot"] else None,
                              part_sofr=r2(r["gc"] / r["gc_tot"], 3) if r["gc_tot"] else None))

    # ---- persistência ano a ano (times, anos completos 2020-2025 -> seguinte)
    pares = defaultdict(lambda: ([], []))
    metr = {
        "xg_bp_jogo": lambda r: r["xp"] / r["jogos"],
        "xg_bp_sofr_jogo": lambda r: r["xc"] / r["jogos"],
        "gols_bp_jogo": lambda r: r["gp"] / r["jogos"],
        "gols_bp_sofr_jogo": lambda r: r["gc"] / r["jogos"],
        "finalizacao_bp": lambda r: (r["gp"] - r["xp"]) / r["jogos"],
        "defesa_bp": lambda r: (r["gc"] - r["xc"]) / r["jogos"],
        "xg_aberto_jogo": lambda r: (r["xp_tot"] - r["xp"]) / r["jogos"],
        "gols_aberto_jogo": lambda r: (r["gp_tot"] - r["gp"]) / r["jogos"],
    }
    for (a, t), r in chave.items():
        r2_ = chave.get((a + 1, t))
        if not r2_:
            continue
        if r["jogos"] < 25 or r2_["jogos"] < 25:
            continue
        for k, f in metr.items():
            pares[k][0].append(f(r)); pares[k][1].append(f(r2_))
    persist = {k: corr_ic(*v) for k, v in pares.items()}
    for k, v in persist.items():
        print(k, v)

    # ---- jogadores: cabeceadores de bola parada e batedores de falta direta
    def ranking(mask, minimo, topo=15):
        agg = defaultdict(lambda: dict(ch=0, g=0, xg=0.0, v=0.0, times=defaultdict(int), anos=set()))
        for i in np.where(mask)[0]:
            a = agg[int(D["pid"][i])]
            a["nome"] = str(D["nome"][i]); a["ch"] += 1; a["g"] += int(y[i]); a["xg"] += float(xg[i])
            a["v"] += float(xg[i] * (1 - xg[i])); a["times"][str(D["time"][i])] += 1; a["anos"].add(int(D["ano"][i]))
        out = []
        for a in agg.values():
            if a["ch"] < minimo:
                continue
            z = (a["g"] - a["xg"]) / np.sqrt(a["v"]) if a["v"] > 0 else 0
            out.append(dict(jogador=a["nome"], time=max(a["times"], key=a["times"].get), de=min(a["anos"]), ate=max(a["anos"]),
                            chutes=a["ch"], gols=a["g"], xg=r2(a["xg"], 1), dif=r2(a["g"] - a["xg"], 1), z=r2(z, 2)))
        return out

    cab_bp = bp & cab & (sit != "free-kick")  # cabeceio de escanteio, segunda bola e lateral
    cabeceadores = sorted(ranking(cab_bp, 15), key=lambda r: -r["gols"])[:20]
    falta_direta = (sit == "free-kick") & ~cab & (dist >= 16) & (dist <= 32)
    faltas = sorted(ranking(falta_direta, 15), key=lambda r: -r["gols"])[:15]
    todas_faltas = ranking(falta_direta, 15)
    print("batedores de falta com 15+ chutes:", len(todas_faltas))

    # persistência do batedor de falta: gols - xG em metade dos chutes (pares/ímpares por ordem), baixo n
    # (divide cronologicamente por jogador com 30+ chutes)
    ord_ = np.argsort(D["ts"] + D["seg"] / 1e5)
    metades = defaultdict(list)
    for i in ord_:
        if falta_direta[i]:
            metades[int(D["pid"][i])].append(i)
    a1, a2 = [], []
    for ids in metades.values():
        if len(ids) >= 30:
            h = len(ids) // 2
            a1.append(y[ids[:h]].sum() - xg[ids[:h]].sum()); a2.append(y[ids[h:]].sum() - xg[ids[h:]].sum())
    pers_falta = corr_ic(a1, a2) if len(a1) > 4 else None
    print("persistência falta (1ª x 2ª metade):", pers_falta)

    # ---- escanteio: onde a bola cai (cabeçadas por faixa de distância)
    faixas = []
    for lo, hi in [(0, 6), (6, 9), (9, 12), (12, 16), (16, 99)]:
        m = (sit == "corner") & cab & (dist >= lo) & (dist < hi)
        faixas.append(dict(faixa=f"{lo} a {hi} m" if hi < 99 else f"{lo}+ m", chutes=int(m.sum()), gols=int(y[m].sum()),
                           conv=r2(y[m].mean(), 3) if m.sum() else None))

    # ---- 2026 e todos os anos: tabela de times com ranking
    dados = dict(
        gerado=str(date.today()), anos=M.ANOS, liga=liga, total=tot, situacoes=situ, cabeca_pe=cabpe, times=times,
        persistencia=persist, cabeceadores=cabeceadores, faltas=faltas, persistencia_falta=pers_falta,
        n_batedores=len(todas_faltas), escanteio_cabeca=faixas,
    )
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("->", saida, f"{saida.stat().st_size/1024:.0f} KB")
    print("liga:", [(l["ano"], l["part_gols"]) for l in liga])
    print("situacoes:", [(s["nome"], s["chutes"], s["gols"], s["xg"]) for s in situ])


if __name__ == "__main__":
    main()
