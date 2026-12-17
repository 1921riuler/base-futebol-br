"""Calendário e desgaste dos clubes da Série A (2015-2026).

1. Calendário de cada clube nas temporadas em que esteve na Série A, de 2019 a 2026 (a API só tem as copas
   sul-americanas a partir de 2019): Série A, Copa do Brasil, Libertadores,
   Sul-Americana, Recopa, Mundial e Intercontinental (fut_data/dados/calendario.csv, da API-Football). Estaduais não
   entram (a API não cobre todos), então o começo da temporada fica mais leve do que foi.
2. Descanso: horas desde o jogo anterior do clube. Viagem: distância em linha reta entre a cidade do jogo anterior e
   a deste (cidades.csv; sem cidade, vale a cidade de mando mais comum do mandante).
3. Efeito no resultado: nos jogos da Série A, saldo de gols (e pontos) explicado por força de cada time na temporada,
   mando e a diferença de descanso e de viagem entre os dois times. Mínimos quadrados com penalidade leve só nas
   forças; erros-padrão robustos (HC1).
4. Altitude: resultado dos clubes brasileiros fora de casa em Libertadores e Sul-Americana, acima de 2.500 m e abaixo.
5. Rodízio (2026): quantos dos 11 jogadores que mais começaram jogando foram titulares, por faixa de descanso.

Uso: python analises/calendario/analise.py [saida.json]
"""
import collections
import csv
import datetime
import json
import math
import os
import re
import sys
import unicodedata

import duckdb
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
BANCO = os.environ.get('DBT_DUCKDB_PATH', os.path.join(AQUI, '..', '..', 'futebol.duckdb'))
FUT = os.environ.get('FUT_DADOS', 'C:/Users/riule/OneDrive/Área de Trabalho/Riuler/fut_data/dados')
CAL = os.path.join(FUT, 'calendario.csv')
CIDADES = os.path.join(AQUI, 'cidades.csv')
SERIE_A, COPAS_INT = 71, {13, 11, 541, 15, 1168}
INICIO = 2019   # a API só tem Libertadores e Sul-Americana a partir de 2019
NOME_COMP = {71: 'Série A', 73: 'Copa do Brasil', 13: 'Libertadores', 11: 'Sul-Americana', 541: 'Recopa',
             15: 'Mundial de Clubes', 1168: 'Intercontinental'}
FAIXAS = [('Menos de 72 h', 0, 72), ('3 a 4 dias', 72, 96), ('4 a 6 dias', 96, 144), ('6 dias ou mais', 144, 1e9)]
REF = '4 a 6 dias'
LAM = 2.0


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    s = s.split(',')[0]
    return ' '.join(re.sub(r'[^a-z0-9 ]+', ' ', s).split())


def km(a, b):
    (la1, lo1), (la2, lo2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    d = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(d))


def faixa(h):
    if h is None:
        return FAIXAS[-1][0]
    for n, lo, hi in FAIXAS:
        if lo <= h < hi:
            return n


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    con = duckdb.connect(BANCO, read_only=True)
    nomes = dict(con.sql('select time_id, nome_exibicao from referencia.nomes_exibicao').fetchall())
    coord, alt = {}, {}
    for r in csv.DictReader(open(CIDADES, encoding='utf-8')):
        coord[r['cidade']] = (float(r['lat']), float(r['lon']))
        alt[r['cidade']] = float(r['altitude_m']) if r['altitude_m'] else 0.0

    jogos = []
    for r in csv.DictReader(open(CAL, encoding='utf-8')):
        r['liga_id'] = int(r['liga_id']); r['temporada'] = int(r['temporada']); r['fixture_id'] = int(r['fixture_id'])
        r['mandante_id'] = int(r['mandante_id']); r['visitante_id'] = int(r['visitante_id'])
        r['gm'] = int(r['gols_mandante']); r['gv'] = int(r['gols_visitante'])
        r['dt'] = datetime.datetime.fromisoformat(r['data_hora'])
        r['cid'] = norm(r['cidade'])
        jogos.append(r)
    # cidade de mando mais comum de cada time (para jogos sem cidade)
    casa = collections.defaultdict(collections.Counter)
    for r in jogos:
        if r['cid'] in coord:
            casa[r['mandante_id']][r['cid']] += 1
    sem = collections.Counter()
    for r in jogos:
        if r['cid'] not in coord:
            if casa.get(r['mandante_id']):
                sem[r['cidade'] or '(vazia)'] += 1
                r['cid'] = casa[r['mandante_id']].most_common(1)[0][0]
            else:
                r['cid'] = None
    jogos = [r for r in jogos if r['temporada'] >= INICIO]
    times_a = collections.defaultdict(set)
    for r in jogos:
        if r['liga_id'] == SERIE_A:
            times_a[r['temporada']] |= {r['mandante_id'], r['visitante_id']}
    rel = [r for r in jogos if r['mandante_id'] in times_a[r['temporada']] or r['visitante_id'] in times_a[r['temporada']]]
    print(f'jogos do calendário: {len(jogos)}; envolvendo times da Série A da temporada: {len(rel)}; '
          f'sem cidade reconhecida (usada a do mandante): {sum(sem.values())}; sem nenhuma: {sum(1 for r in rel if r["cid"] is None)}')
    if sem:
        print('  cidades não reconhecidas:', sem.most_common(12))

    # --- sequência de jogos de cada clube por temporada (a da competição: a de 2020 foi até fevereiro de 2021)
    seq = collections.defaultdict(list)
    for r in rel:
        for lado, tid in (('m', r['mandante_id']), ('v', r['visitante_id'])):
            if tid in times_a[r['temporada']]:
                seq[(tid, r['temporada'])].append((r, lado))
    info = {}   # (fixture, time) -> descanso, viagem, veio de jogo fora do país
    for (tid, ano), l in seq.items():
        l.sort(key=lambda x: x[0]['dt'])
        ant = None
        for r, lado in l:
            h = (r['dt'] - ant[0]['dt']).total_seconds() / 3600 if ant else None
            v = km(coord[ant[0]['cid']], coord[r['cid']]) if ant and ant[0]['cid'] and r['cid'] else 0.0
            exterior = bool(ant and ant[0]['liga_id'] in COPAS_INT and ant[1] == 'v')
            info[(r['fixture_id'], tid)] = dict(h=h, km=v, exterior=exterior, ant_comp=ant[0]['liga_id'] if ant else None)
            ant = (r, lado)

    # --- resumo por clube e temporada
    clubes = []
    for (tid, ano), l in sorted(seq.items()):
        if ano not in times_a or tid not in times_a[ano]:
            continue
        hs = [info[(r['fixture_id'], tid)]['h'] for r, _ in l]
        kms = [info[(r['fixture_id'], tid)]['km'] for r, _ in l]
        comp = collections.Counter(NOME_COMP[r['liga_id']] for r, _ in l)
        a = [(r, lado) for r, lado in l if r['liga_id'] == SERIE_A]
        curtos_a = sum(1 for r, _ in a if (info[(r['fixture_id'], tid)]['h'] or 999) < 72)
        clubes.append(dict(time=nomes.get(tid, str(tid)), time_id=tid, ano=ano, jogos=len(l), por_competicao=dict(comp),
                           curtos=sum(1 for h in hs if h is not None and h < 72), serie_a=len(a), serie_a_curtos=curtos_a,
                           km=round(sum(kms)), maior_viagem=round(max(kms)) if kms else 0,
                           descanso_mediano=round(float(np.median([h for h in hs if h is not None])) / 24, 2) if len(hs) > 1 else None))
    anos = []
    for ano in sorted(times_a):
        cs = [c for c in clubes if c['ano'] == ano]
        anos.append(dict(ano=ano, clubes=len(cs), jogos_medio=round(float(np.mean([c['jogos'] for c in cs])), 1),
                         jogos_max=max(c['jogos'] for c in cs), curtos_medio=round(float(np.mean([c['curtos'] for c in cs])), 1),
                         km_medio=round(float(np.mean([c['km'] for c in cs]))),
                         serie_a_curtos=round(sum(c['serie_a_curtos'] for c in cs) / sum(c['serie_a'] for c in cs), 3)))
    print('\nano  jogos/clube  máx  <72h/clube  km/clube  % jogos da Série A com <72h')
    for x in anos:
        print(f"  {x['ano']}  {x['jogos_medio']:5.1f}  {x['jogos_max']:3d}  {x['curtos_medio']:5.1f}  {x['km_medio']:7d}  {x['serie_a_curtos']:.3f}")

    # --- modelo de efeito nos jogos da Série A
    sa = [r for r in rel if r['liga_id'] == SERIE_A]
    ts = sorted({(r['mandante_id'], r['temporada']) for r in sa} | {(r['visitante_id'], r['temporada']) for r in sa})
    idx = {k: i for i, k in enumerate(ts)}
    outras = [f for f, _, _ in FAIXAS if f != REF]
    nomes_x = ['mando'] + [f'descanso: {f}' for f in outras] + ['viagem (por 1.000 km)', 'veio de jogo fora do país']
    nx = len(nomes_x)
    linhas, y_gd, y_pt, anos_j = [], [], [], []
    for r in sa:
        im, iv = info[(r['fixture_id'], r['mandante_id'])], info[(r['fixture_id'], r['visitante_id'])]
        x = np.zeros(nx + len(ts))
        x[0] = 1.0
        for k, f in enumerate(outras):
            x[1 + k] = (faixa(im['h']) == f) - (faixa(iv['h']) == f)
        x[1 + len(outras)] = (im['km'] - iv['km']) / 1000
        x[2 + len(outras)] = float(im['exterior']) - float(iv['exterior'])
        x[nx + idx[(r['mandante_id'], r['temporada'])]] += 1
        x[nx + idx[(r['visitante_id'], r['temporada'])]] -= 1
        linhas.append(x)
        y_gd.append(r['gm'] - r['gv'])
        pm = 3 if r['gm'] > r['gv'] else 1 if r['gm'] == r['gv'] else 0
        pv = 3 if r['gv'] > r['gm'] else 1 if r['gm'] == r['gv'] else 0
        y_pt.append((pm - pv) / 2)   # metade da diferença de pontos: efeito por time
        anos_j.append(r['temporada'])
    X = np.array(linhas)
    P = np.zeros(X.shape[1]); P[nx:] = LAM
    contagem = collections.Counter()
    for r in sa:
        for tid in (r['mandante_id'], r['visitante_id']):
            contagem[faixa(info[(r['fixture_id'], tid)]['h'])] += 1
    print(f'\njogos da Série A no modelo: {len(sa)}; descanso dos times: {dict(contagem)}')

    def ajustar(X, y):
        A = X.T @ X + np.diag(P)
        Ai = np.linalg.inv(A)
        b = Ai @ X.T @ y
        e = y - X @ b
        meat = (X * (e ** 2)[:, None]).T @ X * len(y) / (len(y) - X.shape[1])
        V = Ai @ meat @ Ai
        return b, np.sqrt(np.diag(V))

    efeitos = {}
    for nome_y, y in (('gols', np.array(y_gd, float)), ('pontos', np.array(y_pt, float))):
        b, ep = ajustar(X, y)
        efeitos[nome_y] = {n: dict(efeito=round(float(b[i]), 3), ep=round(float(ep[i]), 3),
                                   ic=[round(float(b[i] - 1.645 * ep[i]), 3), round(float(b[i] + 1.645 * ep[i]), 3)])
                           for i, n in enumerate(nomes_x)}
        print(f'efeitos em {nome_y} (por time, contra o adversário):')
        for n, v in efeitos[nome_y].items():
            print(f"  {n:30s} {v['efeito']:+.3f} ± {1.645 * v['ep']:.3f}")
    # robustez: sem 2020 (calendário comprimido da pandemia)
    m = np.array([a != 2020 for a in anos_j])
    b, ep = ajustar(X[m], np.array(y_gd, float)[m])
    sem2020 = {n: dict(efeito=round(float(b[i]), 3), ep=round(float(ep[i]), 3)) for i, n in enumerate(nomes_x)}
    print('sem 2020 (gols):', {n: v['efeito'] for n, v in sem2020.items()})

    # --- altitude: clubes brasileiros fora de casa em Libertadores e Sul-Americana
    br = set().union(*times_a.values())
    alt_res = collections.defaultdict(lambda: [0, 0, 0])
    for r in rel:
        if r['liga_id'] not in (13, 11) or r['visitante_id'] not in br or r['mandante_id'] in br or not r['cid']:
            continue
        g = 'Acima de 2.500 m' if alt.get(r['cid'], 0) >= 2500 else 'Abaixo de 2.500 m'
        p = 3 if r['gv'] > r['gm'] else 1 if r['gv'] == r['gm'] else 0
        alt_res[g][0] += 1; alt_res[g][1] += p; alt_res[g][2] += r['gv'] - r['gm']
    altitude = {g: dict(jogos=n, pontos_por_jogo=round(p / n, 2), saldo_por_jogo=round(s / n, 2)) for g, (n, p, s) in alt_res.items()}
    print('altitude (brasileiros fora de casa nas copas sul-americanas):', altitude)

    # --- rodízio (2026, escalações por partida): quantos dos 11 que mais começaram jogando na Série A foram titulares
    rod = collections.defaultdict(list)
    ult_temp = max(times_a)
    tit = con.sql(f"""select partida_id, time_id, jogador_id from staging.stg_apif__notas_partida
                       where liga_id = {SERIE_A} and temporada = {ult_temp} and titular""").fetchall()
    por_jogo = collections.defaultdict(set); inicio = collections.defaultdict(collections.Counter)
    for f, tid, j in tit:
        por_jogo[(f, tid)].add(j); inicio[tid][j] += 1
    base11 = {tid: {j for j, _ in c.most_common(11)} for tid, c in inicio.items()}
    for (f, tid), js in por_jogo.items():
        i = info.get((f, tid))
        if i is None or tid not in base11:
            continue
        rod[faixa(i['h'])].append(len(js & base11[tid]))
    rodizio = {f: dict(jogos=len(rod[f]), habituais=round(float(np.mean(rod[f])), 2)) for f, _, _ in FAIXAS if rod[f]}
    print(f'rodízio {ult_temp} (titulares habituais em campo, de 11):', rodizio)

    ultimo = max(times_a)
    rank = sorted([c for c in clubes if c['ano'] == ultimo], key=lambda c: (-c['jogos'], -c['km']))
    print(f'\n{ultimo}: clubes mais carregados')
    for c in rank[:10]:
        print(f"  {c['time']:15s} {c['jogos']} jogos, {c['curtos']} com <72h, {c['km']} km, {c['por_competicao']}")
    extremos = sorted(clubes, key=lambda c: -c['jogos'])[:10]

    out = dict(gerado=datetime.date.today().isoformat(), periodo=[min(times_a), ultimo], faixas=[f for f, _, _ in FAIXAS], ref=REF,
               anos=anos, clubes=clubes, ultimo=ultimo, efeitos=efeitos, sem2020=sem2020, altitude=altitude,
               contagem_descanso=dict(contagem), jogos_modelo=len(sa), extremos=extremos, rodizio=rodizio)
    json.dump(out, open(saida, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'\n-> {saida} {os.path.getsize(saida) // 1024} KB')


if __name__ == '__main__':
    main()
