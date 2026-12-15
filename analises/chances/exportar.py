"""Gera o dados.json da página "Chances do Brasileirão".

Para cada temporada (2021 em diante) e cada semana, simula o que faltava usando só os jogos
anteriores àquela data, com os parâmetros escolhidos por avaliar.py (avaliacao.json).

Calibração: das vezes em que o modelo deu X% de chance de título, G4 ou Z4, em quantas o time de
fato terminou ali? A incerteza da força dos times (ver modelo.simular) é escolhida aqui, pelo
menor Brier em 2021-2024, e conferida em 2025-2026.

Uso: python analises/chances/exportar.py [arquivo_saida]   (padrão: analises/chances/dados.json)
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelo import Parametros, carregar, para_data, semanas, simular  # noqa: E402

AQUI = Path(__file__).resolve().parent
N_SIM = 10_000
N_SIM_AJUSTE = 2_000
INCERTEZAS = [0.0, 0.1, 0.15, 0.2, 0.25, 0.3]
TREINO = [2021, 2022, 2023, 2024]
VALIDACAO = [2025, 2026]
ZONAS = ("titulo", "g4", "z4")
FAIXAS = [0, 0.02, 0.1, 0.25, 0.5, 0.75, 0.9, 0.98, 1.0001]


def calibracao(pares):
    """pares: lista de (probabilidade, aconteceu). Agrupa por faixa de probabilidade."""
    p = np.array([x for x, _ in pares])
    y = np.array([z for _, z in pares], dtype=float)
    out = []
    for lo, hi in zip(FAIXAS[:-1], FAIXAS[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append(dict(faixa=[lo, min(hi, 1.0)], n=int(m.sum()),
                            previsto=round(float(p[m].mean()), 3), observado=round(float(y[m].mean()), 3)))
    return dict(faixas=out, brier=round(float(((p - y) ** 2).mean()), 4))


def brier_total(pares_por_temp, temporadas):
    tot = 0.0
    for z in ZONAS:
        pr = [x for t in temporadas for x in pares_por_temp[t][z]]
        tot += float(np.mean([(p - y) ** 2 for p, y in pr]))
    return tot


def rodar(jogos, nomes, p, incerteza, n_sim, temporadas, rng, guardar=False):
    """Simula as semanas das temporadas. Devolve (dados por temporada, pares de calibração por temporada)."""
    saida, pares = {}, {}
    for temp in temporadas:
        cortes = semanas(jogos, temp)
        final = simular(jogos, temp, cortes[-1], p, 1, rng)
        ordem_final = sorted(final, key=lambda t: final[t]["pos_media"])
        pos_final = {t: i + 1 for i, t in enumerate(ordem_final)}
        n_times = len(final)
        lista, pares[temp] = [], {z: [] for z in ZONAS}
        for corte in cortes:
            r = simular(jogos, temp, corte, p, n_sim, rng, incerteza)
            jogados = sum(v["jogos"] for v in r.values()) // 2
            if guardar:
                linhas = [[int(t), v["pontos"], v["jogos"], v["saldo"], round(v["titulo"], 4), round(v["g4"], 4),
                           round(v["g6"], 4), round(v["z4"], 4), round(v["pts_esperados"], 1), round(v["pos_media"], 2)]
                          for t, v in r.items()]
                lista.append(dict(data=para_data(corte), jogos=jogados, linhas=linhas))
            if jogados < n_times * (n_times - 1):  # só semanas com jogos por fazer entram na calibração
                for t, v in r.items():
                    pares[temp]["titulo"].append((v["titulo"], pos_final[t] == 1))
                    pares[temp]["g4"].append((v["g4"], pos_final[t] <= 4))
                    pares[temp]["z4"].append((v["z4"], pos_final[t] > n_times - 4))
        if guardar:
            saida[str(temp)] = dict(
                times=[dict(id=int(t), nome=nomes.get(t, str(t))) for t in sorted(final, key=lambda t: nomes.get(t, ""))],
                final=[dict(id=int(t), pos=pos_final[t], pontos=final[t]["pontos"]) for t in ordem_final],
                semanas=lista,
            )
    return saida, pares


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "dados.json"
    avaliacao = json.loads((AQUI / "avaliacao.json").read_text(encoding="utf-8"))
    p = Parametros(**avaliacao["parametros"])
    jogos, nomes = carregar()

    print("Escolhendo a incerteza (Brier somado de título, G4 e Z4):", flush=True)
    escolha = []
    for inc in INCERTEZAS:
        _, pares = rodar(jogos, nomes, p, inc, N_SIM_AJUSTE, TREINO + VALIDACAO, np.random.default_rng(7))
        bt, bv = brier_total(pares, TREINO), brier_total(pares, VALIDACAO)
        escolha.append((bt, inc, bv))
        print(f"  incerteza {inc:.2f}: treino {bt:.4f} | validação {bv:.4f}", flush=True)
    incerteza = min(escolha)[1]
    print(f"Escolhida: {incerteza}", flush=True)

    temps = sorted(t for t in set(jogos.temporada.tolist()) if t >= 2021)
    temporadas, pares = rodar(jogos, nomes, p, incerteza, N_SIM, temps, np.random.default_rng(1921), guardar=True)
    for t in temps:
        print(f"{t}: {len(temporadas[str(t)]['semanas'])} semanas | campeão {temporadas[str(t)]['times'] and nomes.get(temporadas[str(t)]['final'][0]['id'])}")

    todos = {z: [x for t in temps for x in pares[t][z]] for z in ZONAS}
    dados = dict(
        gerado_em=date.today().isoformat(),
        colunas=["id", "pontos", "jogos", "saldo", "titulo", "g4", "g6", "z4", "pts_esperados", "pos_media"],
        n_simulacoes=N_SIM,
        parametros=dict(avaliacao["parametros"], incerteza=incerteza),
        avaliacao_jogos=dict(treino=avaliacao["treino"], validacao=avaliacao["validacao"]),
        escolha_incerteza=[dict(incerteza=i, brier_treino=round(bt, 4), brier_validacao=round(bv, 4))
                           for bt, i, bv in escolha],
        calibracao={z: calibracao(v) for z, v in todos.items()},
        temporadas=temporadas,
    )
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{saida} ({saida.stat().st_size / 1e3:.0f} KB)")
    for z, v in dados["calibracao"].items():
        print(z, "brier", v["brier"])
        for f in v["faixas"]:
            print(f"  {f['faixa'][0]:.2f}-{f['faixa'][1]:.2f} n={f['n']:4d} previsto={f['previsto']:.3f} observado={f['observado']:.3f}")


if __name__ == "__main__":
    main()
