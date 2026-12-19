"""Estilo comum dos cartões para redes sociais (1080 x 1350), no tema dos sites 1921riuler."""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

BG, SURF, LINE, FG, MUTED = "#0b1210", "#141d1a", "#26332e", "#eaf1ee", "#9bada6"
ACC, HOT, WARN = "#43c493", "#ff8f6b", "#f2c14e"
W, H = 1080, 1350
FONTES = Path("C:/Windows/Fonts")
for f in ("ARIALNB.TTF", "arial.ttf", "arialbd.ttf"):
    if (FONTES / f).exists():
        fm.fontManager.addfont(str(FONTES / f))
TIT = fm.FontProperties(fname=str(FONTES / "ARIALNB.TTF"))
TXT = fm.FontProperties(fname=str(FONTES / "arial.ttf"))
NEG = fm.FontProperties(fname=str(FONTES / "arialbd.ttf"))


def quebra(texto, largura):
    return "\n".join(textwrap.fill(p, largura) if p else "" for p in texto.split("\n"))


def pct(v, d=0):
    return f"{v * 100:.{d}f}".replace(".", ",") + "%"


def n(v, d=0):
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def cartao(titulo, sub=None, site="", fonte="", pag=None, total=None):
    """Cria a figura do cartão e devolve (fig, ax_area) com ax em coordenadas de pixel (0..W, 0..H, y para baixo)."""
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 12, H, color=ACC))
    ax.text(70, 120, titulo, fontproperties=TIT, fontsize=50, color=FG, va="top", linespacing=1.05)
    if sub:
        sub = quebra(sub, 62)
        ax.text(70, 120 + 60 * (titulo.count("\n") + 1) + 28, sub, fontproperties=TXT, fontsize=21, color=MUTED, va="top", linespacing=1.35)
    ax.plot([70, W - 70], [H - 126, H - 126], color=LINE, lw=1.5)
    ax.text(70, H - 106, "@1921riuler", fontproperties=NEG, fontsize=20, color=ACC, va="top")
    ax.text(300, H - 103, site, fontproperties=TXT, fontsize=16, color=MUTED, va="top")
    ax.text(70, H - 60, fonte, fontproperties=TXT, fontsize=15, color=MUTED, va="top")
    if pag:
        ax.text(W - 70, H - 106, f"{pag}/{total}", fontproperties=NEG, fontsize=20, color=MUTED, va="top", ha="right")
    return fig, ax


def barras(ax, itens, y0, passo=86, x_rot=70, x_barra=420, larg=520, vmax=None, destaque=None, fmt=pct, tam=24):
    """itens: lista de (rótulo, valor, cor opcional). Barras horizontais desenhadas à mão."""
    vmax = vmax or max(v for _, v, *_ in itens)
    for i, it in enumerate(itens):
        r, v = it[0], it[1]
        cor = it[2] if len(it) > 2 and it[2] else (ACC if (destaque is None or r in destaque) else "#3a4a43")
        y = y0 + i * passo
        ax.text(x_rot, y + 22, r, fontproperties=NEG if (destaque is None or r in destaque) else TXT, fontsize=tam - 3, color=FG, va="center")
        ax.add_patch(plt.Rectangle((x_barra, y), larg * v / vmax, 44, color=cor))
        ax.text(x_barra + larg * v / vmax + 14, y + 22, fmt(v), fontproperties=NEG, fontsize=tam, color=FG, va="center")


def salvar(fig, caminho):
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(caminho, dpi=100, facecolor=BG)
    plt.close(fig)


def numero_capa(ax, valor, legenda, y=430, cor=ACC, tam=190, y_leg=None):
    """Número grande de capa com legenda."""
    ax.text(70, y, valor, fontproperties=TIT, fontsize=tam, color=cor, va="top")
    ax.text(70, y_leg or y + 290, legenda, fontproperties=TXT, fontsize=26, color=FG, va="top", linespacing=1.4)


def nota(ax, texto, y=1170, tam=22, cor=None):
    ax.text(70, y, quebra(texto, int(1370 / tam)), fontproperties=TXT, fontsize=tam, color=cor or FG, va="top", linespacing=1.45)


def rodape_nota(ax, texto, y=1195):
    ax.text(70, y, quebra(texto, 88), fontproperties=TXT, fontsize=16, color=MUTED, va="top", linespacing=1.4)


def ranking(ax, itens, y0=400, passo=64, altura=40, x_rot=70, x_barra=400, larg=540, vmax=None, fmt=None, tam=20, zero=False):
    """Barras horizontais com valores positivos e negativos (zero=True: eixo no meio). itens: (rótulo, valor, cor)."""
    fmt = fmt or (lambda v: f"{v:+.1f}".replace(".", ","))
    if zero:
        mx = vmax or max(abs(v) for _, v, *_ in itens)
        x0 = x_barra + larg / 2
        ax.plot([x0, x0], [y0 - 14, y0 + passo * len(itens)], color=LINE, lw=2)
        for i, it in enumerate(itens):
            r, v = it[0], it[1]
            c = it[2] if len(it) > 2 and it[2] else (ACC if v >= 0 else HOT)
            y = y0 + i * passo
            w = max((larg / 2) * abs(v) / mx, 5)
            ax.text(x_rot, y + altura / 2, r, fontproperties=NEG, fontsize=tam, color=FG, va="center")
            ax.add_patch(plt.Rectangle((x0 if v >= 0 else x0 - w, y), w, altura, color=c))
            ax.text((x0 + w + 12) if v >= 0 else (x0 - w - 12), y + altura / 2, fmt(v), fontproperties=NEG, fontsize=tam, color=FG, va="center", ha="left" if v >= 0 else "right")
    else:
        barras(ax, itens, y0, passo=passo, x_rot=x_rot, x_barra=x_barra, larg=larg, vmax=vmax, fmt=fmt, tam=tam + 4)
