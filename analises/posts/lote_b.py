"""Cartões: retorno-contratacoes, quem-revela-quem-vende, forca-de-clubes, convocaveis-2030, jovens-promessas, mando-de-campo, troca-de-tecnico, fim-de-jogo."""
from todos import *  # noqa
from lote_a import f2


def retorno():
    s = "retorno-contratacoes"; D = J(s); T = 3; F = "Fonte: Transfermarkt e API-Football, Série A 2022-2026"; R = D["resumo"]
    fig, ax = novo(s, 1, T, "Só 1 em cada 6 reforços\nvira titular acima da média", f"{R['avaliaveis']} contratações da Série A, 2022 a 2026", F)
    numero_capa(ax, f"{R['acerto']*100:.0f}%", "dos reforços viraram titulares com nota\nacima da média da liga", 440, tam=190, y_leg=730)
    nota(ax, f"{R['titular']*100:.0f}% dos contratados chegam a titular. Entre os que custaram dinheiro, o acerto sobe para {R['acerto_pagas']*100:.0f}%.", 930, 22)
    fim(fig, s, "1_acerto.png")

    pp = D["por_preco"]; ordem = ["Sem custo", "Até 1 mi", "1 a 3 mi", "3 a 7 mi", "7 mi ou mais"]
    fig, ax = novo(s, 2, T, "Pagar mais ajuda,\nmas só lá em cima", "Reforços titulares com nota acima da média, por faixa de preço", F)
    barras(ax, [(k + (f"\n({pp[k]['n']})"), pp[k]["acerto"], ACC if k == "7 mi ou mais" else "#3a4a43") for k in ordem], 430, passo=140, x_barra=380, larg=560, vmax=0.45, fmt=lambda v: f"{v*100:.0f}%", tam=28)
    nota(ax, "Abaixo de 7 milhões de euros, o acerto fica em torno de 15%, o mesmo de quem chega de graça.", 1130, 20)
    fim(fig, s, "2_preco.png")

    pi = D["por_idade"]
    fig, ax = novo(s, 3, T, "Jovem contratado\nacerta bem menos", "Reforços titulares com nota acima da média, por idade", F)
    barras(ax, [(k + f"\n({pi[k]['n']})", pi[k]["acerto"], HOT if k == "Até 22" else ACC) for k in ["Até 22", "23 a 26", "27 a 29", "30 ou mais"]], 450, passo=150, x_barra=380, larg=560, vmax=0.3, fmt=lambda v: f"{v*100:.0f}%", tam=28)
    nota(ax, "Contratar promessa é apostar: só 7% dos até 22 anos viraram titulares acima da média.", 1110, 21)
    fim(fig, s, "3_idade.png")
    legenda(s, f"Só 1 em cada 6 contratações da Série A (2022-2026) vira titular com nota acima da média: {R['acerto']*100:.0f}% de {R['avaliaveis']}. Pagar mais ajuda só na faixa alta (7 milhões ou mais: 38% de acerto; abaixo disso, ~15%, igual a quem chega de graça). Jovens até 22 anos acertam só 7%; acima de 30, 23%. #futebol #dados #mercadodabola #brasileirao")


def vendas():
    s = "quem-revela-quem-vende"; D = J(s); T = 3; F = "Fonte: Transfermarkt, vendas da Série A 2015-2026"; R = D["resumo"]
    fig, ax = novo(s, 1, T, "A Série A vendeu\n€ 3,2 bi em jogadores", f"{R['vendas']} vendas de 2015 a 2026; {R['exterior']} foram para o exterior", F)
    numero_capa(ax, f"{R['receita_exterior_mi']/1000:.1f}".replace(".", ",") + " bi", "em euros, só nas vendas para fora do país\n(idade mediana do jogador: 22 anos)", 440, tam=170, y_leg=650)
    nota(ax, f"{R['cinco_grandes']*100:.0f}% do que foi para fora veio das cinco grandes ligas da Europa.", 880, 22)
    nota(ax, f"{R['crias_receita']*100:.0f}% da receita vem de jogadores revelados pelo próprio clube.", 960, 22, MUTED)
    fim(fig, s, "1_capa.png")

    reg = sorted(D["por_regiao"].items(), key=lambda kv: -kv[1]["receita_mi"])[:7]
    fig, ax = novo(s, 2, T, "Para onde vai o\ndinheiro", "Receita de vendas ao exterior por destino, em milhões de euros", F)
    barras(ax, [(k, v["receita_mi"], ACC if i == 0 else "#3a4a43") for i, (k, v) in enumerate(reg)], 400, passo=95, x_barra=440, larg=470, vmax=1500, fmt=lambda v: f"{v:,.0f}".replace(",", "."), tam=24)
    fim(fig, s, "2_destinos.png")

    cl = sorted(D["clubes"], key=lambda c: -c["receita_mi"])[:8]
    fig, ax = novo(s, 3, T, "Quem mais vende", "Receita de vendas de jogadores, 2015-2026, em milhões de euros", F)
    barras(ax, [(c["time"], c["receita_mi"], ACC if i < 3 else "#3a4a43") for i, c in enumerate(cl)], 400, passo=88, x_barra=350, larg=540, vmax=450, fmt=lambda v: f"{v:,.0f}".replace(",", "."), tam=24)
    rodape_nota(ax, "Palmeiras lidera, com vendas como as de Endrick e Estêvão.", 1170)
    fim(fig, s, "3_clubes.png")
    legenda(s, f"A Série A vendeu {R['vendas']} jogadores entre 2015 e 2026 por cerca de € 3,2 bi, e € 2,7 bi foi para o exterior. Mais da metade (54%) do que foi para fora veio das cinco grandes ligas europeias. Palmeiras (€ 447 mi), Flamengo (€ 351 mi) e Santos (€ 268 mi) lideram. #futebol #dados #mercadodabola #brasileirao")


def forca():
    s = "forca-de-clubes"; D = J(s); T = 3; F = "Fonte: API-Football, 28 mil jogos de 27 ligas"
    L = D["ligas"][:10]
    fig, ax = novo(s, 1, T, "O Brasileirão é a\n5ª liga mais forte\ndo mundo", "Nota de força de cada liga (0 = Série A), com base em jogos entre ligas", F)
    ranking(ax, [((l["liga"] if l["liga"].startswith("Serie") else l["liga"].split(" (")[0]) + (" (Brasil)" if l["liga"] == "Série A" else ""), l["forca"], WARN if l["liga"] == "Série A" else "#3a4a43") for l in L], 470, 62, 40, x_barra=440, larg=500, vmax=0.9, zero=True, tam=19, fmt=lambda v: f"{v:+.2f}".replace(".", ","))
    nota(ax, "A Premier League está bem à frente; La Liga, Bundesliga e Serie A (Itália) ficam logo acima da Série A.", 1110, 20)
    fim(fig, s, "1_ligas.png")

    br = [c for c in D["clubes"] if c["pais"] == "Brasil"][:6]
    fig, ax = novo(s, 2, T, "Os melhores clubes\nbrasileiros no ranking\nmundial", "Posição entre 499 clubes de 27 ligas", F)
    barras(ax, [(f"{c['time']} ({c['posicao']}º)", 100 - c["posicao"], ACC if i == 0 else "#3a4a43") for i, c in enumerate(br)], 480, passo=100, x_barra=470, larg=470, vmax=100, fmt=lambda v: f"{100-v:.0f}º", tam=24)
    nota(ax, "Flamengo é o 18º do mundo; Palmeiras, 31º.", 1130, 21)
    fim(fig, s, "2_clubes.png")
    legenda(s, "Com base em 28 mil jogos de 27 ligas (e as copas que ligam uma à outra), a Série A é a 5ª liga mais forte do mundo, atrás de Premier League, La Liga, Bundesliga e Serie A italiana. Melhores clubes brasileiros no ranking mundial: Flamengo (18º), Palmeiras (31º) e Cruzeiro (44º). #futebol #dados #brasileirao")


def convocaveis():
    s = "convocaveis-2030"; D = J(s); T = 2; F = "Fonte: API-Football, 29 ligas, temporadas 2025-2026"; E = D["elite"]
    fig, ax = novo(s, 1, T, "Quase metade dos\nconvocáveis para 2030\njoga fora do Brasil", f"Os {E['n']} melhores: 10 goleiros e 25 de cada posição de linha", F)
    numero_capa(ax, f"{E['fora_do_brasil']*100:.0f}%", f"dos {E['n']} jogam no exterior; os outros 53% estão na Série A e na Série B", 450, tam=190, y_leg=740)
    fim(fig, s, "1_capa.png")
    fig, ax = novo(s, 2, T, "Onde jogam os melhores\nbrasileiros", f"Os {E['n']} melhores, por liga", F)
    barras(ax, [(l.split(" (")[0], n_, ACC if i == 0 else "#3a4a43") for i, (l, n_) in enumerate(E["por_liga"][:9])], 420, passo=82, x_barra=470, larg=470, vmax=40, fmt=lambda v: f"{v:.0f}", tam=24)
    rodape_nota(ax, "A Série A segue como o maior celeiro; a Premier League é a liga estrangeira com mais brasileiros no topo.", 1170)
    fim(fig, s, "2_ligas.png")
    legenda(s, "Monitor de convocáveis para a Copa de 2030: dos 85 melhores brasileiros (10 goleiros e 25 de cada posição, até 34 anos em 2030), 47% jogam fora do Brasil. A Série A segue como o maior celeiro (37), seguida pela Premier League (9) e pela Série B (8). #futebol #selecaobrasileira #copa2030 #dados")


def promessas():
    s = "jovens-promessas"; D = J(s); T = 2; F = "Fonte: API-Football, Série A e Série B 2025-2026"; ra = D["radar_anterior"]; t20, rs = ra["resumo_top20"], ra["resumo_resto"]
    n20, nr = sum(t20.values()), sum(rs.values())
    fig, ax = novo(s, 1, T, "O radar de jovens\nacertou", f"Os 20 sub-21 de {ra['temporada']} com maior chance de virar titular: o que aconteceu em 2026", F)
    numero_capa(ax, f"{t20['titular A']/n20*100:.0f}%", f"dos 20 apontados viraram titulares da Série A\ncontra {rs['titular A']/nr*100:.0f}% dos demais jovens do radar", 450, tam=190, y_leg=740)
    fim(fig, s, "1_capa.png")
    fig, ax = novo(s, 2, T, "Onde estão os jovens\num ano depois", "Situação em 2026 dos sub-21 de 2025, em % de cada grupo", F)
    ks = ["titular A", "reserva A", "Série B", "exterior", "fora da base"]
    nomes = {"titular A": "Titular da Série A", "reserva A": "Reserva na Série A", "Série B": "Série B", "exterior": "Exterior", "fora da base": "Fora da base"}
    for i, k in enumerate(ks):
        y = 440 + i * 140
        ax.text(70, y + 40, nomes[k], fontproperties=NEG, fontsize=22, color=FG, va="center")
        ax.add_patch(plt.Rectangle((400, y), 540 * t20[k] / n20 / 0.5, 44, color=ACC)); ax.text(405 + 540 * t20[k] / n20 / 0.5, y + 22, f"{t20[k]/n20*100:.0f}%", fontproperties=NEG, fontsize=20, color=FG, va="center")
        ax.add_patch(plt.Rectangle((400, y + 52), 540 * rs[k] / nr / 0.5, 36, color="#3a4a43")); ax.text(405 + 540 * rs[k] / nr / 0.5, y + 70, f"{rs[k]/nr*100:.0f}%", fontproperties=TXT, fontsize=17, color=MUTED, va="center")
    ax.add_patch(plt.Rectangle((70, 1190), 20, 20, color=ACC)); ax.text(100, 1200, "20 apontados pelo radar", fontproperties=TXT, fontsize=17, color=FG, va="center")
    ax.add_patch(plt.Rectangle((360, 1190), 20, 20, color="#3a4a43")); ax.text(390, 1200, "demais jovens", fontproperties=TXT, fontsize=17, color=FG, va="center")
    fim(fig, s, "2_destino.png")
    legenda(s, f"O radar de jovens promessas funcionou: dos 20 sub-21 de 2025 que o modelo apontou como mais prováveis de virar titulares, 40% viraram titulares da Série A em 2026, contra 16% dos demais jovens do radar. #futebol #basedofutebol #dados #brasileirao")


def mando():
    s = "mando-de-campo"; D = J(s); T = 2; F = "Fonte: Transfermarkt e API-Football, Série A 2020-2026"
    L = D["liga"]; dif = {a: v["ppg_casa"] - v["ppg_fora"] for a, v in L.items()}
    fig, ax = novo(s, 1, T, "Jogar em casa vale\ncerca de 0,6 ponto\npor jogo", "Pontos por jogo do mandante menos os do visitante", F)
    barras(ax, [(a + (" (sem público)" if L[a]["publico"] == "sem público" else ""), dif[a], WARN if L[a]["publico"] == "sem público" else ACC) for a in L], 470, passo=96, x_barra=420, larg=520, vmax=1, fmt=lambda v: f"+{v:.2f}".replace(".", ","), tam=24)
    nota(ax, "Em 2020, sem torcida nos estádios, a vantagem foi de +0,55, perto da média das outras temporadas.", 1160, 20)
    fim(fig, s, "1_mando.png")
    t = D["torcida"]
    fig, ax = novo(s, 2, T, "A torcida explica\npouco do mando", "Diferença de pontos casa × fora, sem e com torcida", F)
    barras(ax, [("Sem torcida (2020)", t["dif_ppg_sem"], WARN), ("Com torcida", t["dif_ppg_com"], ACC)], 500, passo=150, x_barra=420, larg=520, vmax=0.8, fmt=lambda v: f"+{v:.2f}".replace(".", ","), tam=30)
    nota(ax, f"A torcida responde por cerca de {t['parcela_da_torcida']*100:.0f}% da vantagem de jogar em casa (faixa de 90%: de −0,14 a +0,32 ponto). O resto vem de viagem, conhecer o campo e outros fatores.", 900, 21)
    fim(fig, s, "2_torcida.png")
    legenda(s, f"Jogar em casa vale cerca de 0,6 ponto por jogo na Série A (2020-2026). Em 2020, sem público, foi +0,55; com público, +0,65. A torcida explica cerca de {t['parcela_da_torcida']*100:.0f}% da vantagem, e o efeito é incerto: a maior parte do mando vem de outros fatores. #futebol #dados #brasileirao")


def troca():
    s = "troca-de-tecnico"; D = J(s); T = 2; F = "Fonte: Transfermarkt, Série A 2020-2026"; R = D["resumo"]["5"]
    fig, ax = novo(s, 1, T, "Trocar de técnico\nnão resolve", "Pontos nos 5 jogos antes e depois da troca, e de times parecidos sem troca", F)
    barras(ax, [("5 jogos antes da troca", R["antes"], HOT), ("5 jogos depois da troca", R["depois"], WARN), ("Times parecidos, sem troca", R["controle"], ACC)], 470, passo=140, x_barra=470, larg=470, vmax=8, fmt=lambda v: f"{v:.1f}".replace(".", ","), tam=24)
    nota(ax, f"O time sobe {R['depois']-R['antes']:.1f} ponto, mas quem não trocou fez {R['controle']-R['antes']:.1f} a mais no mesmo período: a melhora é só volta à média. Efeito da troca: {R['efeito']:+.1f} ponto (faixa de 90%: {R['ic90'][0]:+.1f} a {R['ic90'][1]:+.1f}).".replace(".", ","), 940, 21)
    fim(fig, s, "1_troca.png")
    cv = D["curva"]
    fig, ax = novo(s, 2, T, "A queda antes da troca\né de uma fase ruim", "Pontos por jogo, em relação ao jogo da troca (0), com a média esperada", F)
    x0, y0, w, h = 120, 440, 840, 560
    X = lambda i: x0 + (i + 10) / 20 * w; Y = lambda v: y0 + h - (v - 0.4) / 1.2 * h
    for v in (0.5, 1.0, 1.5):
        ax.plot([x0, x0 + w], [Y(v)] * 2, color=LINE, lw=1.5); ax.text(x0 - 12, Y(v), f"{v:.1f}".replace(".", ","), fontproperties=TXT, fontsize=16, color=MUTED, ha="right", va="center")
    ax.plot([X(c["rel"]) for c in cv], [Y(c["esperado"]) for c in cv], color=MUTED, lw=4, ls="--")
    ax.plot([X(c["rel"]) for c in cv], [Y(c["pontos"]) for c in cv], color=HOT, lw=6, marker="o", ms=9)
    ax.plot([X(0)] * 2, [y0, y0 + h], color=WARN, lw=3)
    for r in (-10, -5, 0, 5, 10):
        ax.text(X(r), y0 + h + 30, "troca" if r == 0 else f"{r:+d}", fontproperties=TXT, fontsize=16, color=MUTED, ha="center")
    ax.add_patch(plt.Circle((90, 405), 9, color=HOT)); ax.text(108, 405, "Pontos por jogo", fontproperties=NEG, fontsize=18, color=HOT, va="center")
    ax.plot([330, 370], [405, 405], color=MUTED, lw=4, ls="--"); ax.text(380, 405, "Esperado pela força do time", fontproperties=NEG, fontsize=18, color=MUTED, va="center")
    fim(fig, s, "2_curva.png")
    legenda(s, f"Trocar de técnico resolve? Em 114 trocas na Série A (2020-2026), o time soma 4,2 pontos nos 5 jogos antes e 5,8 nos 5 depois, mas times parecidos que não trocaram fizeram 6,7 no mesmo período. A melhora é volta à média, não efeito do técnico novo. #futebol #dados #brasileirao")


def fim_de_jogo():
    s = "fim-de-jogo"; D = J(s); T = 2; F = "Fonte: Sofascore, Série A 2020-2026"; L = D["liga"]["2026"]; H = D["habilidade"]
    fig, ax = novo(s, 1, T, "O jogo se decide\nnos últimos minutos", "Gols da Série A 2026 por quarto de hora", F)
    nomes = ["1-15", "16-30", "31-45", "46-60", "61-75", "76-90"]
    barras(ax, [(n_ + "'", v, ACC if i == 5 else "#3a4a43") for i, (n_, v) in enumerate(zip(nomes, L["faixas"]))], 440, passo=105, x_barra=300, larg=620, vmax=180, fmt=lambda v: f"{v:.0f}", tam=26)
    nota(ax, f"{L['pct_gols_fim']*100:.0f}% dos gols saem depois dos 75 minutos, e {L['jogos_mudaram_depois75']} jogos mudaram de resultado nesse período.", 1100, 21)
    fim(fig, s, "1_gols.png")
    fig, ax = novo(s, 2, T, "Fechar o jogo é\nmais sorte que mérito", "Correlação de um ano para o seguinte", F)
    barras(ax, [("Pontos no fim do jogo\n(depois dos 75')", H["anos_extra"]["r"], HOT), ("Pontos em todo o\ncampeonato até os 75'", H["anos_pontos75"]["r"], ACC)], 480, passo=190, x_barra=480, larg=460, vmax=0.55, fmt=lambda v: f"{v:.2f}".replace(".", ","), tam=24)
    nota(ax, "Quem ganhou mais pontos do que o jogo pedia nos minutos finais num ano não repete no seguinte (r de 0,06, contra 0,45 do resto do jogo).", 960, 21)
    fim(fig, s, "2_sorte.png")
    legenda(s, f"{L['pct_gols_fim']*100:.0f}% dos gols da Série A saem depois dos 75 minutos. Mas fechar o jogo parece mais sorte do que mérito: os pontos que um time ganha nesses minutos não se repetem de um ano para o outro (correlação 0,06), ao contrário do desempenho nos outros 75 minutos (0,45). #futebol #dados #brasileirao")


for k, f in (("retorno-contratacoes", retorno), ("quem-revela-quem-vende", vendas), ("forca-de-clubes", forca), ("convocaveis-2030", convocaveis), ("jovens-promessas", promessas), ("mando-de-campo", mando), ("troca-de-tecnico", troca), ("fim-de-jogo", fim_de_jogo)):
    REG[k] = f

if __name__ == "__main__":
    import todos
    for a in (sys.argv[1:] or ["retorno-contratacoes", "quem-revela-quem-vende", "forca-de-clubes", "convocaveis-2030", "jovens-promessas", "mando-de-campo", "troca-de-tecnico", "fim-de-jogo"]):
        REG[a](); print("ok", a)
    todos.gravar_legendas()
