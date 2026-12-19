"""Ocupação dos estádios da Série A (2025 e 2026): público / capacidade.

Público: Transfermarkt, página de calendário de cada clube (fut_data/publico_horario/publico_jogos.json, 748 jogos).
Estádio de cada jogo: API-Football (fut_data/dados/calendario.csv). Capacidade: estadios.csv (API-Football, com 3 ajustes manuais).
O nome do estádio na API é ruidoso; por isso jogo com público acima de 105% da capacidade é descartado (outro estádio, nome errado).
Uso: python analise.py [saida.json]
"""
from __future__ import annotations

import csv
import json
import os
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
FUT = Path(os.environ.get("FUT_DADOS", "C:/Users/riule/OneDrive/Área de Trabalho/Riuler/fut_data/dados"))
PUBLICO = FUT.parent / "publico_horario" / "publico_jogos.json"
CAL = FUT / "calendario.csv"
LIM = 1.05
rng = np.random.default_rng(1921)

MAP_CLUBE = {"athletico": "atletico paranaense", "atletico mineiro": "atletico-mg", "chapecoense": "chapecoense-sc",
             "fortaleza": "fortaleza ec", "red bull bragantino": "rb bragantino", "sport": "sport recife",
             "vasco da gama": "vasco da gama"}
NOME = {"atletico paranaense": "Athletico-PR", "atletico-mg": "Atlético-MG", "chapecoense-sc": "Chapecoense", "fortaleza ec": "Fortaleza",
        "rb bragantino": "Bragantino", "sport recife": "Sport", "vasco da gama": "Vasco", "sao paulo": "São Paulo", "gremio": "Grêmio",
        "ceara": "Ceará", "vitoria": "Vitória"}


def n(s):
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()


def bonito(k):
    return NOME.get(k, k.title())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"
    est = [dict(nome=r["estadio"], pad=r["padroes"].split("|"), cap=int(r["capacidade"]), fonte=r["fonte"])
           for r in csv.DictReader(open(AQUI / "estadios.csv", encoding="utf-8"))]
    pj = json.loads(PUBLICO.read_text(encoding="utf-8"))
    cal = [r for r in csv.DictReader(open(CAL, encoding="utf-8")) if r["liga_id"] == "71" and r["temporada"] in ("2025", "2026")]
    idx = defaultdict(list)
    for r in cal:
        idx[n(r["mandante"])].append((datetime.fromisoformat(r["data_hora"]).date(), r))

    # pontos por jogo dos clubes na temporada
    pts = defaultdict(lambda: [0, 0])
    for r in cal:
        if r["status"] != "FT":
            continue
        gm, gv = int(r["gols_mandante"]), int(r["gols_visitante"])
        for t, a, b in ((n(r["mandante"]), gm, gv), (n(r["visitante"]), gv, gm)):
            pts[(r["temporada"], t)][0] += 3 if a > b else 1 if a == b else 0
            pts[(r["temporada"], t)][1] += 1

    jogos, sem_estadio, acima = [], 0, 0
    for j in pj:
        m = n(j["mandante"]); m = MAP_CLUBE.get(m, m)
        d = date.fromisoformat(j["data"])
        c = [r for dd, r in idx[m] if abs((dd - d).days) <= 1 and r["temporada"] == str(j["ano"])]
        if len(c) != 1:
            continue
        nome_est = n(c[0]["estadio"])
        e = next((x for x in est if any(p in nome_est for p in x["pad"])), None)
        if e is None:
            sem_estadio += 1
            continue
        if j["publico"] > LIM * e["cap"]:
            acima += 1
            continue
        jogos.append(dict(ano=j["ano"], clube=m, estadio=e["nome"], cap=e["cap"], publico=j["publico"], ocup=min(j["publico"] / e["cap"], 1.0),
                          grupo=j["grupo"], visitante=j["visitante"]))
    # só estádios onde o clube mandou pelo menos 20% dos jogos (tira nome de estádio errado e jogo isolado fora de casa)
    cont = defaultdict(int); tot_c = defaultdict(int)
    for g in jogos:
        cont[(g["clube"], g["estadio"])] += 1; tot_c[g["clube"]] += 1
    antes = len(jogos)
    jogos = [g for g in jogos if cont[(g["clube"], g["estadio"])] / tot_c[g["clube"]] >= 0.2]
    outros = antes - len(jogos)
    print(f"{len(pj)} jogos com público; usados {len(jogos)}; sem estádio conhecido {sem_estadio}; público acima de {int((LIM-1)*100+100)}% da capacidade {acima}")
    O = np.array([g["ocup"] for g in jogos]); P = np.array([g["publico"] for g in jogos], float)

    # estádios
    estadios = []
    for e in est:
        g = [x for x in jogos if x["estadio"] == e["nome"]]
        if not g:
            continue
        o = np.array([x["ocup"] for x in g]); p = np.array([x["publico"] for x in g], float)
        estadios.append(dict(estadio=e["nome"], capacidade=e["cap"], fonte=e["fonte"], jogos=len(g), publico_medio=int(p.mean()), ocupacao=round(float(o.mean()), 3),
                             maior_publico=int(p.max()), lotados=round(float((o >= 0.9).mean()), 3),
                             vazios_jogo=int((e["cap"] - p).clip(0).mean())))
    estadios.sort(key=lambda x: -x["ocupacao"])

    # clubes como mandantes, por temporada e juntos
    clubes = []
    for ano in (2025, 2026, 0):
        cl = defaultdict(list)
        for g in jogos:
            if ano == 0 or g["ano"] == ano:
                cl[g["clube"]].append(g)
        for k, g in cl.items():
            if len(g) < 8:
                continue
            o = np.array([x["ocup"] for x in g]); p = np.array([x["publico"] for x in g], float)
            ppg = None
            if ano:
                s = pts.get((str(ano), k)); ppg = round(s[0] / s[1], 2) if s and s[1] else None
            clubes.append(dict(ano=ano, clube=bonito(k), jogos=len(g), estadios=sorted({x["estadio"] for x in g}),
                               publico_medio=int(p.mean()), ocupacao=round(float(o.mean()), 3), lotados=round(float((o >= 0.9).mean()), 3),
                               cap_media=int(np.mean([x["cap"] for x in g])), vazios_total=int(sum(max(x["cap"] - x["publico"], 0) for x in g)),
                               ppg=ppg))
    clubes.sort(key=lambda x: (x["ano"], -x["ocupacao"]))

    # distribuição
    faixas = []
    for lo, hi, nome_ in [(0, .25, "menos de 25%"), (.25, .5, "25% a 50%"), (.5, .75, "50% a 75%"), (.75, .9, "75% a 90%"), (.9, 1.01, "90% ou mais")]:
        m = (O >= lo) & (O < hi)
        faixas.append(dict(faixa=nome_, jogos=int(m.sum()), parte=round(float(m.mean()), 3)))

    # elasticidade: log(público médio do clube) ~ log(capacidade média), n = clubes (2025-26 juntos)
    cj = [c for c in clubes if c["ano"] == 0 and len(c["estadios"]) >= 1]
    x = np.log([c["cap_media"] for c in cj]); y = np.log([c["publico_medio"] for c in cj])
    def inc(xx, yy):
        A = np.c_[np.ones(len(xx)), xx]
        return float(np.linalg.lstsq(A, yy, rcond=None)[0][1])
    sl = inc(x, y); bs = []
    for _ in range(2000):
        i = rng.integers(0, len(x), len(x))
        if x[i].std() > 0:
            bs.append(inc(x[i], y[i]))
    elast = dict(inclinacao=round(sl, 2), ic90=[round(float(np.percentile(bs, 5)), 2), round(float(np.percentile(bs, 95)), 2)], n=len(x),
                 r=round(float(np.corrcoef(x, y)[0, 1]), 2))

    # ocupação x desempenho (clube-temporada)
    cs = [c for c in clubes if c["ano"] and c["ppg"] is not None]
    a = [c["ocupacao"] for c in cs]; b = [c["ppg"] for c in cs]
    r = float(np.corrcoef(a, b)[0, 1]); bs = []
    for _ in range(2000):
        i = rng.integers(0, len(a), len(a)); aa, bb = np.array(a)[i], np.array(b)[i]
        if aa.std() > 0 and bb.std() > 0:
            bs.append(np.corrcoef(aa, bb)[0, 1])
    desemp = dict(r=round(r, 2), ic90=[round(float(np.percentile(bs, 5)), 2), round(float(np.percentile(bs, 95)), 2)], n=len(a))

    # por horário (com o clube controlado: ocupação menos a média do clube)
    media_clube = defaultdict(list)
    for g in jogos:
        media_clube[(g["clube"], g["estadio"])].append(g["ocup"])
    mc = {k: float(np.mean(v)) for k, v in media_clube.items()}
    grupos = defaultdict(list)
    for g in jogos:
        grupos[g["grupo"]].append(g["ocup"] - mc[(g["clube"], g["estadio"])])
    horario = [dict(grupo=k, jogos=len(v), dif_pp=round(float(np.mean(v)) * 100, 1)) for k, v in sorted(grupos.items())]

    tot = dict(jogos=len(jogos), ocupacao=round(float(O.mean()), 3), publico_medio=int(P.mean()), lotados=round(float((O >= 0.9).mean()), 3),
               descartados_acima=acima, sem_estadio=sem_estadio, outros_estadios=outros, jogos_com_publico=len(pj),
               vazios=int(sum(max(g["cap"] - g["publico"], 0) for g in jogos)), pagantes_total=int(P.sum()))
    for k, v in (("estadios", estadios), ("elasticidade", elast), ("desempenho", desemp)):
        print(k, json.dumps(v, ensure_ascii=False)[:500])
    print(tot, horario)
    dados = dict(gerado=str(date.today()), anos=[2025, 2026], total=tot, estadios=estadios, clubes=clubes, faixas=faixas, elasticidade=elast,
                 desempenho=desemp, horario=horario, limite=LIM)
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("->", saida, f"{saida.stat().st_size/1024:.0f} KB")


if __name__ == "__main__":
    main()
