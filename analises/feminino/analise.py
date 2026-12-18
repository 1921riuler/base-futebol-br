"""Brasileirão Feminino A1 (2016-2026): liga, times e jogadoras, com a Série A masculina como régua.

Dados (API-Football, liga 74, cache do fut_data em dados/raw, coletados por coleta/coletar_feminino.py):
- fixtures_74_<ano>.json: jogos e placares (2016-2026);
- fixlote_74_<ano>_<n>.json: escalações e eventos por jogo (2019-2026).
O endpoint /players não serve para esta liga (devolve jogadores do masculino, sem estatísticas).
Para comparar: fixtures_71_<ano>.json (Série A masculina).

A API não registra assistências nem estatística por jogadora em cada jogo nesta liga. Gols vêm dos
eventos; minutos, das escalações e substituições (no evento "subst", player = quem sai, assist = quem entra).

Equilíbrio: razão de Noll-Scully = desvio-padrão real dos pontos por jogo dividido pelo desvio que
uma liga de times iguais teria com o mesmo calendário e as mesmas frequências de vitória do mandante,
empate e vitória do visitante (simulado). 1 = todos iguais; quanto maior, mais desigual.

Uso: python analises/feminino/analise.py [saida.json]
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
FUT_DADOS = Path(os.environ.get("FUT_DADOS", "C:/Users/riule/OneDrive/Área de Trabalho/Riuler/fut_data/dados"))
RAW = FUT_DADOS / "raw"
ANOS = list(range(2016, 2027))
ENCERRADO = {"FT", "AET", "PEN"}
DETALHE_DESDE = 2019
SIMS = 400
rng = np.random.default_rng(1921)

# Campeões cuja fase final não está na API (fonte: CBF).
CAMPEOES_FORA_DA_API = {2018: ("Corinthians", "Rio Preto"), 2019: ("Ferroviária", "Corinthians")}
NOMES = {"Ferroviaria": "Ferroviária", "Sao Paulo": "São Paulo", "Gremio": "Grêmio", "Atletico Mineiro": "Atlético-MG",
         "Atletico-MG": "Atlético-MG", "America Mineiro": "América-MG", "Real Brasilia": "Real Brasília",
         "Avai/Kindermann": "Avaí/Kindermann", "Avai": "Avaí", "Vitoria": "Vitória", "Ceara": "Ceará",
         "Minas Brasilia": "Minas Brasília", "Sao Jose": "São José", "Iranduba": "Iranduba", "Juventude": "Juventude",
         "Botafogo": "Botafogo", "Flamengo": "Flamengo", "Fluminense": "Fluminense", "Bahia": "Bahia",
         "Esmac": "ESMAC", "Napoli": "Napoli-SC", "Audax": "Audax", "Sport Recife": "Sport", "Atletico GO": "Atlético-GO",
         "Internacional RS": "Internacional", "RB Bragantino": "Bragantino", "Atlético Mineiro": "Atlético-MG",
         "Athletico Paranaense": "Athletico-PR", "Vasco Da Gama": "Vasco", "Duque De Caxias": "Duque de Caxias",
         "Gremio Osasco Audax": "Audax", "Sao Francisco": "São Francisco", "Vitoria Das Tab.": "Vitória das Tabocas",
         "Vitória BA": "Vitória", "Vitória PE": "Vitória (PE)", "Ec Vitoria": "EC Vitória", "Foz-Athletico": "Foz-Athletico"}


def ler(nome):
    p = RAW / nome
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def nome_time(n):
    n = re.sub(r"\s+W$", "", n.strip())
    return NOMES.get(n, n)


def fase(rodada):
    r = rodada.lower()
    if any(x in r for x in ("final", "semi", "quarter", "p.off")):
        return "mata"
    return "liga"


# ---------------------------------------------------------------- jogos

def jogos_liga(liga, ano):
    d = ler(f"fixtures_{liga}_{ano}.json")
    if not d:
        return []
    out = []
    for j in d["response"]:
        if j["fixture"]["status"]["short"] not in ENCERRADO or j["goals"]["home"] is None:
            continue
        pen = j["score"].get("penalty") or {}
        out.append(dict(id=j["fixture"]["id"], ano=ano, data=j["fixture"]["date"][:10], rodada=j["league"]["round"],
                        fase=fase(j["league"]["round"]), h=j["teams"]["home"]["id"], a=j["teams"]["away"]["id"],
                        hn=nome_time(j["teams"]["home"]["name"]), an=nome_time(j["teams"]["away"]["name"]),
                        gh=j["goals"]["home"], ga=j["goals"]["away"],
                        ph=pen.get("home"), pa=pen.get("away")))
    return out


def noll_scully(jogos):
    """Razão de Noll-Scully dos pontos por jogo, com o calendário real (só jogos de liga)."""
    if not jogos:
        return None
    times = sorted({j["h"] for j in jogos} | {j["a"] for j in jogos})
    idx = {t: i for i, t in enumerate(times)}
    H = np.array([idx[j["h"]] for j in jogos]); A = np.array([idx[j["a"]] for j in jogos])
    res = np.array([0 if j["gh"] > j["ga"] else (1 if j["gh"] == j["ga"] else 2) for j in jogos])
    freq = np.bincount(res, minlength=3) / len(res)
    n = np.bincount(H, minlength=len(times)) + np.bincount(A, minlength=len(times))

    def sd_ppg(r):
        ph = np.where(r == 0, 3, np.where(r == 1, 1, 0)); pa = np.where(r == 2, 3, np.where(r == 1, 1, 0))
        pts = np.bincount(H, ph, len(times)) + np.bincount(A, pa, len(times))
        return float(np.std(pts / n))
    real = sd_ppg(res)
    ideal = np.mean([sd_ppg(rng.choice(3, len(res), p=freq)) for _ in range(SIMS)])
    return real / ideal


def resumo_liga(jogos):
    L = [j for j in jogos if j["fase"] == "liga"]
    if not L:
        return None
    gh = np.array([j["gh"] for j in L]); ga = np.array([j["ga"] for j in L])
    return dict(jogos=len(L), times=len({j["h"] for j in L} | {j["a"] for j in L}),
                gols_jogo=round(float((gh + ga).mean()), 2),
                casa=round(float((gh > ga).mean()), 3), empate=round(float((gh == ga).mean()), 3),
                fora=round(float((gh < ga).mean()), 3),
                goleadas=round(float((np.abs(gh - ga) >= 4).mean()), 3),
                zero_a_zero=round(float(((gh == 0) & (ga == 0)).mean()), 3),
                noll_scully=round(float(noll_scully(L)), 2))


def campeao(jogos, ano):
    if ano in CAMPEOES_FORA_DA_API:
        c, v = CAMPEOES_FORA_DA_API[ano]
        return dict(ano=ano, campeao=c, vice=v, fonte="CBF (fase final fora da API)")
    finais = [j for j in jogos if re.search(r"final", j["rodada"], re.I) and not re.search(r"semi|quarter|qf|sf", j["rodada"], re.I)]
    if not finais:
        return dict(ano=ano, campeao=None, vice=None, fonte="sem final na API")
    gols, pen = Counter(), Counter()
    nomes = {}
    for j in finais:
        gols[j["h"]] += j["gh"]; gols[j["a"]] += j["ga"]
        nomes[j["h"]], nomes[j["a"]] = j["hn"], j["an"]
        if j["ph"] is not None:
            pen[j["h"]] += j["ph"]; pen[j["a"]] += j["pa"]
    (t1, g1), (t2, g2) = gols.most_common(2)
    if g1 == g2:
        t1, t2 = sorted((t1, t2), key=lambda t: -pen[t])
    placar = " · ".join(f'{j["hn"]} {j["gh"]}x{j["ga"]} {j["an"]}' + (f' ({j["ph"]}x{j["pa"]} pên.)' if j["ph"] is not None else "")
                        for j in sorted(finais, key=lambda j: j["data"]))
    return dict(ano=ano, campeao=nomes[t1], vice=nomes[t2], placar=placar, fonte="API-Football")


def tabela(jogos):
    T = defaultdict(lambda: dict(j=0, v=0, e=0, d=0, gp=0, gc=0))
    nomes = {}
    for j in jogos:
        for t, n, gp, gc in ((j["h"], j["hn"], j["gh"], j["ga"]), (j["a"], j["an"], j["ga"], j["gh"])):
            x = T[t]; nomes[t] = n
            x["j"] += 1; x["gp"] += gp; x["gc"] += gc
            x["v" if gp > gc else ("e" if gp == gc else "d")] += 1
    out = []
    for t, x in T.items():
        pts = 3 * x["v"] + x["e"]
        out.append(dict(time=nomes[t], time_id=t, **x, pts=pts, sg=x["gp"] - x["gc"],
                        aproveitamento=round(pts / (3 * x["j"]), 3)))
    return sorted(out, key=lambda r: (-r["pts"], -r["v"], -r["sg"], -r["gp"]))


# ---------------------------------------------------------------- jogadoras

def detalhes(ano):
    out = []
    k = 0
    while True:
        d = ler(f"fixlote_74_{ano}_{k:02d}.json")
        if not d:
            break
        out += d["response"]
        k += 1
    return out


def jogadoras_temporada(ano):
    js = detalhes(ano)
    P = defaultdict(lambda: dict(jogos=0, titular=0, minutos=0, gols=0, penaltis=0, gols_contra=0, amarelos=0, vermelhos=0,
                                 times=Counter(), nome=None))
    sem_escalacao = gols_ok = 0
    for j in js:
        g = [e for e in j["events"] if e["type"] == "Goal" and e["detail"] != "Missed Penalty"]
        gols_ok += len(g) == (j["goals"]["home"] or 0) + (j["goals"]["away"] or 0)
        times = {j["teams"]["home"]["id"]: nome_time(j["teams"]["home"]["name"]),
                 j["teams"]["away"]["id"]: nome_time(j["teams"]["away"]["name"])}
        fim = max([90] + [e["time"]["elapsed"] for e in j["events"] if e["time"]["elapsed"] and e["time"]["elapsed"] <= 90])
        fim = 90 if fim < 120 else 120
        lus = j.get("lineups") or []
        ok = len(lus) == 2 and all(len(l.get("startXI") or []) == 11 for l in lus)
        if not ok:
            sem_escalacao += 1
        entra, sai = {}, {}
        if ok:
            for l in lus:
                for p in l["startXI"]:
                    pid = p["player"]["id"]
                    if pid:
                        entra[pid] = (0, l["team"]["id"], p["player"]["name"])
        for e in j["events"]:
            m = min(e["time"]["elapsed"] or 0, fim)
            if e["type"] == "subst" and ok:
                if e["player"]["id"]:
                    sai[e["player"]["id"]] = m
                if e["assist"]["id"]:
                    entra[e["assist"]["id"]] = (m, e["team"]["id"], e["assist"]["name"])
            elif e["type"] == "Card" and "Red" in (e["detail"] or "") and e["player"]["id"]:
                if ok:
                    sai[e["player"]["id"]] = m
                P[e["player"]["id"]]["vermelhos"] += 1
            elif e["type"] == "Card" and "Yellow" in (e["detail"] or "") and e["player"]["id"]:
                P[e["player"]["id"]]["amarelos"] += 1
        for pid, (ini, tid, nome) in entra.items():
            x = P[pid]
            x["jogos"] += 1; x["titular"] += ini == 0
            x["minutos"] += max(0, sai.get(pid, fim) - ini)
            x["times"][times.get(tid, str(tid))] += 1
            x["nome"] = x["nome"] or nome
        for e in j["events"]:
            if e["type"] != "Goal" or not e["player"]["id"] or e["detail"] == "Missed Penalty":
                continue
            x = P[e["player"]["id"]]
            x["nome"] = x["nome"] or e["player"]["name"]
            if e["detail"] == "Own Goal":
                x["gols_contra"] += 1
                continue
            x["gols"] += 1; x["penaltis"] += e["detail"] == "Penalty"
            if not x["times"]:
                x["times"][times.get(e["team"]["id"], "")] += 0
    out = []
    for pid, x in P.items():
        if not x["nome"] or (x["jogos"] == 0 and x["gols"] == 0):
            continue
        out.append(dict(ano=ano, id=pid, jogadora=x["nome"], time=" / ".join(t for t, _ in x["times"].most_common(2)) or "",
                        jogos=x["jogos"], titular=x["titular"], minutos=x["minutos"], gols=x["gols"], penaltis=x["penaltis"],
                        amarelos=x["amarelos"], vermelhos=x["vermelhos"]))
    return out, len(js), sem_escalacao, gols_ok


# ---------------------------------------------------------------- principal

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"

    anos, campeoes, classif, todos = [], [], {}, []
    for ano in ANOS:
        J = jogos_liga(74, ano)
        todos += J
        fem = resumo_liga(J)
        masc = resumo_liga([dict(j, fase="liga") for j in jogos_liga(71, ano)])
        formato = Counter(j["fase"] for j in J)
        anos.append(dict(ano=ano, feminino=fem, masculino=masc, jogos_total=len(J), jogos_mata=formato["mata"]))
        campeoes.append(campeao(J, ano))
        classif[ano] = tabela([j for j in J if j["fase"] == "liga"])

    geral = tabela(todos)
    titulos = Counter(c["campeao"] for c in campeoes if c["campeao"])
    temporadas = defaultdict(set)
    for j in todos:
        temporadas[j["hn"]].add(j["ano"]); temporadas[j["an"]].add(j["ano"])
    for r in geral:
        r["titulos"] = titulos.get(r["time"], 0)
        r["temporadas"] = len(temporadas[r["time"]])

    # força relativa: aproveitamento dos 4 primeiros da fase de liga contra o resto
    concentracao = []
    for ano in ANOS:
        t = classif[ano]
        if not t:
            continue
        top4 = {r["time_id"] for r in t[:4]}
        L = [j for j in todos if j["ano"] == ano and j["fase"] == "liga"]
        cruz = [j for j in L if (j["h"] in top4) != (j["a"] in top4)]
        pts = sum((3 if (j["gh"] > j["ga"]) == (j["h"] in top4) and j["gh"] != j["ga"] else (1 if j["gh"] == j["ga"] else 0)) for j in cruz)
        gols_top = sum(j["gh"] if j["h"] in top4 else j["ga"] for j in cruz)
        gols_resto = sum(j["ga"] if j["h"] in top4 else j["gh"] for j in cruz)
        concentracao.append(dict(ano=ano, jogos=len(cruz), aproveitamento_top4=round(pts / (3 * len(cruz)), 3) if cruz else None,
                                 saldo_por_jogo=round((gols_top - gols_resto) / len(cruz), 2) if cruz else None))
    # mesma medida para o masculino
    for c in concentracao:
        M = [dict(j, fase="liga") for j in jogos_liga(71, c["ano"])]
        if not M:
            continue
        t = tabela(M); top4 = {r["time_id"] for r in t[:4]}
        cruz = [j for j in M if (j["h"] in top4) != (j["a"] in top4)]
        pts = sum((3 if (j["gh"] > j["ga"]) == (j["h"] in top4) and j["gh"] != j["ga"] else (1 if j["gh"] == j["ga"] else 0)) for j in cruz)
        c["masc_aproveitamento_top4"] = round(pts / (3 * len(cruz)), 3)

    jogadoras, cobertura = [], []
    for ano in range(DETALHE_DESDE, ANOS[-1] + 1):
        L, n, sem, gols_ok = jogadoras_temporada(ano)
        jogadoras += L
        cobertura.append(dict(ano=ano, jogos=n, sem_escalacao=sem, jogadoras=len(L), gols_batem_placar=gols_ok))
        print(f"{ano}: {n} jogos ({sem} sem escalação, gols dos eventos batem com o placar em {gols_ok}), {len(L)} jogadoras")

    # artilharia histórica (2019-2026)
    hist = defaultdict(lambda: dict(gols=0, jogos=0, minutos=0, temporadas=0, times=Counter(), nome=""))
    for x in jogadoras:
        h = hist[x["id"]]
        h["gols"] += x["gols"]; h["jogos"] += x["jogos"]; h["minutos"] += x["minutos"]; h["temporadas"] += 1
        h["nome"] = x["jogadora"]
        for t in x["time"].split(" / "):
            if t:
                h["times"][t] += 1
    historico = sorted((dict(jogadora=h["nome"], gols=h["gols"], jogos=h["jogos"], minutos=h["minutos"], temporadas=h["temporadas"],
                             times=", ".join(t for t, _ in h["times"].most_common(3))) for h in hist.values() if h["gols"] >= 10),
                       key=lambda r: -r["gols"])

    # público para jogadoras: idade média das artilheiras etc. ficam no JSON por temporada
    dados = dict(atualizado=date.today().isoformat(), anos=anos, campeoes=campeoes,
                 classificacao={str(a): v for a, v in classif.items()}, geral=geral, concentracao=concentracao,
                 jogadoras=[x for x in jogadoras if x["jogos"] > 0 or x["gols"] > 0], historico=historico[:60],
                 cobertura=cobertura)
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for a in anos:
        f, m = a["feminino"], a["masculino"]
        print(a["ano"], "fem", f and {k: f[k] for k in ("jogos", "times", "gols_jogo", "casa", "goleadas", "noll_scully")},
              "| masc", m and {k: m[k] for k in ("gols_jogo", "casa", "goleadas", "noll_scully")})
    for c in campeoes:
        print(c)
    print("Concentração:", concentracao)
    print("Geral top 8:", [(r["time"], r["pts"], r["aproveitamento"], r["titulos"]) for r in geral[:8]])
    print("Artilheiras históricas:", [(h["jogadora"], h["gols"]) for h in historico[:10]])
    for ano in (2026, 2025):
        top = sorted((x for x in jogadoras if x["ano"] == ano), key=lambda x: -x["gols"])[:5]
        print(ano, [(x["jogadora"], x["time"], x["gols"], x["minutos"]) for x in top])
    print(f"-> {saida} {saida.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
