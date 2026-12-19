"""Cartões de redes sociais de todos os projetos. Uso: python todos.py [slug ...]   (sem argumentos, gera todos)"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estilo import *  # noqa: F401,F403,E402

SITES = Path("C:/Users/riule")
SAIDA = SITES / "posts"
LEG = {}
J = lambda slug: json.loads((SITES / slug / "dados.json").read_text(encoding="utf-8"))
FIG = lambda s: s


def novo(slug, k, t, titulo, sub=None, fonte=""):
    return cartao(titulo, sub, f"1921riuler.github.io/{slug}", fonte, k, t)


def fim(fig, slug, nome):
    salvar(fig, SAIDA / slug / nome)


def legenda(slug, texto):
    LEG[slug] = texto.strip()


# ---------------------------------------------------------------- goleiros
def goleiros():
    s = "goleiros"; D = J(s); P = D["persistencia"]; T = 3; F = "Fonte: Sofascore (xGOT) e API-Football, Série A 2022-2026"
    pr = P["pares"]; c = P["correlacao"]
    fig, ax = novo(s, 1, T, "Goleiro que salva muito\nnum ano quase nunca\nrepete no seguinte", "Gols evitados por 100 chutes no alvo, em anos seguidos", F)
    x0, y0, w, h, lim = 150, 420, 800, 640, 12
    X = lambda v: x0 + (v + lim) / (2 * lim) * w; Y = lambda v: y0 + (lim - v) / (2 * lim) * h
    for v in (-10, -5, 0, 5, 10):
        ax.plot([X(v)] * 2, [y0, y0 + h], color=LINE if v else "#3a4a43", lw=1.5); ax.plot([x0, x0 + w], [Y(v)] * 2, color=LINE if v else "#3a4a43", lw=1.5)
        ax.text(X(v), y0 + h + 28, f"{v:+d}" if v else "0", fontproperties=TXT, fontsize=16, color=MUTED, ha="center")
        ax.text(x0 - 14, Y(v), f"{v:+d}" if v else "0", fontproperties=TXT, fontsize=16, color=MUTED, ha="right", va="center")
    ax.plot([X(-lim), X(lim)], [Y(-lim), Y(lim)], color=MUTED, lw=2, ls="--")
    for _, _, a, b in pr:
        ax.add_patch(plt.Circle((X(max(-lim, min(lim, a))), Y(max(-lim, min(lim, b)))), 9, color=ACC, alpha=.75))
    ax.text(x0 + w / 2, y0 + h + 70, "no ano", fontproperties=TXT, fontsize=18, color=MUTED, ha="center")
    ax.text(20, y0 - 22, "no ano seguinte", fontproperties=TXT, fontsize=17, color=MUTED, va="center")
    ax.text(X(lim) - 8, Y(lim) + 6, "linha tracejada:\nquem repetisse", fontproperties=TXT, fontsize=15, color=MUTED, ha="right", va="top")
    nota(ax, f"Correlação de {c['r']:.2f}".replace(".", ",") + f" ({c['ic90'][0]:.2f} a {c['ic90'][1]:.2f}), {c['n']} pares: ".replace(".", ",") + "os pontos não sobem em diagonal.", 1150, 21)
    fim(fig, s, "1_nao_repete.png")

    car = D["carreira"]; top = car[:5]; bot = car[-5:]
    fig, ax = novo(s, 2, T, "Quem mais e quem menos\nevitou gols em 5 anos", "Gols evitados em relação ao goleiro médio, 2022-2026 (250+ chutes no alvo)", F)
    it = [(f"{g['goleiro']} ({g['time']})", g["evitados"], ACC) for g in top] + [(f"{g['goleiro']} ({g['time']})", g["evitados"], HOT) for g in bot]
    ranking(ax, it, 440, 68, 44, x_barra=520, larg=470, vmax=30, zero=True, tam=19, fmt=lambda v: f"{v:+.0f}")
    rodape_nota(ax, "Só Walter passa de 2,5 desvios acima do acaso (z 3,0); os outros ficam dentro da zona em que a sorte explica.", 1170)
    fim(fig, s, "2_ranking.png")

    fig, ax = novo(s, 3, T, "A sorte explica quase\ntodo o saldo do goleiro", "Variação entre goleiros-temporada, em gols a cada 100 chutes no alvo", F)
    it = [("Observada", P["sd_observado"], WARN), ("Só pela sorte", P["sd_sorte"], HOT), ("Habilidade", P["sd_habilidade"], ACC)]
    barras(ax, it, 520, passo=130, x_rot=70, x_barra=380, larg=560, vmax=4, fmt=lambda v: f"{v:.1f}".replace(".", ","), tam=34)
    nota(ax, "Sobra pouco para a habilidade: o goleiro que evitou muito gol\nnum ano tende a voltar para a média no seguinte.", 1000)
    fim(fig, s, "3_sorte.png")
    legenda(s, f"""Goleiro que salva muito num ano quase nunca repete no seguinte. Medi, de 2022 a 2026, quantos gols cada goleiro da Série A evitou em relação ao que cada chute no alvo pedia (xGOT). Correlação ano a ano: {c['r']:.2f} (praticamente zero). Da variação entre goleiros, 3,3 de 3,6 é sorte. Acumulado: Walter (+27,8), Weverton (+19,6) e Fábio (+13,9) no topo; Gabriel Vasconcelos (-15,9), Rochet (-13,5) e Lucas Arcanjo (-12,0) no fim. #futebol #dados #brasileirao""".replace(".", ",", 0))


# ---------------------------------------------------------------- xg-proprio
def xg():
    s = "xg-proprio"; D = J(s); T = 3; F = "Fonte: Sofascore, Série A 2020-2026"
    c = D["comparacao"]
    fig, ax = novo(s, 1, T, "Um xG feito em casa\nchega perto do Sofascore", "AUC em 51.415 chutes que o modelo não tinha visto", F)
    numero_capa(ax, f"{c['proprio']['auc']:.2f} × {c['sofascore']['auc']:.2f}".replace(".", ","), "modelo próprio × xG do Sofascore\n(0,5 é sorteio, 1 é perfeito)", 420, tam=140, y_leg=640)
    it = [(n_["nome"].replace("+ ", "").capitalize() if i else "Só a taxa média", n_["log_loss"], ACC if i == len(D["niveis"]) - 1 else "#3a4a43") for i, n_ in enumerate(D["niveis"])]
    ax.text(70, 800, "Erro do modelo (log-loss, menor é melhor), a cada informação nova", fontproperties=NEG, fontsize=18, color=MUTED)
    barras(ax, it, 850, passo=70, x_rot=70, x_barra=520, larg=420, vmax=0.32, fmt=lambda v: f"{v:.3f}".replace(".", ","), tam=22)
    fim(fig, s, "1_capa.png")

    pt = D["persistencia_times"]; pj = D["persistencia_jogadores"]
    fig, ax = novo(s, 2, T, "Finalizar acima do\nesperado não se repete", "Correlação de um ano para o seguinte (1 = repete sempre, 0 = sorteio)", F)
    it = [("Chances criadas pelo time\n(xG a favor)", pt["criacao"]["r"], ACC), ("Chances cedidas pelo time\n(xG contra)", pt["cedido"]["r"], ACC),
          ("Pontaria do time\n(gols − xG)", pt["finalizacao"]["r"], HOT), ("Pontaria do jogador\n(gols − xG)", pj["correlacao"]["r"], HOT)]
    for i, (r, v, cc) in enumerate(it):
        y = 430 + i * 160
        ax.text(70, y + 35, r, fontproperties=NEG, fontsize=21, color=FG, va="center", linespacing=1.2)
        w = 380 * max(abs(v), 0.01) / 0.55
        ax.add_patch(plt.Rectangle((500, y + 5), w, 56, color=cc))
        ax.text(500 + w + 14, y + 33, f"{v:.2f}".replace(".", ","), fontproperties=TIT, fontsize=42, color=FG, va="center")
    nota(ax, "Quem criou chance num ano tende a criar no outro.\nQuem passou do xG num ano voltou para a média.", 1100)
    fim(fig, s, "2_nao_repete.png")

    L = sorted([t for t in D["times"] if t["ano"] == 2026], key=lambda t: t["pts"] - t["xpts"])
    d = lambda t: t["pts"] - t["xpts"]
    fig, ax = novo(s, 3, T, "Tabela de 2026: quem\nteve sorte e quem não", "Pontos reais menos pontos esperados pelo xG", F)
    it = [(t["time"], d(t), HOT) for t in L[:6]] + [(t["time"], d(t), ACC) for t in L[-6:][::-1]]
    ranking(ax, it, 400, 62, 40, x_barra=380, larg=560, vmax=17, zero=True, tam=20, fmt=lambda v: f"{v:+.0f}")
    rodape_nota(ax, "Verde = somou mais pontos do que o xG sugeria. Laranja = menos.", 1200)
    fim(fig, s, "3_tabela_2026.png")
    best, worst = L[-1], L[0]
    legenda(s, f"""Fiz um modelo próprio de xG com 70 mil chutes da Série A (2020-2026): ele chega a AUC {c['proprio']['auc']:.2f} contra {c['sofascore']['auc']:.2f} do xG do Sofascore. O mais interessante: quem finaliza acima do esperado num ano raramente repete no seguinte (correlação de {pj['correlacao']['r']:.2f} para jogadores e {pt['finalizacao']['r']:.2f} para times). Em 2026, {best['time']} fez {d(best):+.0f} pontos além do xG; {worst['time']}, {d(worst):+.0f}. #futebol #dados #xG #brasileirao""")


# ---------------------------------------------------------------- ocupacao
def ocupacao():
    s = "ocupacao-de-estadios"; D = J(s); T = 3; F = "Fonte: Transfermarkt (público) e API-Football (capacidade), 2025-2026"; t = D["total"]
    fig, ax = novo(s, 1, T, "A Série A joga com\nmais da metade dos\nlugares ocupados", "Público dividido pela capacidade, " + f"{t['jogos']} jogos de 2025 e 2026", F)
    numero_capa(ax, f"{t['ocupacao']*100:.0f}%", f"ocupação média ({t['publico_medio']:,} pessoas por jogo)".replace(",", "."), 480, tam=190, y_leg=770)
    ax.text(70, 900, "Só " + f"{t['lotados']*100:.1f}".replace(".", ",") + "% dos jogos chegaram a 90% da capacidade", fontproperties=NEG, fontsize=22, color=WARN)
    fx = D["faixas"]
    for i, f in enumerate(fx):
        y = 970 + i * 40
        ax.text(70, y + 14, f["faixa"], fontproperties=TXT, fontsize=18, color=FG, va="center")
        ax.add_patch(plt.Rectangle((330, y), 560 * f["parte"] / 0.4, 28, color=WARN if f["faixa"].startswith("90") else ACC))
        ax.text(330 + 560 * f["parte"] / 0.4 + 12, y + 14, f"{f['parte']*100:.0f}%", fontproperties=NEG, fontsize=18, color=FG, va="center")
    fim(fig, s, "1_capa.png")

    cl = sorted([c for c in D["clubes"] if c["ano"] == 0], key=lambda c: -c["ocupacao"])
    fig, ax = novo(s, 2, T, "Quem enche o estádio\ne quem sobra lugar", "Ocupação média nos jogos em casa, 2025 e 2026", F)
    it = [(c["clube"], c["ocupacao"], ACC if c["ocupacao"] >= .75 else WARN if c["ocupacao"] >= .5 else HOT) for c in cl[:7]] + [(c["clube"], c["ocupacao"], HOT) for c in cl[-5:]]
    barras(ax, it, 330, passo=66, x_rot=70, x_barra=330, larg=560, vmax=1, fmt=lambda v: f"{v*100:.0f}%", tam=24)
    rodape_nota(ax, "Mostrados: os 7 mais cheios e os 5 mais vazios.", 1170)
    fim(fig, s, "2_ranking.png")

    h = D["horario"]; e = D["elasticidade"]; d = D["desempenho"]
    fig, ax = novo(s, 3, T, "O que enche mais:\nhorário e campanha", "Ocupação frente à média do próprio estádio, em pontos percentuais", F)
    it = [(x["grupo"], x["dif_pp"], ACC if x["dif_pp"] > 0 else HOT if x["dif_pp"] < 0 else MUTED) for x in h]
    ranking(ax, it, 420, 100, 56, x_barra=440, larg=500, vmax=7, zero=True, tam=22, fmt=lambda v: f"{v:+.1f} pp".replace(".", ","))
    nota(ax, f"Quem ganha mais enche mais o estádio:\ncorrelação de {d['r']:.2f} entre ocupação e pontos por jogo.".replace(".", ","), 820)
    nota(ax, "Tarde de fim de semana enche cerca de 5 pontos acima da média;\nmeio de semana, 4 abaixo.", 960, 21, MUTED)
    fim(fig, s, "3_horario.png")
    legenda(s, f"""Quase metade dos lugares da Série A fica vazia: ocupação média de {t['ocupacao']*100:.0f}% em {t['jogos']} jogos de 2025-2026, e só {t['lotados']*100:.1f}% dos jogos chegam a 90% da capacidade. Corinthians (82%), Flamengo (80%) e Palmeiras (79%) são os mais cheios; Bragantino (27%), Fluminense (31%) e Botafogo (37%), os mais vazios. Tarde de fim de semana enche ~5 pontos acima da média; meio de semana, 4 abaixo. #futebol #dados #brasileirao""")


REG = {"goleiros": goleiros, "xg-proprio": xg, "ocupacao-de-estadios": ocupacao}

def gravar_legendas():
    arq = SAIDA / "LEGENDAS.md"
    atual = {}
    if arq.exists():
        for bloco in arq.read_text(encoding="utf-8").split("\n## ")[1:]:
            k, _, txt = bloco.partition("\n")
            atual[k.strip()] = txt.strip()
    atual.update(LEG)
    arq.write_text("# Legendas sugeridas\n" + "".join(f"\n## {k}\n{v}\n" for k, v in atual.items()), encoding="utf-8")


if __name__ == "__main__":
    alvo = sys.argv[1:] or ["goleiros", "xg-proprio", "ocupacao-de-estadios"]
    for a in alvo:
        REG[a]()
        print("ok", a)
    gravar_legendas()
