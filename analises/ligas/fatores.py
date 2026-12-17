"""Quanto rende quem chega de outra liga: fator de conversão de desempenho entre ligas.

Modelo (efeitos fixos de jogador):
    métrica[jogador, liga, temporada] = nível[jogador] + efeito[liga] + idade + ruído
Comparando o MESMO jogador em ligas diferentes, o nível dele se cancela e sobra o efeito da liga.
A Série A é a referência (efeito 0). Jogadores que passaram por duas ou mais ligas formam uma
rede: quem foi da Argentina para a MLS também ajuda a medir a Argentina contra o Brasil.

Métricas:
- nota: rating médio da API-Football por jogo (todas as posições), escala aditiva.
- G+A/90: participações em gol por 90 minutos (atacantes e meio-campistas), em diferença
  absoluta. (Em escala log os fatores explodiam: a diferença entre 0 e 0,1 gol vira enorme.)

Incerteza: reamostragem de jogadores (bootstrap). Validação: esconde a Série A 2026 de quem chegou
de outra liga, estima sem esses dados e compara a previsão com o que aconteceu.

Uso: python analises/ligas/fatores.py [arquivo_saida]   (padrão: analises/ligas/fatores.json)
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import duckdb
import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
MIN_MINUTOS = 450
DESDE = 2022
N_BOOT = 300

REF = "Brasil - Série A"


def carregar(desde=DESDE):
    con = duckdb.connect(str(RAIZ / "futebol.duckdb"), read_only=True)
    linhas = con.execute(
        f"""
        select f.jogador_id, f.nome, f.time, f.temporada, f.posicao, f.minutos, f.rating,
               f.participacoes_gol_90, f.idade_na_temporada,
               case when l.pais in ('Brasil', 'Espanha') then l.pais || ' - ' || l.liga else l.pais end as unidade,
               l.continente
        from core.fct_jogador_temporada f
        join referencia.ligas l using (liga_id)
        where f.minutos >= {MIN_MINUTOS} and f.temporada >= {desde}
        """
    ).fetchall()
    con.close()
    cols = ["jogador_id", "nome", "time", "temporada", "posicao", "minutos", "rating", "ga90", "idade",
            "unidade", "continente"]
    return {c: np.array([r[i] for r in linhas], dtype=object) for i, c in enumerate(cols)}


def ajustar(jog, unid, y, idade, w, unidades):
    """Mínimos quadrados ponderados com efeito fixo de jogador. Devolve {unidade: efeito}."""
    outras = [u for u in unidades if u != REF]
    col = {u: i for i, u in enumerate(outras)}
    n = len(y)
    X = np.zeros((n, len(outras) + 1))
    for i, u in enumerate(unid):
        if u in col:
            X[i, col[u]] = 1
    X[:, -1] = idade
    # tira a média ponderada de cada jogador (o nível dele some)
    _, inv = np.unique(jog, return_inverse=True)
    sw = np.bincount(inv, w)
    Xd = X - (np.stack([np.bincount(inv, w * X[:, k]) for k in range(X.shape[1])], 1) / sw[:, None])[inv]
    yd = y - (np.bincount(inv, w * y) / sw)[inv]
    r = np.sqrt(w)
    if not np.any(idade):
        Xd = Xd[:, :-1]
    beta, *_ = np.linalg.lstsq(Xd * r[:, None], yd * r, rcond=None)
    if not np.any(idade):
        beta = np.append(beta, 0.0)
    efeitos = {u: float(beta[col[u]]) for u in outras}
    efeitos[REF] = 0.0
    return efeitos, float(beta[-1])


def preparar(d, metrica, usar_idade=True):
    if metrica == "nota":
        m = np.array([x is not None for x in d["rating"]])
        y = np.array([float(x) if x is not None else 0 for x in d["rating"]])
    else:
        m = np.isin(d["posicao"], ["Atacante", "Meio-campista"])
        y = np.array([float(x or 0) for x in d["ga90"]])
    jog = d["jogador_id"].astype(np.int64)
    # só interessa quem tem 2+ temporadas na amostra (um registro só não informa nada)
    cont = {}
    for j in jog[m]:
        cont[j] = cont.get(j, 0) + 1
    m &= np.array([cont.get(j, 0) >= 2 for j in jog])
    idade = np.array([float(x) if x is not None else np.nan for x in d["idade"]])
    # idade centrada no jogador; sem idade conta como a média dele
    idade_c = np.zeros_like(idade)
    for j in np.unique(jog[m]):
        k = m & (jog == j)
        v = idade[k]
        idade_c[k] = np.where(np.isnan(v), 0, v - np.nanmean(v) if np.isfinite(v).any() else 0)
    if not usar_idade:
        idade_c = np.zeros_like(idade_c)
    w = np.minimum(d["minutos"].astype(float), 3000) / 1000
    return m, jog, y, idade_c, w


def ligacoes(d, m):
    """Quantos jogadores ligam cada unidade à Série A diretamente e a qualquer outra liga."""
    jog, unid = d["jogador_id"][m], d["unidade"][m]
    por_jog = {}
    for j, u in zip(jog, unid):
        por_jog.setdefault(j, set()).add(u)
    diretas, rede = {}, {}
    for us in por_jog.values():
        if len(us) < 2:
            continue
        for u in us:
            rede[u] = rede.get(u, 0) + 1
            if REF in us and u != REF:
                diretas[u] = diretas.get(u, 0) + 1
    return diretas, rede


def estimar(d, metrica, rng, usar_idade=True):
    m, jog, y, idade_c, w = preparar(d, metrica, usar_idade)
    unidades = sorted(set(d["unidade"][m]))
    efeitos, b_idade = ajustar(jog[m], d["unidade"][m], y[m], idade_c[m], w[m], unidades)
    # bootstrap por jogador
    ids = np.unique(jog[m])
    pos = {j: np.where(m & (jog == j))[0] for j in ids}
    amostras = {u: [] for u in unidades}
    for _ in range(N_BOOT):
        sorteio = rng.choice(ids, len(ids))
        idx = np.concatenate([pos[j] for j in sorteio])
        # cada cópia do jogador é um jogador novo
        novo = np.concatenate([np.full(len(pos[j]), k) for k, j in enumerate(sorteio)])
        u_b = d["unidade"][idx]
        e, _ = ajustar(novo, u_b, y[idx], idade_c[idx], w[idx], unidades)
        for u in unidades:
            amostras[u].append(e.get(u, np.nan))
    diretas, rede = ligacoes(d, m)
    out = {}
    for u in unidades:
        a = np.array(amostras[u])
        a = a[np.isfinite(a)]
        out[u] = dict(efeito=efeitos[u], p05=float(np.percentile(a, 5)), p95=float(np.percentile(a, 95)),
                      diretas=diretas.get(u, 0), rede=rede.get(u, 0))
    return out, b_idade


def validar(d, metrica, usar_idade=True):
    """Esconde a Série A 2026 de quem chegou de outra liga em 2025 e prevê o rendimento dele."""
    m, jog, y, idade_c, w = preparar(d, metrica, usar_idade)
    temp, unid = d["temporada"].astype(int), d["unidade"]
    chegou = set()
    for j in np.unique(jog[m & (unid == REF) & (temp == 2026)]):
        antes = m & (jog == j) & (temp == 2025) & (unid != REF)
        nunca_brasil = not (m & (jog == j) & (unid == REF) & (temp < 2026)).any()
        if antes.any() and nunca_brasil:
            chegou.add(j)
    esconder = m & np.isin(jog, list(chegou)) & (unid == REF) & (temp == 2026)
    treino = m & ~esconder
    unidades = sorted(set(unid[treino]))
    efeitos, _ = ajustar(jog[treino], unid[treino], y[treino], idade_c[treino], w[treino], unidades)
    erros_modelo, erros_ingenuo, casos = [], [], []
    for j in chegou:
        antes = m & (jog == j) & (temp == 2025) & (unid != REF)
        k = np.argmax(np.where(antes, w, -1))
        real = y[esconder & (jog == j)][0]
        prev = y[k] - efeitos.get(unid[k], 0.0)
        erros_modelo.append(real - prev)
        erros_ingenuo.append(real - y[k])
        casos.append(unid[k])
    em, ei = np.array(erros_modelo), np.array(erros_ingenuo)
    return dict(jogadores=len(chegou), ligas_de_origem=sorted(set(casos)),
                erro_medio_modelo=round(float(np.abs(em).mean()), 4), erro_medio_ingenuo=round(float(np.abs(ei).mean()), 4),
                vies_modelo=round(float(em.mean()), 4), vies_ingenuo=round(float(ei.mean()), 4))


def chegadas(d):
    """Quem chegou à Série A vindo de outra liga (temporada anterior lá, seguinte aqui), com antes e depois."""
    temp, unid, jog = d["temporada"].astype(int), d["unidade"], d["jogador_id"].astype(np.int64)
    out = []
    for i in np.where((unid == REF) & (temp >= 2024))[0]:
        j, t = jog[i], temp[i]
        if ((jog == j) & (unid == REF) & (temp < t)).any():
            continue
        antes = np.where((jog == j) & (unid != REF) & (unid != "Brasil - Série B") & (temp == t - 1))[0]
        if not len(antes):
            continue
        k = antes[np.argmax(d["minutos"][antes].astype(float))]
        out.append(dict(nome=d["nome"][i], posicao=d["posicao"][i], liga=unid[k], de=d["time"][k], para=d["time"][i],
                        temporada=int(t), nota_antes=d["rating"][k], nota_depois=d["rating"][i],
                        ga90_antes=round(float(d["ga90"][k] or 0), 2), ga90_depois=round(float(d["ga90"][i] or 0), 2),
                        minutos=int(d["minutos"][i])))
    return out


def distribuicao_serie_a():
    """Percentis da nota na Série A 2025-2026 (900+ minutos), por posição, para o simulador da página."""
    con = duckdb.connect(str(RAIZ / "futebol.duckdb"), read_only=True)
    out = {}
    for pos, in con.execute("select distinct posicao from core.fct_jogador_temporada where posicao is not null").fetchall():
        v = [r[0] for r in con.execute(
            "select rating from core.fct_jogador_temporada where liga_id = 71 and temporada >= 2025 "
            "and minutos >= 900 and rating is not null and posicao = ?", [pos]).fetchall()]
        out[pos] = [round(float(x), 3) for x in np.percentile(v, np.arange(0, 101))]
    con.close()
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "fatores.json"

    # 1) Escolha da especificação pelo teste com a Série A 2026 escondida
    specs = []
    for desde in (2022, 2024):
        dd = carregar(desde)
        for idade in (True, False):
            for met in ("nota", "ga90"):
                v = validar(dd, met, idade)
                specs.append(dict(desde=desde, idade=idade, metrica=met, **v))
    nota = [s for s in specs if s["metrica"] == "nota"]
    melhor = min(nota, key=lambda s: s["erro_medio_modelo"])
    print("Especificação escolhida (nota):", {k: melhor[k] for k in ("desde", "idade", "erro_medio_modelo", "erro_medio_ingenuo")})
    ga = [s for s in specs if s["metrica"] == "ga90"]
    ga_ajuda = any(s["erro_medio_modelo"] < s["erro_medio_ingenuo"] * 0.97 for s in ga)
    print("G+A/90: o fator de liga ajuda?", ga_ajuda)

    # 2) Fatores de nota com a especificação escolhida
    d = carregar(melhor["desde"])
    rng = np.random.default_rng(1921)
    efeitos, b_idade = estimar(d, "nota", rng, melhor["idade"])
    for u, e in sorted(efeitos.items(), key=lambda x: -x[1]["efeito"]):
        print(f"  {u:28s} {e['efeito']:+.3f} [{e['p05']:+.3f}, {e['p95']:+.3f}]  diretas {e['diretas']:3d}  rede {e['rede']:4d}")

    # 3) Chegadas com previsão pelo fator e o que aconteceu.
    # Não somar o viés da validação aqui: os fatores já são medidos sobretudo por quem trocou de
    # liga, então a queda típica de quem chega já está dentro deles (somar contaria duas vezes).
    lista = chegadas(d)
    for c in lista:
        e = efeitos.get(c["liga"])
        if c["nota_antes"] is not None and e is not None:
            c["nota_prevista"] = round(float(c["nota_antes"]) - e["efeito"], 2)

    continente = dict(zip(d["unidade"], d["continente"]))
    dados = dict(
        gerado_em=date.today().isoformat(),
        referencia=REF, minutos_minimos=MIN_MINUTOS, n_bootstrap=N_BOOT,
        especificacao=dict(desde=melhor["desde"], idade=melhor["idade"], idade_por_ano=round(b_idade, 4)),
        comparacao_especificacoes=specs,
        ga90_fator_ajuda=ga_ajuda,
        vies_validacao=melhor["vies_modelo"],  # real − previsto nos reforços de 2026 escondidos
        validacao_nota=melhor,
        continente=continente,
        efeitos=efeitos,
        serie_a_percentis=distribuicao_serie_a(),
        chegadas=lista,
    )
    saida.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf-8")
    print(f"\n{saida} ({saida.stat().st_size / 1e3:.0f} KB) | chegadas: {len(dados['chegadas'])}")


if __name__ == "__main__":
    main()
