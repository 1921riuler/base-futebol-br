"""Cartões de redes sociais do projeto Bola parada. Uso: python bola_parada.py [dados.json] [pasta_saida]"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estilo import *  # noqa: F401,F403,E402

DADOS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/Users/riule/bola-parada/dados.json")
SAIDA = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("C:/Users/riule/posts/bola-parada")
SITE = "1921riuler.github.io/bola-parada"
FONTE = "Fonte: Sofascore, Série A 2020-2026"
D = json.loads(DADOS.read_text(encoding="utf-8"))
T = 5
sit = {s["cod"]: s for s in D["situacoes"]}
tot = D["total"]

# 1. capa
fig, ax = cartao("Um em cada quatro gols\nda Série A sai de\nbola parada", site=SITE, fonte=FONTE, pag=1, total=T)
ax.text(70, 470, pct(tot["part_gols"]), fontproperties=TIT, fontsize=190, color=ACC, va="top")
ax.text(70, 760, f"dos gols sem pênalti, de 2020 a 2026\n({n(tot['gols'])} gols em {n(tot['chutes'])} chutes)", fontproperties=TXT, fontsize=26, color=FG, va="top", linespacing=1.4)
anos = D["liga"]
x0, y0, w, h = 70, 960, 940, 170
ax.text(x0, y0 - 38, "Participação por temporada", fontproperties=NEG, fontsize=19, color=MUTED, va="center")
mx = 0.30
for i, l in enumerate(anos):
    bw = w / len(anos)
    bh = h * l["part_gols"] / mx
    ax.add_patch(plt.Rectangle((x0 + i * bw + 12, y0 + h - bh), bw - 24, bh, color=ACC if l["ano"] != 2026 else WARN))
    ax.text(x0 + i * bw + bw / 2, y0 + h - bh - 12, pct(l["part_gols"]), fontproperties=NEG, fontsize=18, color=FG, ha="center", va="bottom")
    ax.text(x0 + i * bw + bw / 2, y0 + h + 14, str(l["ano"]), fontproperties=TXT, fontsize=17, color=MUTED, ha="center", va="top")
ax.text(W - 70, 1195, "Arraste →", fontproperties=NEG, fontsize=18, color=MUTED, ha="right", va="center")
salvar(fig, SAIDA / "1_capa.png")

# 2. quanto vale cada chute
fig, ax = cartao("Escanteio vale menos\npor chute, mas são\nmuitos chutes", "Chance de gol por chute, por tipo de jogada", SITE, FONTE, 2, T)
ordem = [("fast-break", "Contra-ataque"), ("regular", "Bola rolando"), ("assisted", "Jogada com passe"), ("set-piece", "Segunda bola"), ("corner", "Escanteio"), ("throw-in-set-piece", "Lateral longo"), ("free-kick", "Falta")]
bp = {"Segunda bola", "Escanteio", "Lateral longo", "Falta"}
barras(ax, [(r, sit[c]["conv"]) for c, r in ordem], 500, destaque=bp, vmax=0.16, fmt=lambda v: pct(v, 1))
ax.text(70, 1100, f"Só o escanteio gera {n(sit['corner']['chutes'])} chutes e {n(sit['corner']['gols'])} gols:\nmais do que contra-ataque e falta somados.", fontproperties=TXT, fontsize=22, color=FG, va="top", linespacing=1.4)
ax.text(70, 1185, "Verde = bola parada. Falta quase nunca vira gol: a maioria sai de longe.", fontproperties=TXT, fontsize=17, color=MUTED, va="top")
salvar(fig, SAIDA / "2_por_chute.png")

# 3. escanteio: perto ou longe
fig, ax = cartao("No escanteio, o que\nimporta é onde\na bola cai", "Cabeçadas de escanteio que viram gol, por distância ao gol", SITE, FONTE, 3, T)
f = [x for x in D["escanteio_cabeca"] if x["conv"] is not None]
nomes = {"0 a 6 m": "Pequena área", "6 a 9 m": "6 a 9 m", "9 a 12 m": "9 a 12 m", "12 a 16 m": "12 a 16 m", "16+ m": "16+ m"}
barras(ax, [(nomes[x["faixa"]], x["conv"], ACC if x["conv"] > 0.1 else WARN if x["conv"] > 0.03 else HOT) for x in f], 480, vmax=0.26, passo=100, fmt=lambda v: pct(v, 0), tam=28)
tot_c = sum(x["chutes"] for x in f); longe = sum(x["chutes"] for x in f if x["faixa"] not in ("0 a 6 m", "6 a 9 m"))
ax.text(70, 1050, f"{pct(longe / tot_c)} das cabeçadas de escanteio saem de 9 m ou mais,\nonde menos de 1 em cada 25 vira gol.", fontproperties=TXT, fontsize=22, color=FG, va="top", linespacing=1.4)
salvar(fig, SAIDA / "3_escanteio.png")

# 4. repete?
P = D["persistencia"]
fig, ax = cartao("Ser bom em bola parada\nnão se repete", "Correlação de um ano para o seguinte, 96 pares de times-temporadas", SITE, FONTE, 4, T)
it = [("Chances criadas\n(bola rolando)", P["xg_aberto_jogo"]["r"], ACC), ("Chances criadas\n(bola parada)", P["xg_bp_jogo"]["r"], WARN), ("Pontaria na bola parada\n(gols − xG)", P["finalizacao_bp"]["r"], HOT)]
for i, (r, v, c) in enumerate(it):
    y = 480 + i * 170
    ax.text(70, y + 40, r, fontproperties=NEG, fontsize=22, color=FG, va="center", linespacing=1.2)
    ax.add_patch(plt.Rectangle((480, y + 10), 480 * max(v, 0.005) / 0.6, 60, color=c))
    ax.text(480 + 480 * max(v, 0.005) / 0.6 + 14, y + 40, f"{v:.2f}".replace(".", ","), fontproperties=TIT, fontsize=44, color=FG, va="center")
ax.text(70, 1050, "1 seria repetir sempre; 0, sorteio.\nCriar chance em bola parada se repete pouco, e\npassar do esperado nela é sorte de um ano só.", fontproperties=TXT, fontsize=22, color=FG, va="top", linespacing=1.45)
salvar(fig, SAIDA / "4_repete.png")

# 5. times 2026
L = sorted([t for t in D["times"] if t["ano"] == 2026], key=lambda t: -t["gols_bp"])[:8]
fig, ax = cartao("Quem mais marcou de\nbola parada em 2026", "Gols de bola parada (barra) e o que os chutes pediam, o xG (traço)", SITE, FONTE, 5, T)
mx = 18
for i, t in enumerate(L):
    y = 420 + i * 92
    ax.text(70, y + 24, t["time"], fontproperties=NEG, fontsize=26, color=FG, va="center")
    ax.add_patch(plt.Rectangle((330, y), 560 * t["gols_bp"] / mx, 48, color=ACC))
    ax.plot([330 + 560 * t["xg_bp"] / mx] * 2, [y - 6, y + 54], color=WARN, lw=5)
    ax.text(330 + 560 * max(t["gols_bp"], t["xg_bp"]) / mx + 16, y + 24, f"{t['gols_bp']} ({pct(t['part_pro'])})", fontproperties=NEG, fontsize=22, color=FG, va="center")
ax.text(70, 1195, "Entre parênteses: parte dos gols do time. Barra além do traço = gol a mais que o esperado.", fontproperties=TXT, fontsize=16, color=MUTED, va="top")
salvar(fig, SAIDA / "5_times_2026.png")
print("ok ->", SAIDA)
