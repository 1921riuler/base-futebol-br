"""Cartões: calendario-e-desgaste, previsao-e-acerto, quem-e-insubstituivel, brasileirao-feminino."""
from todos import *  # noqa


def f2(v, d=2):
    return f"{v:.{d}f}".replace(".", ",")


def calendario():
    s = "calendario-e-desgaste"; D = J(s); T = 3; F = "Fonte: API-Football, jogos de 2019 a 2026"; E = D["efeitos"]["gols"]
    d72 = E["descanso: Menos de 72 h"]
    fig, ax = novo(s, 1, T, "Descansar menos de\n72 horas não muda\no placar", "Efeito no saldo de gols por jogo, 3.040 jogos da Série A", F)
    numero_capa(ax, f"{d72['efeito']:+.2f}".replace(".", ","), "gol por jogo de efeito do descanso curto\n(faixa de 90%: −0,11 a +0,11)", 430, tam=170, y_leg=650)
    ax.text(70, 830, "Para comparar, o mando de campo vale:", fontproperties=NEG, fontsize=22, color=MUTED)
    it = [("Mando de campo", E["mando"]["efeito"], ACC), ("Menos de 72 h de descanso", d72["efeito"], WARN), ("Viagem (por 1.000 km)", E["viagem (por 1.000 km)"]["efeito"], WARN)]
    ranking(ax, it, 890, 100, 56, x_barra=520, larg=440, vmax=0.6, zero=True, tam=19, fmt=lambda v: f"{v:+.2f} gol".replace(".", ","))
    fim(fig, s, "1_descanso.png")

    A = D["anos"][-1]
    fig, ax = novo(s, 2, T, "Os clubes jogam\ncerca de 50 vezes\npor ano", "Jogos por clube, média e o clube que mais jogou", F)
    it = [(str(a["ano"]), a["jogos_medio"], ACC) for a in D["anos"][-6:]]
    barras(ax, it, 480, passo=82, x_barra=250, larg=640, vmax=60, fmt=lambda v: f2(v, 1), tam=26)
    ex = D["extremos"][0]
    nota(ax, f"Recorde recente: {ex['time']} em {ex['ano']}, com {ex['jogos']} jogos e {ex['km']:,} km viajados.".replace(",", "."), 1060)
    fim(fig, s, "2_volume.png")

    al = D["altitude"]; a1, a2 = al["Abaixo de 2.500 m"], al["Acima de 2.500 m"]
    fig, ax = novo(s, 3, T, "A altitude pesa:\nfora de casa, a\n2.500 m ou mais", "Pontos por jogo de clubes brasileiros nas copas sul-americanas", F)
    it = [("Abaixo de 2.500 m", a1["pontos_por_jogo"], ACC), ("Acima de 2.500 m", a2["pontos_por_jogo"], HOT)]
    barras(ax, it, 520, passo=140, x_barra=420, larg=520, vmax=2, fmt=lambda v: f2(v), tam=34)
    nota(ax, f"Comparação simples ({a1['jogos']} e {a2['jogos']} jogos), sem controlar a força do adversário.", 880, 21)
    fim(fig, s, "3_altitude.png")
    legenda(s, f"Descansar menos de 72 horas não muda o placar: o efeito estimado é de {d72['efeito']:+.2f} gol por jogo (faixa de 90% de -0,11 a +0,11), contra +0,40 do mando de campo. Viagem também não mostra efeito. Já a altitude pesa: fora de casa, a 2.500 m ou mais, clubes brasileiros fazem {a2['pontos_por_jogo']:.2f} ponto por jogo, contra {a1['pontos_por_jogo']:.2f} abaixo disso. #futebol #dados #brasileirao".replace(".", ","))


def previsao():
    s = "previsao-e-acerto"; D = J(s); T = 3; F = "Fonte: football-data.co.uk (odds) e modelo próprio, 2.279 jogos"; A = D["acerto"]["total"]
    fig, ax = novo(s, 1, T, "O mercado vence\no meu modelo", "Erro das previsões de resultado (log-loss, menor é melhor)", F)
    it = [("Mercado (odds)", A["mercado"]["log_loss"], ACC), ("Modelo próprio", A["modelo"]["log_loss"], WARN), ("Só a taxa histórica", A["referencia"]["log_loss"], "#3a4a43")]
    ax.text(70, 440, "0,998 × 1,025", fontproperties=TIT, fontsize=120, color=ACC, va="top")
    barras(ax, it, 700, passo=100, x_barra=470, larg=470, vmax=1.1, fmt=lambda v: f2(v, 3), tam=28)
    nota(ax, "Diferença de 0,027 (faixa de 90%: 0,021 a 0,034): pequena, mas consistente em todas as fases do campeonato.", 1040)
    fim(fig, s, "1_mercado.png")

    ap = D["apostas"]["media"]
    fig, ax = novo(s, 2, T, "Apostar com o modelo\nperde dinheiro", "Retorno (ROI) de apostar quando o modelo vê valor, por limiar de diferença", F)
    it = [(f"Diferença ≥ {int(a['limiar']*100)} pp\n({a['apostas']:,} apostas)".replace(",", "."), a["roi"], HOT) for a in ap]
    ranking(ax, it, 430, 150, 70, x_barra=450, larg=500, vmax=0.25, zero=True, tam=19, fmt=lambda v: f"{v*100:.0f}%")
    nota(ax, "Mesmo nos casos em que o modelo mais discorda do mercado, o retorno ficou entre −15% e −18%.", 1060)
    fim(fig, s, "2_apostas.png")

    fs = D["fases"]
    fig, ax = novo(s, 3, T, "A vantagem do mercado\nfica maior no fim", "Diferença de erro entre modelo e mercado, por fase do campeonato", F)
    it = [(f["fase"], f["diferenca"], WARN) for f in fs]
    barras(ax, it, 470, passo=120, x_barra=400, larg=520, vmax=0.05, fmt=lambda v: f"+{v:.3f}".replace(".", ","), tam=28)
    nota(ax, "Quanto mais jogos já aconteceram, melhor o mercado fica em relação ao modelo.\nSó nos jogos em que os dois discordam muito, o mercado acertou mais (37 contra 23 casos).", 1010, 21)
    fim(fig, s, "3_fases.png")
    legenda(s, "As odds do mercado vencem o meu modelo de previsão: log-loss de 0,998 contra 1,025 em 2.279 jogos da Série A. Apostar nos casos em que o modelo discorda do mercado perde de 15% a 18% do valor apostado. A vantagem do mercado cresce ao longo do campeonato. Lição: bater o mercado é bem mais difícil do que parece. #futebol #dados #apostas #brasileirao")


def insubstituivel():
    s = "quem-e-insubstituivel"; D = J(s); T = 2; F = "Fonte: API-Football, escalações da Série A 2022-2026"
    fig, ax = novo(s, 1, T, "Time sem um titular\nperde bem pouco", "Gols por jogo a menos quando um titular habitual está fora", F)
    ps = D["posicao"]
    numero_capa(ax, "−0,10", "gol por jogo: o custo médio de um desfalque\nde titular, em 1.898 jogos", 430, tam=160, y_leg=630)
    it = [(p["posicao"], p["efeito"], HOT) for p in sorted(ps, key=lambda p: p["efeito"])]
    ranking(ax, it, 850, 90, 56, x_barra=420, larg=520, vmax=0.25, zero=True, tam=22, fmt=lambda v: f"{v:+.2f}".replace(".", ","))
    ax.text(70, 820, "Por posição do desfalque:", fontproperties=NEG, fontsize=20, color=MUTED)
    fim(fig, s, "1_desfalque.png")

    e = D["estabilidade"]
    fig, ax = novo(s, 2, T, "Jogador \"insubstituível\"\né quase sempre ruído", "Correlação do efeito de cada jogador de um ano para o seguinte", F)
    numero_capa(ax, f2(e["correlacao"]), f"correlação em {e['pares']} pares de temporadas\n(faixa de 90%: {f2(e['ic90'][0])} a +{f2(e['ic90'][1])})", 430, tam=170, y_leg=650, cor=WARN)
    nota(ax, "O efeito de cada jogador não se repete no ano seguinte: o que parece\ndependência de uma estrela é, em geral, variação do acaso.", 900)
    nota(ax, "O que dá para dizer é o efeito médio por posição: goleiros e defensores\ncustam mais que meio-campistas.", 1050, 21, MUTED)
    fim(fig, s, "2_ruido.png")
    legenda(s, "Quanto vale um titular? Em 1.898 jogos da Série A (2022-2026), o time perde em média 0,10 gol por jogo sem um titular habitual: goleiro -0,21, atacante -0,14, defensor -0,12, meio-campista -0,07. O efeito de cada jogador, porém, não se repete de um ano para o outro (correlação -0,06): o 'insubstituível' individual é quase todo ruído. #futebol #dados #brasileirao")


def feminino():
    s = "brasileirao-feminino"; D = J(s); T = 3; F = "Fonte: API-Football, Série A1 feminina 2016-2026"
    cs = D["concentracao"]
    fig, ax = novo(s, 1, T, "A liga feminina é mais\nconcentrada nos 4 de cima", "Aproveitamento dos 4 primeiros, feminino × masculino", F)
    x0, y0, w, h = 110, 440, 860, 560
    ax.text(70, 1010, "", fontproperties=TXT)
    anos = [c["ano"] for c in cs]
    X = lambda i: x0 + i * w / (len(anos) - 1); Y = lambda v: y0 + h - (v - 0.5) / 0.4 * h
    for v in (0.5, 0.6, 0.7, 0.8, 0.9):
        ax.plot([x0, x0 + w], [Y(v)] * 2, color=LINE, lw=1.5); ax.text(x0 - 12, Y(v), f"{v*100:.0f}%", fontproperties=TXT, fontsize=16, color=MUTED, ha="right", va="center")
    ax.plot([X(i) for i in range(len(anos))], [Y(c["aproveitamento_top4"]) for c in cs], color=ACC, lw=6, marker="o", ms=12)
    ax.plot([X(i) for i in range(len(anos))], [Y(c["masc_aproveitamento_top4"]) for c in cs], color=WARN, lw=6, marker="o", ms=12)
    for i, a in enumerate(anos):
        if i % 2 == 0 or i == len(anos) - 1:
            ax.text(X(i), y0 + h + 30, str(a), fontproperties=TXT, fontsize=16, color=MUTED, ha="center")
    ax.add_patch(plt.Circle((90, 395), 10, color=ACC)); ax.text(110, 395, "Feminino", fontproperties=NEG, fontsize=22, color=ACC, va="center")
    ax.add_patch(plt.Circle((300, 395), 10, color=WARN)); ax.text(320, 395, "Masculino", fontproperties=NEG, fontsize=22, color=WARN, va="center")
    nota(ax, "No feminino, os 4 primeiros ficam com 77% a 88% dos pontos que disputam; no masculino, 59% a 70%.", 1090, 21)
    fim(fig, s, "1_concentracao.png")

    g = sorted(D["geral"], key=lambda t: -t.get("titulos", 0))[:6]
    fig, ax = novo(s, 2, T, "Corinthians: 7 títulos\nem 11 edições", "Títulos da Série A1 feminina, 2016-2026", F)
    barras(ax, [(t["time"], t.get("titulos", 0), ACC if i == 0 else "#3a4a43") for i, t in enumerate(g)], 440, passo=100, x_barra=380, larg=520, vmax=8, fmt=lambda v: f"{v:.0f}", tam=32)
    nota(ax, f"O Corinthians também tem o maior aproveitamento geral: {g[0].get('aproveitamento', 0)*100:.0f}% dos pontos".replace(".", ","), 1070)
    fim(fig, s, "2_titulos.png")

    c = cs[-1]
    fig, ax = novo(s, 3, T, "Saldo de gols por jogo\ndos 4 de cima", "Quanto os quatro primeiros vencem, em média, por jogo", F)
    barras(ax, [(str(x["ano"]), x["saldo_por_jogo"], ACC if x["ano"] == c["ano"] else "#3a4a43") for x in cs[-6:]], 460, passo=95, x_barra=250, larg=640, vmax=2.2, fmt=lambda v: f"+{v:.1f}".replace(".", ","), tam=28)
    nota(ax, "Jogos de quem está no topo costumam acabar com mais de 1 gol de diferença.", 1090, 21)
    fim(fig, s, "3_saldo.png")
    legenda(s, "Brasileirão Feminino: os quatro primeiros ficam com ~77-81% dos pontos nos jogos que disputam entre si e contra os demais, contra ~67-68% no masculino. O Corinthians ganhou 7 das 11 edições da Série A1 (2016-2026). A liga cresce (56 jogos em 2026), mas ainda é bem mais desigual que a masculina. #futebolfeminino #dados #brasileirao")


REG.update({"calendario-e-desgaste": calendario, "previsao-e-acerto": previsao, "quem-e-insubstituivel": insubstituivel, "brasileirao-feminino": feminino})

if __name__ == "__main__":
    for a in (sys.argv[1:] or ["calendario-e-desgaste", "previsao-e-acerto", "quem-e-insubstituivel", "brasileirao-feminino"]):
        REG[a](); print("ok", a)
    import todos
    todos.gravar_legendas()
