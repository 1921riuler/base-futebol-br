"""Modelo próprio de xG: precisão, calibração, comparação com o xG do Sofascore e o que o xG diz sobre times e jogadores.

Usa o modelo de analises/xg/modelo.py com validação deixando uma temporada de fora: o xG de cada chute vem de um
modelo que não viu aquela temporada.

Saídas (dados.json): níveis do modelo, comparação com o Sofascore, calibração, coeficientes (para a calculadora da página),
tabela do xG por time e temporada, persistência de times e jogadores, e a lista de jogadores com a estimativa encolhida.

Uso: python analises/xg/analise.py [saida.json]
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import modelo as M  # noqa: E402

rng = np.random.default_rng(1921)
BOOT = 2000


def corr_ic(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    r = float(np.corrcoef(a, b)[0, 1])
    bs = []
    for _ in range(BOOT):
        i = rng.integers(0, len(a), len(a))
        if a[i].std() > 0 and b[i].std() > 0:
            bs.append(np.corrcoef(a[i], b[i])[0, 1])
    return dict(r=round(r, 3), ic90=[round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)], n=len(a))


def pontos_esperados(xh, xa):
    """Pontos esperados do mandante e do visitante, com gols de Poisson independentes a partir do xG do jogo."""
    g = np.arange(0, 12)
    f = np.array([math.factorial(i) for i in g], float)
    ph = np.exp(-xh) * xh ** g / f
    pa = np.exp(-xa) * xa ** g / f
    mat = np.outer(ph, pa)
    vit = np.tril(mat, -1).sum(); emp = np.trace(mat); der = np.triu(mat, 1).sum()
    t = vit + emp + der
    return (3 * vit + emp) / t, (3 * der + emp) / t


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"
    D = M.carregar()
    y = D["gol"]
    pen = D["sit"] == "penalty"
    print(f"{len(y)} chutes, {int(y.sum())} gols, {len(set(D['ev']))} jogos")

    # ------------------------------------------------ níveis do modelo (validação: temporada de fora)
    niveis = []
    base = np.zeros(len(y))
    for a in M.ANOS:
        t = D["ano"] == a
        base[t] = y[~t].mean()
    niveis.append(dict(nome="Só a taxa média de gol", log_loss=round(M.log_loss(base, y), 4), brier=round(M.brier(base, y), 4), auc=0.5))
    rotulos = {1: "+ distância ao gol", 2: "+ ângulo do gol", 3: "+ parte do corpo e situação de jogo", 4: "+ interações (cabeça, falta)"}
    xgs = {}
    for n in (1, 2, 3, 4):
        xgs[n] = M.xg_validado(D, n)
        niveis.append(dict(nome=rotulos[n], log_loss=round(M.log_loss(xgs[n], y), 4), brier=round(M.brier(xgs[n], y), 4),
                           auc=round(M.auc(xgs[n], y), 4)))
    xg = xgs[4]
    xg_s = D["xg_s"].astype(float)

    # ------------------------------------------------ comparação com o Sofascore (2022-2026, onde ele tem xG)
    tem = ~np.isnan(xg_s) & (D["ano"] >= 2022)
    comp = {}
    for nome, p in (("proprio", xg), ("sofascore", xg_s)):
        comp[nome] = dict(log_loss=round(M.log_loss(p[tem], y[tem]), 4), brier=round(M.brier(p[tem], y[tem]), 4),
                          auc=round(M.auc(p[tem], y[tem]), 4), soma=round(float(p[tem].sum()), 1))
    comp["referencia"] = dict(log_loss=round(M.log_loss(base[tem], y[tem]), 4))
    comp["gols"] = int(y[tem].sum()); comp["chutes"] = int(tem.sum())
    por_ano = []
    for a in range(2022, 2027):
        m = tem & (D["ano"] == a)
        por_ano.append(dict(ano=a, chutes=int(m.sum()), gols=int(y[m].sum()), proprio=round(float(xg[m].sum()), 1), sofascore=round(float(xg_s[m].sum()), 1),
                            ll_proprio=round(M.log_loss(xg[m], y[m]), 4), ll_sofascore=round(M.log_loss(xg_s[m], y[m]), 4)))
    comp["por_ano"] = por_ano
    # a soma do Sofascore passa dos gols: recalibra só para ver se o resto do desempenho dele muda
    esc = y[tem].sum() / xg_s[tem].sum()
    comp["sofascore_recalibrado"] = dict(log_loss=round(M.log_loss(np.clip(xg_s[tem] * esc, 0, 1), y[tem]), 4), fator=round(float(esc), 3))
    calib = dict(proprio=M.calibracao(xg[tem], y[tem]), sofascore=M.calibracao(xg_s[tem], y[tem]))

    # taxa por distância
    dist, _ = M.geometria(D["x"], D["y"])
    faixas = []
    for lo, hi in ((0, 6), (6, 9), (9, 12), (12, 16), (16, 20), (20, 25), (25, 30), (30, 99)):
        m = (dist >= lo) & (dist < hi) & ~pen
        faixas.append(dict(de=lo, ate=hi, chutes=int(m.sum()), gols=int(y[m].sum()), taxa=round(float(y[m].mean()), 4), previsto=round(float(xg[m].mean()), 4)))

    # exemplos de chute
    b, p_pen = M.modelo_completo(D)
    ex = [("Pênalti", 11.5 / 1.05 * 1.05, 50, "right-foot", "penalty"), ("Cabeçada na pequena área, de frente", 5 / 1.05, 50, "head", "assisted"),
          ("Chute de dentro da área, de frente, 8 m", 8 / 1.05, 50, "right-foot", "assisted"), ("Chute de dentro da área, 12 m", 12 / 1.05, 50, "right-foot", "assisted"),
          ("Chute de fora da área, 22 m", 22 / 1.05, 50, "right-foot", "assisted"), ("Cabeçada de escanteio, 9 m", 9 / 1.05, 50, "head", "corner"),
          ("Falta direta, 22 m", 22 / 1.05, 50, "right-foot", "free-kick"), ("Contra-ataque, 12 m", 12 / 1.05, 50, "right-foot", "fast-break"),
          ("Chute de ângulo fechado, 5 m da linha de fundo", 5 / 1.05, 50 + 14 / 0.68 * 1.0, "right-foot", "assisted")]
    exemplos = [dict(rotulo=r, xg=round(M.prever_chute(b, p_pen, x, yy, pa, si), 3)) for r, x, yy, pa, si in ex]

    # ------------------------------------------------ jogo a jogo e times
    jogos = {}
    d = json.loads(M.ARQ.read_text(encoding="utf-8"))
    for a in M.ANOS:
        for j in d[str(a)]["jogos"]:
            jogos[j[0]] = dict(ano=a, ts=j[1], h=M.NOME_CURTO.get(j[2], j[2]), a=M.NOME_CURTO.get(j[3], j[3]), gh=j[4], ga=j[5])
    for ev, j in jogos.items():
        j["xh"] = j["xa"] = 0.0
    for ev, t, c, p in zip(D["ev"], D["time"], D["casa"], xg):
        jogos[int(ev)]["xh" if c == 1 else "xa"] += float(p)

    T = defaultdict(lambda: dict(j=0, pts=0, gf=0, ga=0, xgf=0.0, xga=0.0, xpts=0.0, ch=0, chs=0, jogos=[]))
    for ev, j in jogos.items():
        ph, pa = pontos_esperados(j["xh"], j["xa"])
        for lado, nome, gf, ga, xf, xa_, pt_x in (("h", j["h"], j["gh"], j["ga"], j["xh"], j["xa"], ph), ("a", j["a"], j["ga"], j["gh"], j["xa"], j["xh"], pa)):
            t = T[(j["ano"], nome)]
            t["j"] += 1; t["gf"] += gf; t["ga"] += ga; t["xgf"] += xf; t["xga"] += xa_; t["xpts"] += pt_x
            t["pts"] += 3 if gf > ga else (1 if gf == ga else 0)
            t["jogos"].append((j["ts"], gf - ga, xf - xa_))
    times = []
    for (a, nome), t in T.items():
        times.append(dict(ano=a, time=nome, jogos=t["j"], pts=t["pts"], xpts=round(t["xpts"], 1), gf=t["gf"], xgf=round(t["xgf"], 1),
                          ga=t["ga"], xga=round(t["xga"], 1)))
    for a in M.ANOS:
        L = [r for r in times if r["ano"] == a]
        for i, r in enumerate(sorted(L, key=lambda r: -r["pts"]), 1):
            r["pos"] = i
        for i, r in enumerate(sorted(L, key=lambda r: -r["xpts"]), 1):
            r["xpos"] = i

    # persistência dos times entre temporadas e previsão do 2º turno
    pares = defaultdict(list)
    for r in times:
        prox = next((x for x in times if x["time"] == r["time"] and x["ano"] == r["ano"] + 1), None)
        if prox:
            pares["finalizacao"].append((r["gf"] - r["xgf"], prox["gf"] - prox["xgf"], r["jogos"], prox["jogos"]))
            pares["defesa"].append((r["ga"] - r["xga"], prox["ga"] - prox["xga"], r["jogos"], prox["jogos"]))
            pares["criacao"].append((r["xgf"] / r["jogos"], prox["xgf"] / prox["jogos"], 1, 1))
            pares["cedido"].append((r["xga"] / r["jogos"], prox["xga"] / prox["jogos"], 1, 1))
    persist = {}
    for k, v in pares.items():
        a_ = [x[0] / x[2] if k in ("finalizacao", "defesa") else x[0] for x in v]
        b_ = [x[1] / x[3] if k in ("finalizacao", "defesa") else x[1] for x in v]
        persist[k] = corr_ic(a_, b_)
    meia = []
    for (a, nome), t in T.items():
        g = sorted(t["jogos"])
        if len(g) < 30:
            continue
        h = len(g) // 2
        meia.append((np.mean([x[1] for x in g[:h]]), np.mean([x[2] for x in g[:h]]), np.mean([x[1] for x in g[h:]])))
    meia = np.array(meia)
    turno = dict(saldo_gols_1o_turno=corr_ic(meia[:, 0], meia[:, 2]), saldo_xg_1o_turno=corr_ic(meia[:, 1], meia[:, 2]))

    # ------------------------------------------------ jogadores
    P = defaultdict(lambda: dict(n=0, g=0, x=0.0, v=0.0, pen_n=0, pen_g=0, nome="", times=defaultdict(int)))
    for i in range(len(y)):
        k = (int(D["pid"][i]), int(D["ano"][i]))
        r = P[k]
        r["nome"] = D["nome"][i]; r["times"][D["time"][i]] += 1
        if pen[i]:
            r["pen_n"] += 1; r["pen_g"] += int(y[i])
        else:
            r["n"] += 1; r["g"] += int(y[i]); r["x"] += float(xg[i]); r["v"] += float(xg[i] * (1 - xg[i]))
    MIN = 30
    ok = [r for r in P.values() if r["n"] >= MIN]
    rate = np.array([(r["g"] - r["x"]) / r["n"] for r in ok]); ruido = np.array([r["v"] / r["n"] ** 2 for r in ok]); w = np.array([r["n"] for r in ok], float)
    media_r = float(np.average(rate, weights=w))
    var_obs = float(np.average((rate - media_r) ** 2, weights=w))
    var_ruido = float(np.average(ruido, weights=w))
    tau2 = max(0.0, var_obs - var_ruido)
    pares_j = []
    for (pid, a), r in P.items():
        s = P.get((pid, a + 1))
        if r["n"] >= MIN and s and s["n"] >= MIN:
            pares_j.append((r, s))
    r1 = np.array([(r["g"] - r["x"]) / r["n"] for r, s in pares_j]); r2 = np.array([(s["g"] - s["x"]) / s["n"] for r, s in pares_j])
    n2 = np.array([s["n"] for r, s in pares_j], float)
    fator = np.array([tau2 / (tau2 + r["v"] / r["n"] ** 2) if tau2 > 0 else 0.0 for r, s in pares_j])
    mse = lambda p: float(np.average((r2 - p) ** 2, weights=n2))
    jog_persist = dict(
        jogadores_pares=len(pares_j), minimo_chutes=MIN,
        correlacao=corr_ic(r1, r2),
        sd_observado=round(math.sqrt(var_obs), 4), sd_so_sorte=round(math.sqrt(var_ruido), 4), sd_habilidade=round(math.sqrt(tau2), 4),
        fator_medio=round(float(fator.mean()), 3),
        erro_quadratico=dict(zero=round(mse(np.zeros_like(r2)), 5), bruto=round(mse(r1), 5), encolhido=round(mse(fator * (r1 - media_r) + media_r), 5)),
        inclinacao=round(float(np.polyfit(r1, r2, 1)[0]), 3))

    jogadores = []
    for (pid, a), r in P.items():
        if r["n"] < 15:
            continue
        rt = (r["g"] - r["x"]) / r["n"]
        f = tau2 / (tau2 + r["v"] / r["n"] ** 2) if tau2 > 0 else 0.0
        jogadores.append(dict(ano=a, jogador=r["nome"], time=max(r["times"], key=r["times"].get), chutes=r["n"], gols=r["g"], xg=round(r["x"], 1),
                              penaltis=r["pen_n"], gols_penalti=r["pen_g"], dif=round(r["g"] - r["x"], 1),
                              habilidade=round(float(f * (rt - media_r) + media_r), 4)))

    # ------------------------------------------------ saída
    coef = [dict(nome=n, valor=round(float(v), 4)) for n, v in zip(M.NOMES_VARIAVEIS, b)]
    dados = dict(atualizado=date.today().isoformat(), chutes=int(len(y)), gols=int(y.sum()), jogos=len(jogos), anos=M.ANOS,
                 niveis=niveis, comparacao=comp, calibracao=calib, faixas_distancia=faixas, exemplos=exemplos,
                 coeficientes=coef, p_penalti=round(p_pen, 4), situacoes=M.SITUACOES,
                 times=sorted(times, key=lambda r: (-r["ano"], r["pos"])), persistencia_times=persist, previsao_turno=turno,
                 persistencia_jogadores=jog_persist, jogadores=jogadores)
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for n in niveis:
        print(n)
    print("Comparação:", {k: v for k, v in comp.items() if k != "por_ano"})
    print("Por ano:", por_ano)
    print("Faixas:", faixas)
    print("Exemplos:", exemplos)
    print("Persistência times:", persist)
    print("Previsão do 2º turno:", turno)
    print("Jogadores:", jog_persist)
    L = sorted((j for j in jogadores if j["ano"] == 2026 and j["chutes"] >= 40), key=lambda j: -j["dif"])
    print("2026 acima do esperado:", [(j["jogador"], j["chutes"], j["gols"], j["xg"], j["habilidade"]) for j in L[:6]])
    print("2026 abaixo do esperado:", [(j["jogador"], j["chutes"], j["gols"], j["xg"], j["habilidade"]) for j in L[-6:]])
    T26 = sorted((r for r in times if r["ano"] == 2026), key=lambda r: r["pos"])
    print("2026:", [(r["time"], r["pos"], r["xpos"], r["pts"], r["xpts"]) for r in T26])
    print(f"-> {saida} {saida.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
