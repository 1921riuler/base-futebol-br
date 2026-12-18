"""Quem é insubstituível: o saldo de gols do time com e sem cada titular habitual (Série A 2022-2026).

Dados (API-Football, cache do fut_data em dados/raw):
- fixtures_71_<ano>.json: jogos, mandante, visitante e placar;
- fixplayers_<id>.json: quem jogou cada partida, minutos, se começou e posição;
- injuries_71_<ano>.json: lesões e suspensões por jogo (tipo "Missing Fixture").

Método
------
Titular habitual: começou pelo menos 10 jogos e 40% dos jogos do time na temporada.
Só conta como fora entre o primeiro e o último jogo que ele começou pelo time na temporada.
Para cada jogo, um titular habitual que não começou está "fora". Dois motivos:
  desfalque: não foi relacionado (lesão, suspensão, seleção) ou consta como desfalque em /injuries;
  banco: foi relacionado e começou no banco (rodízio, escolha do técnico, volta de lesão).

Modelo (uma linha por jogo, do ponto de vista do mandante):
  saldo = mando + força[mandante, temporada] - força[visitante, temporada]
          + soma(efeito do titular fora do mandante) - soma(efeito do titular fora do visitante)
A força de cada time na temporada é a do time com os titulares habituais. O efeito de cada jogador
(por temporada) é encolhido para zero (ridge), com o encolhimento escolhido por validação cruzada:
um jogador fica fora poucas vezes, e sem isso o ranking seria só ruído.

Também: efeito médio por posição (sem encolhimento), separado por motivo; estabilidade do efeito
de um ano para o outro; relação com a nota média do jogador.

Uso: python analises/insubstituiveis/analise.py [saida.json]
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import duckdb
import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
FUT_DADOS = Path(os.environ.get("FUT_DADOS", "C:/Users/riule/OneDrive/Área de Trabalho/Riuler/fut_data/dados"))
RAW = FUT_DADOS / "raw"
TEMPORADAS = [2022, 2023, 2024, 2025, 2026]
ENCERRADO = {"FT", "AET", "PEN"}
MIN_TITULAR, FRAC_TITULAR = 10, 0.4
LAM_TIME = 1.0
POS = {"G": "Goleiro", "D": "Defensor", "M": "Meio-campista", "F": "Atacante"}
rng = np.random.default_rng(1921)


def ler(nome):
    p = RAW / nome
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ---------------------------------------------------------------- dados

def carregar():
    jogos = []
    for ano in TEMPORADAS:
        fx = ler(f"fixtures_71_{ano}.json")["response"]
        inj = ler(f"injuries_71_{ano}.json")
        fora_lista = set()
        if inj:
            for r in inj["response"]:
                if r["player"].get("type") == "Missing Fixture":
                    fora_lista.add((r["fixture"]["id"], r["player"]["id"]))
        sem_cache = 0
        for j in fx:
            if j["fixture"]["status"]["short"] not in ENCERRADO:
                continue
            fid = j["fixture"]["id"]
            fp = ler(f"fixplayers_{fid}.json")
            if not fp or len(fp["response"]) != 2:
                sem_cache += 1
                continue
            lados = {}
            for t in fp["response"]:
                tit, rel, pos, nota = set(), set(), {}, {}
                for p in t["players"]:
                    g = p["statistics"][0]["games"]
                    pid = p["player"]["id"]
                    rel.add(pid)
                    if g.get("position"):
                        pos[pid] = g["position"]
                    if g.get("minutes") and g.get("substitute") is False:
                        tit.add(pid)
                        if g.get("rating"):
                            nota[pid] = float(g["rating"])
                lados[t["team"]["id"]] = dict(tit=tit, rel=rel, pos=pos, nota=nota)
            h, a = j["teams"]["home"]["id"], j["teams"]["away"]["id"]
            if set(lados) != {h, a} or j["goals"]["home"] is None:
                sem_cache += 1
                continue
            jogos.append(dict(ano=ano, fid=fid, data=j["fixture"]["date"][:10], h=h, a=a,
                              gh=j["goals"]["home"], ga=j["goals"]["away"], lados=lados,
                              lesao={pid for (f, pid) in fora_lista if f == fid}))
        print(f"{ano}: {sum(1 for x in jogos if x['ano'] == ano)} jogos ({sem_cache} sem escalação)")
    return jogos


def habituais(jogos):
    """Titulares habituais por (time, temporada), com posição mais comum e nota média como titular."""
    ini, njog, pos, notas = Counter(), Counter(), defaultdict(Counter), defaultdict(list)
    datas = defaultdict(list)
    for j in jogos:
        for t, L in j["lados"].items():
            njog[(t, j["ano"])] += 1
            for p in L["tit"]:
                ini[(t, j["ano"], p)] += 1
                datas[(t, j["ano"], p)].append(j["data"])
                if p in L["pos"]:
                    pos[(t, j["ano"], p)][L["pos"][p]] += 1
                if p in L["nota"]:
                    notas[(t, j["ano"], p)].append(L["nota"][p])
    hab = {}
    for (t, ano, p), n in ini.items():
        if n >= MIN_TITULAR and n >= FRAC_TITULAR * njog[(t, ano)]:
            hab[(t, ano, p)] = dict(inicios=n, jogos_time=njog[(t, ano)],
                                    de=min(datas[(t, ano, p)]), ate=max(datas[(t, ano, p)]),
                                    pos=pos[(t, ano, p)].most_common(1)[0][0] if pos[(t, ano, p)] else "M",
                                    nota=float(np.mean(notas[(t, ano, p)])) if notas[(t, ano, p)] else None)
    return hab


def ausencias(jogos, hab):
    """Para cada jogo e lado, a lista de (chave do jogador, motivo) dos habituais que não começaram."""
    por_time = defaultdict(list)
    for k in hab:
        por_time[(k[0], k[1])].append(k)
    for j in jogos:
        j["fora"] = {}
        for t, L in j["lados"].items():
            f = []
            for k in por_time[(t, j["ano"])]:
                p = k[2]
                # só conta como fora entre o primeiro e o último jogo em que começou pelo time na
                # temporada: antes da chegada e depois da venda ele não estava no elenco
                if p in L["tit"] or not (hab[k]["de"] <= j["data"] <= hab[k]["ate"]):
                    continue
                motivo = "desfalque" if (p not in L["rel"] or p in j["lesao"]) else "banco"
                f.append((k, motivo))
            j["fora"][t] = f


# ---------------------------------------------------------------- regressão

def ridge(X, y, pen):
    A = X.T @ X + np.diag(pen)
    return np.linalg.solve(A, X.T @ y)


def montar(jogos, colunas_extra):
    """Matriz base (mando + força de time por temporada) e as colunas extras dadas por função."""
    ts = sorted({(t, j["ano"]) for j in jogos for t in (j["h"], j["a"])})
    iT = {k: i for i, k in enumerate(ts)}
    nT = len(ts)
    extras, nE = colunas_extra
    X = np.zeros((len(jogos), 1 + nT + nE))
    y = np.zeros(len(jogos))
    for r, j in enumerate(jogos):
        X[r, 0] = 1
        X[r, 1 + iT[(j["h"], j["ano"])]] += 1
        X[r, 1 + iT[(j["a"], j["ano"])]] -= 1
        for c, v in extras(j):
            X[r, 1 + nT + c] += v
        y[r] = j["gh"] - j["ga"]
    return X, y, nT


def modelo_jogadores(jogos, hab, lam):
    """Colunas: mando, força dos times, 4 posições (titular fora, sem encolhimento) e um desvio por
    jogador-temporada em relação à média da posição, encolhido para zero com peso lam."""
    chaves = sorted(hab)
    iP = {k: i for i, k in enumerate(chaves)}
    iPos = {p: i for i, p in enumerate("GDMF")}

    def ex(j):
        for lado, s in ((j["h"], 1), (j["a"], -1)):
            for k, _ in j["fora"][lado]:
                yield iPos[hab[k]["pos"]], s
                yield 4 + iP[k], s
    X, y, nT = montar(jogos, (ex, 4 + len(chaves)))
    return X, y, nT, chaves


def penal(nT, nJ, lam):
    return np.r_[0.0, np.full(nT, LAM_TIME), np.zeros(4), np.full(nJ, lam)]


def cv_lambda(jogos, hab, grade, k=10):
    """Erro quadrático fora da amostra (validação cruzada por jogo) de três modelos:
    sem ausências, só a média por posição, e posição + desvio de cada jogador (para cada lam)."""
    X, y, nT, chaves = modelo_jogadores(jogos, hab, 1.0)
    nJ = len(chaves)
    dobra = rng.integers(0, k, len(y))

    def erro(Xs, pen):
        e = 0.0
        for f in range(k):
            tr, te = dobra != f, dobra == f
            b = ridge(Xs[tr], y[tr], pen)
            e += float(((y[te] - Xs[te] @ b) ** 2).sum())
        return e / len(y)
    base = erro(X[:, : 1 + nT], np.r_[0.0, np.full(nT, LAM_TIME)])
    pos = erro(X[:, : 1 + nT + 4], np.r_[0.0, np.full(nT, LAM_TIME), np.zeros(4)])
    out = [(lam, erro(X, penal(nT, nJ, lam))) for lam in grade]
    return out, base, pos


def modelo_posicao(jogos, hab, por_motivo=False):
    """Efeito médio de um titular habitual fora, por posição (e por motivo), sem encolhimento."""
    grupos = [(p, m) for p in "GDMF" for m in (("desfalque", "banco") if por_motivo else ("todos",))]
    iG = {g: i for i, g in enumerate(grupos)}

    def ex(j):
        for lado, s in ((j["h"], 1), (j["a"], -1)):
            for k, mot in j["fora"][lado]:
                yield iG[(hab[k]["pos"], mot if por_motivo else "todos")], s
    X, y, nT = montar(jogos, (ex, len(grupos)))
    pen = np.r_[0.0, np.full(nT, LAM_TIME), np.zeros(len(grupos))]
    b = ridge(X, y, pen)
    res = y - X @ b
    # erro-padrão robusto (HC1)
    A = np.linalg.inv(X.T @ X + np.diag(pen))
    meat = (X * res[:, None] ** 2).T @ X
    V = A @ meat @ A * len(y) / (len(y) - X.shape[1])
    se = np.sqrt(np.diag(V))
    n = Counter()
    for j in jogos:
        for lado in (j["h"], j["a"]):
            for k, mot in j["fora"][lado]:
                n[(hab[k]["pos"], mot if por_motivo else "todos")] += 1
    return [dict(posicao=POS[p], motivo=m, efeito=round(float(b[1 + nT + iG[(p, m)]]), 3),
                 ep=round(float(se[1 + nT + iG[(p, m)]]), 3), ausencias=int(n[(p, m)])) for p, m in grupos]


# ---------------------------------------------------------------- principal

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"
    jogos = carregar()
    hab = habituais(jogos)
    ausencias(jogos, hab)
    print(f"{len(jogos)} jogos, {len(hab)} titulares habituais (jogador-temporada)")

    con = duckdb.connect(str(RAIZ / "futebol.duckdb"), read_only=True)
    nome_j = dict(con.execute("select jogador_id, nome from core.dim_jogadores").fetchall())
    nome_t = dict(con.execute("select time_id, nome_exibicao from core.dim_times").fetchall())
    con.close()

    grade = [5, 10, 20, 40, 80, 160, 320, 640]
    cv, erro0, erro_pos = cv_lambda(jogos, hab, grade)
    lam = min(cv, key=lambda x: x[1])[0]
    print("CV:", [(l, round(e, 4)) for l, e in cv], "sem ausências:", round(erro0, 4),
          "só posição:", round(erro_pos, 4), "-> λ", lam)
    X, y, nT, chaves = modelo_jogadores(jogos, hab, lam)
    b = ridge(X, y, penal(nT, len(chaves), lam))
    media_pos = {p: float(b[1 + nT + i]) for i, p in enumerate("GDMF")}
    desvio = {k: float(b[1 + nT + 4 + i]) for i, k in enumerate(chaves)}
    efeito = {k: media_pos[hab[k]["pos"]] + desvio[k] for k in chaves}
    # quase sem encolhimento, para a estabilidade ano a ano
    b_bruto = ridge(X, y, penal(nT, len(chaves), 1.0))
    bruto = {k: float(b_bruto[1 + nT + 4 + i]) for i, k in enumerate(chaves)}

    # contagens e saldo bruto com e sem
    fora_n = Counter()
    fora_mot = defaultdict(Counter)
    sg_com, sg_sem = defaultdict(list), defaultdict(list)
    for j in jogos:
        for lado, s in ((j["h"], 1), (j["a"], -1)):
            sg = s * (j["gh"] - j["ga"])
            fora_k = {k for k, _ in j["fora"][lado]}
            for k, mot in j["fora"][lado]:
                fora_n[k] += 1
                fora_mot[k][mot] += 1
            for k in (x for x in hab if x[0] == lado and x[1] == j["ano"]):
                if k in fora_k:
                    sg_sem[k].append(sg)
                elif j["lados"][lado]["tit"].__contains__(k[2]):
                    sg_com[k].append(sg)

    jogadores = []
    for k in chaves:
        t, ano, p = k
        h = hab[k]
        jogadores.append(dict(
            ano=ano, jogador=nome_j.get(p, str(p)), time=nome_t.get(t, str(t)), posicao=POS[h["pos"]],
            inicios=h["inicios"], jogos_time=h["jogos_time"], fora=fora_n[k],
            desfalque=fora_mot[k]["desfalque"], banco=fora_mot[k]["banco"],
            nota=round(h["nota"], 2) if h["nota"] else None,
            saldo_com=round(float(np.mean(sg_com[k])), 2) if sg_com[k] else None,
            saldo_sem=round(float(np.mean(sg_sem[k])), 2) if sg_sem[k] else None,
            efeito=round(efeito[k], 3), desvio=round(desvio[k], 3),
        ))

    # estabilidade: mesmo jogador, temporadas seguidas, com 4+ jogos fora em cada
    pares = []
    por_jog = defaultdict(dict)
    for k in chaves:
        if fora_n[k] >= 4:
            por_jog[k[2]][k[1]] = (bruto[k], efeito[k])
    for p, d in por_jog.items():
        for ano in d:
            if ano + 1 in d:
                pares.append((d[ano], d[ano + 1]))
    estab = dict(pares=len(pares))
    if len(pares) >= 10:
        a = np.array([x[0][0] for x in pares]); c = np.array([x[1][0] for x in pares])
        r = float(np.corrcoef(a, c)[0, 1])
        bs = []
        for _ in range(2000):
            i = rng.integers(0, len(pares), len(pares))
            bs.append(np.corrcoef(a[i], c[i])[0, 1])
        estab.update(correlacao=round(r, 3), ic90=[round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)])

    # relação com a nota
    com_nota = [(x["nota"], x["desvio"]) for x in jogadores if x["nota"] and x["fora"] >= 4]
    rn = float(np.corrcoef([a for a, _ in com_nota], [b for _, b in com_nota])[0, 1]) if com_nota else None
    quartis = []
    notas = np.array([a for a, _ in com_nota]); efs = np.array([b for _, b in com_nota])
    cortes = np.quantile(notas, [0, 0.25, 0.5, 0.75, 1])
    for i in range(4):
        m = (notas >= cortes[i]) & (notas <= cortes[i + 1] if i == 3 else notas < cortes[i + 1])
        quartis.append(dict(faixa=[round(float(cortes[i]), 2), round(float(cortes[i + 1]), 2)], n=int(m.sum()),
                            efeito_medio=round(float(efs[m].mean()), 3)))

    pos_todos = modelo_posicao(jogos, hab)
    pos_motivo = modelo_posicao(jogos, hab, por_motivo=True)

    # custo dos desfalques por time e temporada: soma dos efeitos (encolhidos) dos habituais que ficaram fora
    custo = defaultdict(lambda: [0.0, 0, 0])
    for j in jogos:
        for lado in (j["h"], j["a"]):
            c = custo[(lado, j["ano"])]
            c[1] += 1
            for k, mot in j["fora"][lado]:
                c[0] += efeito[k]
                c[2] += 1
    times = [dict(ano=a, time=nome_t.get(t, str(t)), custo_gols=round(v[0], 1), jogos=v[1], ausencias=v[2],
                  ausencias_por_jogo=round(v[2] / v[1], 2)) for (t, a), v in custo.items()]

    # conversão gol de saldo -> pontos: inclinação de pontos por jogo sobre saldo por jogo dos times
    ppj, spj = [], []
    agg = defaultdict(lambda: [0, 0, 0])
    for j in jogos:
        for lado, s in ((j["h"], 1), (j["a"], -1)):
            sg = s * (j["gh"] - j["ga"])
            a = agg[(lado, j["ano"])]
            a[0] += 3 if sg > 0 else (1 if sg == 0 else 0); a[1] += sg; a[2] += 1
    for v in agg.values():
        ppj.append(v[0] / v[2]); spj.append(v[1] / v[2])
    pts_por_gol = float(np.polyfit(spj, ppj, 1)[0])

    dados = dict(
        atualizado=date.today().isoformat(), temporadas=TEMPORADAS, jogos=len(jogos), habituais=len(hab),
        criterio=dict(min_inicios=MIN_TITULAR, fracao=FRAC_TITULAR), lambda_=lam,
        cv=[dict(lam=l, erro=round(e, 4)) for l, e in cv], cv_sem_ausencias=round(erro0, 4), cv_so_posicao=round(erro_pos, 4),
        pontos_por_gol=round(pts_por_gol, 3),
        posicao=pos_todos, posicao_motivo=pos_motivo, estabilidade=estab,
        nota=dict(correlacao=round(rn, 3) if rn is not None else None, quartis=quartis),
        jogadores=jogadores, times=times,
        ausencias_total=int(sum(fora_n.values())),
        motivos=dict(Counter(m for j in jogos for lado in (j["h"], j["a"]) for _, m in j["fora"][lado])),
    )
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print("Posição:", pos_todos)
    print("Posição x motivo:", pos_motivo)
    print("Estabilidade:", estab)
    print("Nota:", rn, quartis)
    print("Pontos por gol de saldo:", round(pts_por_gol, 3), "| motivos:", dados["motivos"])
    for ano in (2026,):
        L = sorted((x for x in jogadores if x["ano"] == ano and x["fora"] >= 3), key=lambda x: x["efeito"])
        print(f"Mais insubstituíveis {ano}:")
        for x in L[:12]:
            print("  ", x)
    print(f"-> {saida} {saida.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
