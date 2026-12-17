"""Monitor de convocáveis 2030: jogadores brasileiros em todas as ligas da base, numa escala comum.

1. Janela: as duas temporadas mais recentes de cada liga (2025 e 2026; na Europa, 2025/26 e a 2026/27 em andamento),
   com peso menor para a mais antiga (0,6), e pelo menos 900 minutos no total.
2. Escala comum: a nota de cada liga é convertida para a da Série A pelos fatores do "Quanto rende quem chega"
   (analises/ligas/fatores.json: nota na Série A = nota na liga - efeito da liga) e comparada com a média da posição
   na Série A 2025-2026. Depois é encolhida pelos minutos (mesmo M do radar de promessas).
3. Estabilidade: correlação do nível de um mesmo jogador entre 2025 e 2026 (quanto a lista muda de um ano para o outro).
4. Idade em 2030: 2030 menos o ano de nascimento aproximado (a API só dá a idade atual; erro de até um ano).

Uso: python analises/convocaveis/analise.py [saida.json]
"""
import collections
import datetime
import json
import os
import sys

import duckdb
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
BANCO = os.environ.get('DBT_DUCKDB_PATH', os.path.join(AQUI, '..', '..', 'futebol.duckdb'))
FATORES = os.environ.get('FATORES_LIGAS', os.path.join(AQUI, '..', 'ligas', 'fatores.json'))
TEMPORADAS = (2025, 2026)
PESO = {2025: 0.6, 2026: 1.0}
MIN_JANELA = 900
M = 625          # encolhimento pelos minutos, estimado no radar de promessas (analises/promessas)
COPA = 2030


def consertar(s):
    if s and ('Ã' in s or 'Â' in s):
        try:
            return s.encode('latin-1').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    con = duckdb.connect(BANCO, read_only=True)
    fat = json.load(open(FATORES, encoding='utf-8'))
    efeito = {u: e['efeito'] for u, e in fat['efeitos'].items()}
    faixa = {u: (e['p05'], e['p95']) for u, e in fat['efeitos'].items()}
    nomes_br = dict(con.sql('select time_id, nome_exibicao from referencia.nomes_exibicao').fetchall())

    linhas = con.sql(f"""
        select f.jogador_id, d.nome, f.time_id, f.time, f.liga_id, l.liga, l.pais, l.continente, f.temporada, coalesce(f.posicao, d.posicao_principal) as posicao,
               f.minutos, f.rating, f.gols, f.assistencias, d.ano_nascimento_aprox, d.nacionalidade,
               case when l.pais in ('Brasil', 'Espanha') then l.pais || ' - ' || l.liga else l.pais end as unidade
        from core.fct_jogador_temporada f
        join core.dim_jogadores d using (jogador_id)
        join referencia.ligas l using (liga_id)
        where f.temporada in {TEMPORADAS} and f.minutos > 0 and f.rating is not null
    """).fetchall()
    cols = ['j', 'nome', 'time_id', 'time', 'liga_id', 'liga', 'pais', 'continente', 't', 'pos', 'mins', 'r', 'gols', 'assist',
            'nasc', 'nac', 'unidade']
    linhas = [dict(zip(cols, x)) for x in linhas]
    sem_fator = collections.Counter(x['unidade'] for x in linhas if x['unidade'] not in efeito)
    if sem_fator: print('ligas sem fator (ficam de fora):', dict(sem_fator))
    linhas = [x for x in linhas if x['unidade'] in efeito and x['pos'] is not None]

    # média da posição na Série A 2025-2026 (referência zero)
    ref = collections.defaultdict(lambda: [0.0, 0.0])
    for x in linhas:
        if x['liga_id'] == 71 and x['mins'] >= 450:
            ref[x['pos']][0] += x['r'] * x['mins']; ref[x['pos']][1] += x['mins']
    media_a = {p: s / w for p, (s, w) in ref.items()}
    for x in linhas:
        x['eq'] = x['r'] - efeito[x['unidade']] - media_a.get(x['pos'], np.nan)

    # 3. estabilidade entre 2025 e 2026 (brasileiros e todos), jogadores com 900+ minutos nas duas
    por_jt = collections.defaultdict(lambda: [0.0, 0])
    for x in linhas:
        k = (x['j'], x['t']); por_jt[k][0] += x['eq'] * x['mins']; por_jt[k][1] += x['mins']
    pares = [(v[0] / v[1], por_jt[(j, 2026)][0] / por_jt[(j, 2026)][1]) for (j, t), v in por_jt.items()
             if t == 2025 and v[1] >= 900 and por_jt.get((j, 2026), [0, 0])[1] >= 900]
    pares = np.array(pares)
    r_estab = float(np.corrcoef(pares[:, 0], pares[:, 1])[0, 1])
    print(f'estabilidade 2025->2026: r = {r_estab:.3f} (n = {len(pares)})')

    # 1-2. brasileiros, janela de duas temporadas
    br = collections.defaultdict(list)
    for x in linhas:
        if x['nac'] == 'Brazil': br[x['j']].append(x)
    jogadores = []
    for j, v in br.items():
        mins = sum(x['mins'] for x in v)
        if mins < MIN_JANELA: continue
        w = np.array([x['mins'] * PESO[x['t']] for x in v])
        nivel = float(np.average([x['eq'] for x in v], weights=w))
        atual = max(v, key=lambda x: (x['t'], x['mins']))  # clube mais recente
        pos = collections.Counter()
        for x in v: pos[x['pos']] += x['mins']
        clube = nomes_br.get(atual['time_id'], atual['time']) if atual['pais'] == 'Brasil' else atual['time']
        liga_txt = atual['liga'] if atual['pais'] in ('Brasil',) else f"{atual['liga']} ({atual['pais']})"
        idade = COPA - atual['nasc'] if atual['nasc'] else None
        jogadores.append(dict(
            id=j, nome=consertar(atual['nome']), clube=consertar(clube), liga=liga_txt, pais=atual['pais'], continente=atual['continente'],
            posicao=pos.most_common(1)[0][0], idade_2030=idade, minutos=int(mins),
            gols=sum(x['gols'] for x in v), assist=sum(x['assist'] for x in v),
            nota=round(float(np.average([x['r'] for x in v], weights=[x['mins'] for x in v])), 2),
            fator=round(efeito[atual['unidade']], 3), fator_faixa=[round(faixa[atual['unidade']][0], 3), round(faixa[atual['unidade']][1], 3)],
            nivel=round(nivel, 3), nivel_enc=round(nivel * mins / (mins + M), 3),
            temporadas=sorted({x['t'] for x in v}),
            ligas_janela=sorted({x['liga'] if x['pais'] == 'Brasil' else f"{x['liga']} ({x['pais']})" for x in v}),
        ))
    jogadores.sort(key=lambda x: -x['nivel_enc'])
    print(f'{len(jogadores)} brasileiros com {MIN_JANELA}+ minutos')

    # resumo: onde jogam os 25 melhores de cada posição de linha + 10 goleiros, com idade até 34 em 2030
    def top(pos, n):
        return [x for x in jogadores if x['posicao'] == pos and x['idade_2030'] is not None and x['idade_2030'] <= 34][:n]
    elite = top('Goleiro', 10) + top('Defensor', 25) + top('Meio-campista', 25) + top('Atacante', 25)
    por_liga = collections.Counter(x['liga'] for x in elite)
    fora = sum(x['pais'] != 'Brasil' for x in elite) / len(elite)
    print('elite por liga:', por_liga.most_common(12), f'| fora do Brasil: {fora:.0%}')
    for p in ('Goleiro', 'Defensor', 'Meio-campista', 'Atacante'):
        print(p, [(x['nome'], x['clube'], x['idade_2030'], x['nivel_enc']) for x in top(p, 6)])

    total_liga = collections.Counter(x['liga'] for x in jogadores)
    dados = dict(
        gerado_em=datetime.date.today().isoformat(), copa=COPA, temporadas=list(TEMPORADAS), peso=PESO, minutos_minimos=MIN_JANELA, M=M,
        media_posicao_serie_a={p: round(v, 3) for p, v in media_a.items()},
        estabilidade=dict(r=round(r_estab, 3), n=len(pares)),
        elite=dict(n=len(elite), fora_do_brasil=round(fora, 3), por_liga=por_liga.most_common()),
        brasileiros_por_liga=total_liga.most_common(),
        ligas_cobertas=sorted({x['liga'] if x['pais'] == 'Brasil' else f"{x['liga']} ({x['pais']})" for x in linhas}),
        jogadores=jogadores,
    )
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, separators=(',', ':'))
    print('->', saida, os.path.getsize(saida) // 1024, 'KB')


if __name__ == '__main__':
    main()
