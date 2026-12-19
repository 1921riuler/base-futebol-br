"""Cartões: custo-do-ponto, quanto-rende, chances-brasileirao."""
from todos import *  # noqa
from lote_a import f2


def custo():
    s = "custo-do-ponto"; D = J(s); T = 3; F = "Fonte: Sports Value (finanças) e classificações, 2020-2025"; fin = D["financeiro_2023_2025"]; sv = D["saf_vs_associativo"]
    fig, ax = novo(s, 1, T, "SAF gasta mais do\nque arrecada", "Custo com futebol dividido pela receita, média de 2023 a 2025", F)
    it = [("Clube associativo", fin["associativo"]["custo_receita"], ACC), ("Clube-empresa", fin["empresa"]["custo_receita"], ACC), ("SAF", fin["SAF"]["custo_receita"], HOT)]
    barras(ax, it, 470, passo=150, x_barra=420, larg=520, vmax=1.1, fmt=lambda v: f"{v*100:.0f}%", tam=30)
    nota(ax, f"As {fin['SAF']['clubes']} SAFs gastaram {fin['SAF']['custo_receita']*100:.0f}% do que receberam e fecharam o período no vermelho (margem de {fin['SAF']['margem']*100:.0f}%).".replace(".", ","), 960, 22)
    fim(fig, s, "1_custo_receita.png")

    fig, ax = novo(s, 2, T, "SAF compra mais\npontos? Não dá para dizer", "Pontos por temporada a mais ou a menos do que o gasto previa, SAF contra associativo", F)
    numero_capa(ax, f"{sv['diferenca']:+.1f}".replace(".", ","), f"ponto por temporada de diferença a favor da SAF\n(faixa de 90%: {sv['ic90'][0]:.1f} a +{sv['ic90'][1]:.1f})".replace(".", ","), 470, tam=170, y_leg=690, cor=WARN)
    nota(ax, "A faixa cruza o zero com folga: com 18 temporadas de SAF e 72 de clubes associativos, não há diferença que a sorte não explique.", 930, 22)
    fim(fig, s, "2_saf_pontos.png")

    r = [x for x in D["ranking"] if x["temporadas"] >= 3]
    r = sorted(r, key=lambda x: -x["residuo_medio"])
    it = [(f"{x['nome']}{' (SAF)' if x['natureza']=='SAF' else ''}", x["residuo_medio"], ACC) for x in r[:5]] + [(f"{x['nome']}{' (SAF)' if x['natureza']=='SAF' else ''}", x["residuo_medio"], HOT) for x in r[-5:]]
    fig, ax = novo(s, 3, T, "Quem rende mais pontos\ndo que o gasto prevê", "Pontos por temporada acima ou abaixo do esperado pelo gasto, média 2020-2025", F)
    ranking(ax, it, 440, 68, 44, x_barra=420, larg=520, vmax=10, zero=True, tam=21, fmt=lambda v: f"{v:+.1f}".replace(".", ","))
    rodape_nota(ax, "Clubes com 3 ou mais temporadas na Série A, média de 2020 a 2025.", 1170)
    fim(fig, s, "3_ranking.png")
    legenda(s, "As SAFs da Série A gastaram 94% do que receberam em 2023-2025 (clubes associativos: 74%) e fecharam no vermelho. Ainda assim, não dá para dizer que SAF compra mais pontos por real: a diferença estimada é de +1,6 ponto por temporada, com faixa de -4,6 a +6,9. Quem mais rende acima do gasto: Palmeiras, Fortaleza, Flamengo. #futebol #financas #dados #brasileirao")


def quanto():
    s = "quanto-rende"; D = J(s); T = 2; F = "Fonte: API-Football, notas de jogadores que mudaram de liga"
    ef = sorted([(k, v["efeito"], v["rede"]) for k, v in D["efeitos"].items() if k != "Brasil - Série A" and v["rede"] >= 100 and v["efeito"] > 0], key=lambda x: -x[1])[:9]
    fig, ax = novo(s, 1, T, "A nota de quem chega\nde outra liga cai", "Nota perdida por um jogador ao chegar na Série A, por liga de origem", F)
    barras(ax, [(k.replace("Brasil - ", ""), v, ACC if i == 0 else "#3a4a43") for i, (k, v, _) in enumerate(ef)], 420, passo=92, x_barra=440, larg=470, vmax=0.4, fmt=lambda v: f"−{v:.2f}".replace(".", ","), tam=23)
    rodape_nota(ax, "Comparação do mesmo jogador em ligas diferentes. Nota da API: 0,1 de queda é pequeno, 0,3 já é sensível.", 1170)
    fim(fig, s, "1_ligas.png")
    v = D["validacao_nota"]
    fig, ax = novo(s, 2, T, "O fator funciona", "Erro médio ao prever a nota dos reforços de 2026 (menor é melhor)", F)
    barras(ax, [("Com o fator da liga", v["erro_medio_modelo"], ACC), ("Sem fator (ingênuo)", v["erro_medio_ingenuo"], "#3a4a43")], 500, passo=150, x_barra=470, larg=470, vmax=0.3, fmt=lambda x: f"{x:.2f}".replace(".", ","), tam=24)
    nota(ax, f"Em {v['jogadores']} reforços da Série A 2026, o erro cai de {v['erro_medio_ingenuo']:.2f} para {v['erro_medio_modelo']:.2f} (−23%). O modelo ainda tende a prever um pouco alto.".replace(".", ","), 900, 21)
    fim(fig, s, "2_validacao.png")
    legenda(s, "Quanto rende quem chega de outra liga? Comparando o mesmo jogador em ligas diferentes, a nota dele cai ao chegar na Série A, e o tamanho da queda depende da origem. Testado em 71 reforços de 2026, o ajuste por liga reduz o erro de previsão em cerca de 23%. #futebol #dados #mercadodabola #brasileirao")


def chances():
    s = "chances-brasileirao"; D = J(s); T = 2; F = "Fonte: API-Football e modelo próprio, 10.000 simulações"
    tm = {t["id"]: t["nome"] for t in D["temporadas"]["2026"]["times"]}
    sem = D["temporadas"]["2026"]["semanas"]
    ids = [127, 121, 135, 124]
    cores = {127: HOT, 121: ACC, 135: WARN, 124: "#8aa6ff"}
    fig, ax = novo(s, 1, T, "A corrida pelo título\nde 2026, semana a semana", "Chance de título calculada após cada rodada", F)
    x0, y0, w, h = 120, 440, 840, 560
    X = lambda i: x0 + i / (len(sem) - 1) * w; Y = lambda v: y0 + h - v * h
    for v in (0, .25, .5, .75, 1):
        ax.plot([x0, x0 + w], [Y(v)] * 2, color=LINE, lw=1.5); ax.text(x0 - 12, Y(v), f"{v*100:.0f}%", fontproperties=TXT, fontsize=16, color=MUTED, ha="right", va="center")
    for tid in ids:
        ys = [next(l for l in sm["linhas"] if l[0] == tid)[4] for sm in sem]
        ax.plot([X(i) for i in range(len(sem))], [Y(v) for v in ys], color=cores[tid], lw=5)
    lx = x0
    for tid in ids:
        ax.add_patch(plt.Circle((lx, 405), 9, color=cores[tid])); ax.text(lx + 18, 405, tm[tid], fontproperties=NEG, fontsize=19, color=cores[tid], va="center"); lx += 230
    ax.text(x0, y0 + h + 32, "início", fontproperties=TXT, fontsize=16, color=MUTED); ax.text(x0 + w, y0 + h + 32, "fim", fontproperties=TXT, fontsize=16, color=MUTED, ha="right")
    fim(fig, s, "1_corrida.png")
    cal = D["calibracao"]["titulo"]["faixas"]
    fig, ax = novo(s, 2, T, "Quando o modelo diz X%,\nacontece X%?", "Chance prevista de título contra o que aconteceu, 2021-2026", F)
    x0, y0, w, h = 140, 440, 800, 580
    X = lambda v: x0 + v * w; Y = lambda v: y0 + h - v * h
    for v in (0, .25, .5, .75, 1):
        ax.plot([x0, x0 + w], [Y(v)] * 2, color=LINE, lw=1.5); ax.plot([X(v)] * 2, [y0, y0 + h], color=LINE, lw=1.5)
        ax.text(x0 - 12, Y(v), f"{v*100:.0f}%", fontproperties=TXT, fontsize=16, color=MUTED, ha="right", va="center"); ax.text(X(v), y0 + h + 28, f"{v*100:.0f}%", fontproperties=TXT, fontsize=16, color=MUTED, ha="center")
    ax.plot([X(0), X(1)], [Y(0), Y(1)], color=MUTED, lw=3, ls="--")
    for f in cal:
        ax.add_patch(plt.Circle((X(f["previsto"]), Y(f["observado"])), 12 + min(f["n"], 800) / 80, color=ACC, alpha=.85))
    ax.text(x0 + w / 2, y0 + h + 62, "chance prevista", fontproperties=TXT, fontsize=17, color=MUTED, ha="center")
    ax.text(70, 405, "aconteceu", fontproperties=TXT, fontsize=17, color=MUTED, va="center")
    nota(ax, "Pontos perto da linha tracejada: as probabilidades batem com a frequência real.", 1135, 20)
    fim(fig, s, "2_calibracao.png")
    legenda(s, "Chances do Brasileirão: simulo 10 mil vezes o resto do campeonato depois de cada rodada para estimar título, G4 e rebaixamento. Em 2026 o Flamengo terminou campeão com 82 pontos, à frente de Palmeiras (75) e Cruzeiro (72). A calibração das probabilidades, testada em seis temporadas, fica perto da linha ideal. #futebol #dados #brasileirao")


for k, f in (("custo-do-ponto", custo), ("quanto-rende", quanto), ("chances-brasileirao", chances)):
    REG[k] = f

if __name__ == "__main__":
    import todos
    for a in (sys.argv[1:] or ["custo-do-ponto", "quanto-rende", "chances-brasileirao"]):
        REG[a](); print("ok", a)
    todos.gravar_legendas()
