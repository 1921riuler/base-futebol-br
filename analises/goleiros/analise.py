"""Goleiros da Série A (2022-2026): gols evitados em relação ao que o chute pedia (xGOT do Sofascore).

Chutes no alvo (gol ou defesa) do mapa de finalizações do Sofascore, com o xGOT (qualidade do chute depois de sair, já com a colocação).
O goleiro de cada jogo vem das escalações do API-Football (titular com posição de goleiro em jogadores.csv).
Gols evitados = f * xGOT - gols, com f = gols / xGOT da liga toda: ou seja, contra a média dos goleiros, não contra o xGOT cru.
2020-2021 ficam de fora (sem escalações). Pênaltis e gols contra ficam de fora.
Uso: python analise.py [saida.json]
"""
from __future__ import annotations

import csv
import json
import os
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
FUT = Path(os.environ.get("FUT_DADOS", "C:/Users/riule/OneDrive/Área de Trabalho/Riuler/fut_data/dados"))
ANOS = [2022, 2023, 2024, 2025, 2026]
rng = np.random.default_rng(1921)
BOOT = 2000
ALIAS = {"athletico": "atletico paranaense", "atletico mineiro": "atletico mg", "chapecoense": "chapecoense sc",
         "fortaleza": "fortaleza ec", "red bull bragantino": "rb bragantino"}
NOME_TIME = {"atletico paranaense": "Athletico-PR", "atletico mg": "Atlético-MG", "chapecoense sc": "Chapecoense", "fortaleza ec": "Fortaleza",
             "rb bragantino": "Bragantino", "sport recife": "Sport", "vasco da gama": "Vasco", "sao paulo": "São Paulo", "gremio": "Grêmio",
             "ceara": "Ceará", "vitoria": "Vitória", "america mineiro": "América-MG", "atletico goianiense": "Atlético-GO", "avai": "Avaí",
             "criciuma": "Criciúma", "cuiaba": "Cuiabá", "goias": "Goiás"}


def n(s):
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower().replace("-", " ").strip()


def canon(s):
    k = n(s)
    return ALIAS.get(k, k)


def bonito(k):
    return NOME_TIME.get(k, k.title())


def corr_ic(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    r = float(np.corrcoef(a, b)[0, 1]); bs = []
    for _ in range(BOOT):
        i = rng.integers(0, len(a), len(a))
        if a[i].std() > 0 and b[i].std() > 0:
            bs.append(np.corrcoef(a[i], b[i])[0, 1])
    return dict(r=round(r, 3), ic90=[round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)], n=len(a))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"
    sf = json.loads((FUT / "raw" / "chutes" / "sofascore_chutes_todos.json").read_text(encoding="utf-8"))
    cal = [r for r in csv.DictReader(open(FUT / "calendario.csv", encoding="utf-8")) if r["liga_id"] == "71" and int(r["temporada"]) in ANOS]
    gk = {}
    for r in csv.DictReader(open(FUT / "jogadores.csv", encoding="utf-8")):
        if r["liga_id"] == "71" and r["posicao"] == "Goalkeeper":
            gk[int(float(r["jogador_id"]))] = r["nome"]
    notas = defaultdict(list)
    for f in ("notas_partida.csv", "notas_partida_71_2022_2025.csv"):
        for r in csv.DictReader(open(FUT / f, encoding="utf-8")):
            if r["liga_id"] == "71" and int(r["temporada"]) in ANOS:
                notas[(int(r["fixture_id"]), int(float(r["time_id"])))].append(r)

    # goleiro de cada lado de cada jogo da API
    por_par = defaultdict(list)  # (data, mandante, visitante) -> (mand_gk, vis_gk, temporada)
    sem = 0; trocou = 0
    for r in cal:
        fx = int(r["fixture_id"])
        lados = []
        for tid in (int(r["mandante_id"]), int(r["visitante_id"])):
            cand = [(float(x["minutos"] or 0), int(float(x["jogador_id"]))) for x in notas.get((fx, tid), []) if int(float(x["jogador_id"])) in gk]
            if not cand:
                lados.append(None); continue
            cand.sort(reverse=True)
            if cand[0][0] < 80:
                lados.append(None); trocou += 1; continue
            lados.append(cand[0][1])
        if lados[0] is None or lados[1] is None:
            sem += 1
        d = datetime.fromisoformat(r["data_hora"]).date()
        por_par[(canon(r["mandante"]), canon(r["visitante"]))].append((d, lados, int(r["temporada"]), r))

    # chutes no alvo por goleiro
    linhas = []  # ano, goleiro_id, time, xgot, gol
    jogos_gk = defaultdict(set)
    total_alvo = 0; sem_xgot = 0
    # (indexa os chutes por evento uma vez)
    por_ev = defaultdict(list)
    for ano in ANOS:
        for c in sf[str(ano)]["chutes"]:
            por_ev[(ano, c[0])].append(c)
    nao_casou = 0
    cobertos = 0
    for ano in ANOS:
        for j in sf[str(ano)]["jogos"]:
            ev, ts, home, away = j[0], j[1], j[2], j[3]
            d = datetime.fromtimestamp(ts, timezone.utc).date()
            m = [x for x in por_par.get((canon(home), canon(away)), []) if abs((x[0] - d).days) <= 1 and x[2] == ano]
            if len(m) != 1 or None in m[0][1]:
                nao_casou += 1; continue
            gh, ga = m[0][1]
            cobertos += 1
            for c in por_ev[(ano, ev)]:
                _, _, casa, _, _, _, res, sit, _, _, _, _, xgot, tipo = c
                if tipo == "own" or sit == "penalty" or res not in ("goal", "save"):
                    continue
                total_alvo += 1
                if xgot is None:
                    sem_xgot += 1; continue
                g = ga if casa else gh  # chutou o mandante -> goleiro visitante
                tm = canon(away if casa else home)
                linhas.append((ano, g, tm, float(xgot), 1.0 if res == "goal" else 0.0))
                jogos_gk[(ano, g)].add(ev)
    print(f"{cobertos} jogos casados; {nao_casou} sem goleiro/sem par; chutes no alvo {total_alvo}; sem xGOT {sem_xgot}; usados {len(linhas)}")

    A = np.array([(l[0], l[1], l[3], l[4]) for l in linhas], float)
    f_liga = A[:, 3].sum() / A[:, 2].sum()
    por_ano = {a: A[A[:, 0] == a, 3].sum() / A[A[:, 0] == a, 2].sum() for a in ANOS}
    print("f liga", round(f_liga, 3), {a: round(v, 3) for a, v in por_ano.items()})
    cru = A[:, 2].copy(); f_orig = float(f_liga)
    fa = np.array([por_ano[int(a)] for a in A[:, 0]])  # fator da própria temporada
    A[:, 2] = A[:, 2] * fa  # xGOT já ajustado ao nível de gols da temporada
    f_liga = 1.0
    q = np.minimum(A[:, 2], 0.995)

    def agrega(mask):
        x = A[mask]; qq = q[mask]
        return dict(sot=int(len(x)), gols=int(x[:, 3].sum()), xgot=float(x[:, 2].sum() * f_liga), var=float((qq * (1 - qq)).sum()))

    # por temporada
    temporadas = []
    for ano in ANOS:
        for g in sorted({int(x) for x in A[A[:, 0] == ano, 1]}):
            m = (A[:, 0] == ano) & (A[:, 1] == g)
            a = agrega(m)
            if a["sot"] < 40:
                continue
            tm = max({l[2] for l in linhas if l[0] == ano and l[1] == g}, key=lambda t: sum(1 for l in linhas if l[0] == ano and l[1] == g and l[2] == t))
            ev = a["xgot"] - a["gols"]
            temporadas.append(dict(ano=ano, goleiro=gk[g], id=g, time=bonito(tm), jogos=len(jogos_gk[(ano, g)]), sot=a["sot"], gols=a["gols"],
                                   xgot=round(a["xgot"], 1), evitados=round(ev, 1), por100=round(ev / a["sot"] * 100, 2),
                                   defesa=round(1 - a["gols"] / a["sot"], 3), z=round(ev / np.sqrt(a["var"]), 2)))
    # carreira 2022-2026
    carreira = []
    for g in sorted({int(x) for x in A[:, 1]}):
        m = A[:, 1] == g
        a = agrega(m)
        if a["sot"] < 250:
            continue
        ev = a["xgot"] - a["gols"]
        tms = defaultdict(int)
        ult = max(l[0] for l in linhas if l[1] == g)
        for l in linhas:
            if l[1] == g and l[0] == ult:
                tms[l[2]] += 1
        anos_g = sorted({int(x) for x in A[m, 0]})
        carreira.append(dict(goleiro=gk[g], time=bonito(max(tms, key=tms.get)), anos=f"{anos_g[0]}-{anos_g[-1]}" if len(anos_g) > 1 else str(anos_g[0]),
                             temporadas=len(anos_g), sot=a["sot"], gols=a["gols"], xgot=round(a["xgot"], 1), evitados=round(ev, 1),
                             por100=round(ev / a["sot"] * 100, 2), z=round(ev / np.sqrt(a["var"]), 2)))
    carreira.sort(key=lambda r: -r["evitados"])

    # persistência: mesmo goleiro em duas temporadas seguidas, 80+ chutes no alvo
    d = {(t["id"], t["ano"]): t for t in temporadas}
    pa, pb, pares = [], [], []
    for (g, ano), t in d.items():
        t2 = d.get((g, ano + 1))
        if t2 and t["sot"] >= 80 and t2["sot"] >= 80:
            pa.append(t["por100"]); pb.append(t2["por100"]); pares.append([t["goleiro"], t["ano"], t["por100"], t2["por100"]])
    pers = corr_ic(pa, pb) if len(pa) > 5 else None
    # desvio-padrão: observado x só sorte, goleiros-temporada com 80+ chutes
    base = [t for t in temporadas if t["sot"] >= 80]
    obs = np.array([t["por100"] for t in base]); luck = np.array([100 * np.sqrt(t["sot"] * 0 + 1) for t in base])
    sd_obs = float(np.std(obs))
    sd_sorte = float(np.sqrt(np.mean([(t["evitados"] / t["z"] / t["sot"] * 100) ** 2 for t in base if t["z"] != 0])))
    hab = float(np.sqrt(max(sd_obs ** 2 - sd_sorte ** 2, 0)))
    print("persistência", pers, "sd obs", round(sd_obs, 2), "sd sorte", round(sd_sorte, 2), "hab", round(hab, 2), "n temporadas", len(base))

    # estimativa encolhida: puxa o por100 para zero na proporção da incerteza de cada amostra
    for lista in (temporadas, carreira):
        for t in lista:
            sorte = abs(t["evitados"] / t["z"] / t["sot"] * 100) if t["z"] else 3.2
            fator = hab ** 2 / (hab ** 2 + sorte ** 2)
            t["esperado"] = round(fator * t["por100"], 2)
    # liga por ano
    liga = []
    for ano in ANOS:
        a = agrega(A[:, 0] == ano)
        liga.append(dict(ano=ano, sot=a["sot"], gols=a["gols"], xgot_cru=round(float(cru[A[:, 0] == ano].sum()), 1), fator=round(por_ano[ano], 3),
                         defesa=round(1 - a["gols"] / a["sot"], 3)))
    tot = dict(sot=int(len(A)), gols=int(A[:, 3].sum()), xgot_cru=round(float(cru.sum()), 1), fator=round(f_orig, 3), jogos=cobertos,
               goleiros=len({int(x) for x in A[:, 1]}), sem_xgot=sem_xgot, nao_casou=nao_casou)
    dados = dict(gerado=str(date.today()), anos=ANOS, total=tot, liga=liga, carreira=carreira, temporadas=temporadas,
                 persistencia=dict(correlacao=pers, sd_observado=round(sd_obs, 2), sd_sorte=round(sd_sorte, 2), sd_habilidade=round(hab, 2), n_temporadas=len(base), pares=pares))
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("->", saida, f"{saida.stat().st_size/1024:.0f} KB")
    for r in carreira[:6] + carreira[-6:]:
        print(r)


if __name__ == "__main__":
    main()
