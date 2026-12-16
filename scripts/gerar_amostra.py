"""Gera uma amostra SINTÉTICA dos arquivos do fut_data, para rodar o dbt sem os dados reais.

Os dados reais da API-Football não podem ser publicados, então o CI (GitHub Actions) roda sobre
esta amostra: mesmas colunas e formatos dos CSVs de origem, valores inventados com semente fixa.
Jogadores se chamam "Jogador 10001", árbitros "Árbitro A"; só os nomes e IDs dos clubes são reais.

A amostra é coerente por construção: a classificação sai dos próprios jogos (o teste cruzado
classificacao_bate_com_api continua valendo), chutes no alvo <= chutes, e assim por diante.
Ela também traz de propósito uma linha duplicada em ausencias_bruto.csv, para exercitar a limpeza.

Uso: python scripts/gerar_amostra.py [pasta_saida]   (padrão: ci/amostra)
"""
import csv
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "ci" / "amostra"
TEMPORADAS = [2024, 2025]
ANO_COLETA = 2026
rnd = random.Random(1921)

COLS_90 = [
    "duelos_ganhos", "interceptacoes", "bloqueios", "faltas_sofridas", "passes_chave", "desarmes",
    "passes", "chutes_alvo", "gols", "faltas_cometidas", "dribles_tentados", "dribles_certos",
    "chutes", "assistencias", "duelos",
]


def gravar(nome, cabecalho, linhas):
    with open(SAIDA / nome, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)
    print(f"{nome}: {len(linhas)} linhas")


def gols(forca):
    # Distribuição simples de gols, deslocada pela força do time
    return rnd.choices([0, 1, 2, 3, 4], weights=[30 - forca, 35, 20 + forca, 8 + forca // 2, 3])[0]


def rodadas(times):
    """Turno e returno pelo método do círculo: 38 rodadas de 10 jogos para 20 times."""
    t = list(times)
    turno = []
    for _ in range(len(t) - 1):
        turno.append([(t[i], t[-1 - i]) for i in range(len(t) // 2)])
        t = [t[0]] + [t[-1]] + t[1:-1]
    return turno + [[(b, a) for a, b in r] for r in turno]


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    with open(RAIZ / "seeds" / "de_para_times_tm.csv", encoding="utf-8") as f:
        clubes = [(r["time_tm"], int(r["time_id"])) for r in csv.DictReader(f)][:20]
    forca = {tid: rnd.randint(0, 10) for _, tid in clubes}
    arbitros = [f"Árbitro {c}" for c in "ABCDEFGHIJ"]

    jogos, cartoes, classif, estat = [], [], [], []
    partida_id = 900000
    for temp in TEMPORADAS:
        tabela = {tid: dict(p=0, v=0, e=0, d=0, gp=0, gc=0, forma=[], am=0, vm=0) for _, tid in clubes}
        inicio = date(temp, 4, 13)
        for n, rodada in enumerate(rodadas(clubes), start=1):
            for (mand, mid), (vis, vid) in rodada:
                partida_id += 1
                gm, gv = gols(forca[mid] + 2), gols(forca[vid])
                am, av = rnd.randint(0, 5), rnd.randint(0, 5)
                sm, sv = int(rnd.random() < 0.05), int(rnd.random() < 0.05)
                vm, vv = int(rnd.random() < 0.06), int(rnd.random() < 0.06)
                pm, pv = int(rnd.random() < 0.15), int(rnd.random() < 0.12)
                jogos.append([temp, partida_id, inicio + timedelta(days=7 * (n - 1)), n,
                              rnd.choice(arbitros), mand, vis, gm, gv, am, sm, vm, pm, av, sv, vv, pv])
                for lado, qa, qs, qv in (("mandante", am, sm, vm), ("visitante", av, sv, vv)):
                    cartoes += [[partida_id, temp, lado, "amarelo", ""]] * qa
                    cartoes += [[partida_id, temp, lado, "segundo amarelo", ""]] * qs
                    cartoes += [[partida_id, temp, lado, "vermelho", ""]] * qv
                for tid, a, b, cart, verm in ((mid, gm, gv, am, vm + sm), (vid, gv, gm, av, vv + sv)):
                    s = tabela[tid]
                    s["gp"] += a; s["gc"] += b; s["am"] += cart; s["vm"] += verm
                    if a > b:
                        s["p"] += 3; s["v"] += 1; s["forma"].append("W")
                    elif a == b:
                        s["p"] += 1; s["e"] += 1; s["forma"].append("D")
                    else:
                        s["d"] += 1; s["forma"].append("L")
        ordem = sorted(clubes, key=lambda c: (-tabela[c[1]]["p"], -tabela[c[1]]["v"],
                                              -(tabela[c[1]]["gp"] - tabela[c[1]]["gc"]),
                                              -tabela[c[1]]["gp"]))
        for pos, (nome, tid) in enumerate(ordem, start=1):
            s = tabela[tid]
            classif.append([tid, nome, temp, pos, s["p"], s["gp"] - s["gc"], "".join(s["forma"][-5:]),
                            38, s["v"], s["e"], s["d"], s["gp"], s["gc"]])
            estat.append([tid, nome, "4-3-3", 20, 4, 3, 3, 38, s["v"], s["e"], s["d"], s["gp"], s["gc"],
                          rnd.randint(5, 15), rnd.randint(3, 12), s["am"], s["vm"], rnd.randint(2, 6),
                          rnd.randint(1, 5), "3-0 (casa)", "0-3 (fora)", 8, 6, 75.0, temp])

    gravar("jogos_arbitragem_tm.csv",
           ["temporada", "id", "data", "rodada", "arbitro", "mandante", "visitante", "gols_mandante",
            "gols_visitante", "amarelos_mandante", "segundo_amarelo_mandante", "vermelhos_mandante",
            "penaltis_mandante", "amarelos_visitante", "segundo_amarelo_visitante",
            "vermelhos_visitante", "penaltis_visitante"], jogos)
    gravar("cartoes_tm.csv", ["id", "temporada", "lado", "tipo", "motivo"], cartoes)
    gravar("classificacao.csv",
           ["time_id", "time", "temporada", "posicao", "pontos", "saldo_gols", "forma", "jogos",
            "vitorias", "empates", "derrotas", "gols_pro", "gols_contra"], classif)
    gravar("estatisticas_times.csv",
           ["time_id", "time", "formacao", "jogos_com_formacao", "formacao_def", "formacao_meio",
            "formacao_ata", "jogos", "vitorias", "empates", "derrotas", "gols_pro", "gols_contra",
            "clean_sheets", "sem_marcar", "cartoes_amarelos", "cartoes_vermelhos",
            "sequencia_vitorias", "sequencia_derrotas", "maior_vitoria", "maior_derrota",
            "penaltis_cobrados", "penaltis_convertidos", "penaltis_pct", "temporada"], estat)

    # Jogadores: 24 por clube na Série A, mais dois clubes de outra liga (Argentina) em 2025
    elencos = [(tid, nome, 71, "Serie A", TEMPORADAS) for nome, tid in clubes]
    elencos += [(9001, "Clube Sintético 1", 128, "Liga Profesional Argentina", [2025]),
                (9002, "Clube Sintético 2", 128, "Liga Profesional Argentina", [2025])]
    posicoes = ["Goalkeeper"] * 3 + ["Defender"] * 8 + ["Midfielder"] * 7 + ["Attacker"] * 5 + ["Forward"]
    jogadores, elenco_temp = [], []
    for i, (tid, nome_time, liga_id, liga, temps) in enumerate(elencos):
        for k, pos in enumerate(posicoes):
            jid = 10000 + i * 100 + k
            idade, altura = rnd.randint(19, 36), rnd.randint(168, 196)
            for temp in temps:
                jg = rnd.randint(0, 38)
                tit = rnd.randint(0, jg)
                minutos = tit * 85 + (jg - tit) * 20
                ataque = 3 if pos in ("Attacker", "Forward") else 1
                chutes = rnd.randint(0, 3 * jg * ataque // 2 + 1)
                alvo = rnd.randint(0, chutes)
                gols_j = rnd.randint(0, alvo)
                duelos = rnd.randint(0, 10 * jg + 1)
                dribles = rnd.randint(0, 2 * jg + 1)
                v = dict(gols=gols_j, assistencias=rnd.randint(0, 8), chutes=chutes, chutes_alvo=alvo,
                         passes=rnd.randint(0, 40 * jg + 1), passes_chave=rnd.randint(0, 2 * jg + 1),
                         desarmes=rnd.randint(0, 3 * jg + 1), interceptacoes=rnd.randint(0, 2 * jg + 1),
                         bloqueios=rnd.randint(0, jg + 1), duelos=duelos,
                         duelos_ganhos=rnd.randint(0, duelos), dribles_tentados=dribles,
                         dribles_certos=rnd.randint(0, dribles), faltas_sofridas=rnd.randint(0, 2 * jg + 1),
                         faltas_cometidas=rnd.randint(0, 2 * jg + 1))
                rating = round(rnd.uniform(5.8, 7.8), 2) if jg else ""
                por90 = [round(v[c] * 90 / minutos, 4) if minutos else "" for c in COLS_90]
                altura_txt = f"{altura} cm" if k % 4 == 0 else str(altura)  # a origem mistura os dois formatos
                jogadores.append([jid, f"Jogador {jid}", float(idade), "Brazil", altura_txt, float(tid),
                                  nome_time, liga_id, liga, temp, pos, float(jg), float(tit),
                                  float(minutos), rating] + [float(x) for x in v.values()] + por90)
                elenco_temp.append((jid, tid, nome_time, liga_id, temp))
    gravar("jogadores.csv",
           ["jogador_id", "nome", "idade", "nacionalidade", "altura", "time_id", "time", "liga_id", "liga",
            "temporada", "posicao", "jogos", "titular", "minutos", "rating", "gols", "assistencias",
            "chutes", "chutes_alvo", "passes", "passes_chave", "desarmes", "interceptacoes", "bloqueios",
            "duelos", "duelos_ganhos", "dribles_tentados", "dribles_certos", "faltas_sofridas",
            "faltas_cometidas"] + [f"{c}_90" for c in COLS_90], jogadores)

    # Notas por partida (fixtures/players) para parte dos jogadores de 2025: a nota da temporada é recalculada
    # a partir delas no dbt. Inclui jogos sem nota (vazio) e com nota 0, que ficam fora da média.
    notas = []
    for linha in [x for x in jogadores if x[7] == 71 and x[9] == 2025 and x[11] > 0][:60]:
        jid, tid, jg = linha[0], int(linha[5]), int(linha[11])
        for n in range(jg):
            nota = rnd.choice(["", "0"]) if n == 0 else round(rnd.uniform(5.5, 8.5), 1)
            notas.append([800000 + n, 71, 2025, (date(2025, 4, 13) + timedelta(days=7 * n)).isoformat(),
                          tid, jid, rnd.choice([12, 45, 90]), rnd.randint(0, 1), nota])
    gravar("notas_partida.csv", ["fixture_id", "liga_id", "temporada", "data", "time_id", "jogador_id", "minutos", "titular", "rating"], notas)

    # Desfalques: datas distintas por jogador, e uma linha repetida de propósito
    motivos = ["Injury", "Knee Injury", "Hamstring Injury", "Yellow Cards", "International duty", "Inactive"]
    ausencias, resumo = [], {}
    for jid, tid, nome_time, liga_id, temp in rnd.sample(elenco_temp, 120):
        for d in sorted(rnd.sample(range(0, 230, 7), rnd.randint(1, 4))):
            motivo = rnd.choice(motivos)
            quando = datetime(temp, 4, 13, 21, 30, tzinfo=timezone.utc) + timedelta(days=d)
            ausencias.append([jid, f"Jogador {jid}", tid, nome_time, motivo, motivo == "Yellow Cards",
                              quando.isoformat(), liga_id, temp])
            r = resumo.setdefault((jid, temp), dict(time=nome_time, les=0, sus=0, motivos=[]))
            if "Injury" in motivo:
                r["les"] += 1
                r["motivos"].append(motivo)
            elif motivo == "Yellow Cards":
                r["sus"] += 1
    ausencias.append(list(ausencias[0]))
    gravar("ausencias_bruto.csv",
           ["jogador_id", "nome", "time_id", "time", "motivo", "suspensao", "data", "liga_id", "temporada"],
           ausencias)
    gravar("lesoes.csv",
           ["jogador_id", "temporada", "nome", "time", "jogos_perdidos_lesao", "jogos_perdidos_suspensao",
            "motivo_mais_comum"],
           [[jid, temp, f"Jogador {jid}", r["time"], r["les"], r["sus"],
             max(set(r["motivos"]), key=r["motivos"].count) if r["motivos"] else ""]
            for (jid, temp), r in resumo.items()])


if __name__ == "__main__":
    main()
