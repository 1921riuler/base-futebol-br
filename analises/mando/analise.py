"""Vantagem de jogar em casa na Série A, 2020-2026.

1. Liga: pontos e saldo do mandante por temporada. O Brasileirão de 2020 (agosto/2020 a fevereiro/2021) foi todo
   sem público e funciona como experimento natural. 2021 teve a volta gradual da torcida e fica de fora da comparação.
2. Clubes: vantagem de cada um (pontos por jogo em casa menos fora), de 2022 a 2026, com encolhimento
   (empirical Bayes) para separar o que é do clube do ruído de 19 jogos; e teste de se ela se repete de um ano para o outro.
3. Viagem e altitude: regressão do saldo do mandante na força dos dois times (sem contar o próprio jogo),
   na distância entre as cidades e na diferença de altitude.
4. Público (2025-2026, Transfermarkt): saldo acima do esperado por faixa de público.

Uso: python analises/mando/analise.py [saida.json]
"""
import collections
import csv
import datetime
import json
import math
import os
import sys

import duckdb
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
BANCO = os.environ.get('DBT_DUCKDB_PATH', os.path.join(AQUI, '..', '..', 'futebol.duckdb'))
DADOS = os.path.realpath(os.environ.get('FUT_DADOS', os.path.join(AQUI, '..', '..', 'dados')))
# público por jogo vem do projeto publico_horario, pasta irmã de dados/ no fut_data
PUBLICO = os.environ.get('PUBLICO_JOGOS', os.path.join(os.path.dirname(DADOS), 'publico_horario', 'publico_jogos.json'))
SEM_PUBLICO = 2020
COM_PUBLICO = [2022, 2023, 2024, 2025, 2026]
rng = np.random.default_rng(1921)

NOME_PUBLICO = {'Athletico': 'Athletico Paranaense', 'Atlético Mineiro': 'Atlético Mineiro', 'Bahia': 'EC Bahia', 'Botafogo': 'Botafogo FR',
                'Ceará': 'Ceará SC', 'Chapecoense': 'Chapecoense', 'Corinthians': 'SC Corinthians', 'Coritiba': 'Coritiba FC',
                'Cruzeiro': 'Cruzeiro EC', 'Flamengo': 'CR Flamengo', 'Fluminense': 'Fluminense FC', 'Fortaleza': 'Fortaleza EC',
                'Grêmio': 'Grêmio FBPA', 'Internacional': 'SC Internacional', 'Juventude': 'EC Juventude', 'Mirassol': 'Mirassol FC',
                'Palmeiras': 'SE Palmeiras', 'Red Bull Bragantino': 'RB Bragantino', 'Remo': 'Clube do Remo', 'Santos': 'Santos FC',
                'Sport': 'Sport Recife', 'São Paulo': 'São Paulo FC', 'Vasco da Gama': 'CR Vasco da Gama', 'Vitória': 'EC Vitória'}


def pts(a, b):
    return 3 if a > b else 1 if a == b else 0


def km(c1, c2):
    la1, lo1, la2, lo2 = map(math.radians, (c1['lat'], c1['lon'], c2['lat'], c2['lon']))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def carregar():
    with open(os.path.join(AQUI, 'cidades.csv'), encoding='utf-8') as f:
        cid = {r['clube']: {**r, 'lat': float(r['lat']), 'lon': float(r['lon']), 'alt': float(r['altitude_m'])} for r in csv.DictReader(f)}
    con = duckdb.connect(BANCO, read_only=True)
    rows = con.sql("""select temporada, data_jogo::varchar, mandante_tm, visitante_tm, gols_mandante, gols_visitante
                      from core.fct_partidas""").fetchall()
    jogos = []
    for t, d, m, v, gm, gv in rows:
        jogos.append({'ano': t, 'data': d, 'm': m, 'v': v, 'gm': gm, 'gv': gv, 'pm': pts(gm, gv), 'pv': pts(gv, gm),
                      'km': km(cid[m], cid[v]), 'alt': (cid[m]['alt'] - cid[v]['alt']) / 1000, 'mesma_cidade': cid[m]['cidade'] == cid[v]['cidade']})
    # força de cada time: saldo por jogo na temporada, sem contar o próprio jogo
    saldo = collections.defaultdict(lambda: [0, 0])
    for j in jogos:
        saldo[(j['ano'], j['m'])][0] += j['gm'] - j['gv']
        saldo[(j['ano'], j['v'])][0] += j['gv'] - j['gm']
        saldo[(j['ano'], j['m'])][1] += 1
        saldo[(j['ano'], j['v'])][1] += 1
    for j in jogos:
        sm, nm = saldo[(j['ano'], j['m'])]
        sv, nv = saldo[(j['ano'], j['v'])]
        j['forca'] = (sm - (j['gm'] - j['gv'])) / (nm - 1) - (sv - (j['gv'] - j['gm'])) / (nv - 1)
    return jogos, cid


def boot_media(x, n=4000):
    x = np.asarray(x, dtype=float)
    b = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)]
    return [round(float(np.percentile(b, 5)), 3), round(float(np.percentile(b, 95)), 3)]


def liga(jogos):
    por_ano = {}
    for ano in sorted({j['ano'] for j in jogos}):
        js = [j for j in jogos if j['ano'] == ano]
        por_ano[ano] = {
            'jogos': len(js), 'ppg_casa': round(np.mean([j['pm'] for j in js]), 3), 'ppg_fora': round(np.mean([j['pv'] for j in js]), 3),
            'vit_casa': round(np.mean([j['pm'] == 3 for j in js]), 3), 'empates': round(np.mean([j['pm'] == 1 for j in js]), 3),
            'vit_fora': round(np.mean([j['pm'] == 0 for j in js]), 3),
            'saldo_casa': round(np.mean([j['gm'] - j['gv'] for j in js]), 3), 'gols_casa': round(np.mean([j['gm'] for j in js]), 3),
            'gols_fora': round(np.mean([j['gv'] for j in js]), 3),
            'publico': 'sem público' if ano == SEM_PUBLICO else 'volta gradual' if ano == 2021 else 'com público',
        }
    sem = [j['pm'] - j['pv'] for j in jogos if j['ano'] == SEM_PUBLICO]
    com = [j['pm'] - j['pv'] for j in jogos if j['ano'] in COM_PUBLICO]
    b = [np.mean(np.array(com)[rng.integers(0, len(com), len(com))]) - np.mean(np.array(sem)[rng.integers(0, len(sem), len(sem))]) for _ in range(4000)]
    comp = {'dif_ppg_sem': round(float(np.mean(sem)), 3), 'dif_ppg_com': round(float(np.mean(com)), 3),
            'efeito_torcida': round(float(np.mean(com) - np.mean(sem)), 3),
            'ic90': [round(float(np.percentile(b, 5)), 3), round(float(np.percentile(b, 95)), 3)],
            'parcela_da_torcida': round(float((np.mean(com) - np.mean(sem)) / np.mean(com)), 3)}
    return por_ano, comp


def clubes(jogos):
    """Vantagem de cada clube por temporada = ppg em casa - ppg fora (os adversários são os mesmos nos dois turnos)."""
    ct = {}
    for ano in COM_PUBLICO:
        js = [j for j in jogos if j['ano'] == ano]
        for t in {j['m'] for j in js}:
            casa = [j['pm'] for j in js if j['m'] == t]
            fora = [j['pv'] for j in js if j['v'] == t]
            ct[(t, ano)] = {'va': np.mean(casa) - np.mean(fora), 'var': np.var(casa, ddof=1) / len(casa) + np.var(fora, ddof=1) / len(fora),
                            'casa': np.mean(casa), 'fora': np.mean(fora)}
    # empirical Bayes: variância verdadeira entre clubes = variância observada - ruído médio
    vas = np.array([v['va'] for v in ct.values()])
    ruido = float(np.mean([v['var'] for v in ct.values()]))
    media = float(vas.mean())
    entre_temporadas = max(float(vas.var(ddof=1)) - ruido, 0.0)
    # persistência: correlação da vantagem do mesmo clube em temporadas seguidas
    pares = [(ct[(t, a)]['va'], ct[(t, a + 1)]['va']) for (t, a) in ct if (t, a + 1) in ct]
    x, y = np.array(pares).T
    r = float(np.corrcoef(x, y)[0, 1])
    rb = []
    for _ in range(2000):
        i = rng.integers(0, len(x), len(x))
        rb.append(np.corrcoef(x[i], y[i])[0, 1])
    # por clube: média das temporadas, encolhida para a média da liga.
    # A variância "verdadeira" de um clube estável é estimada pela covariância entre temporadas seguidas.
    cov = float(np.cov(x, y)[0, 1])
    tau2 = max(cov, 0.0)
    saida = []
    por_time = collections.defaultdict(list)
    for (t, a), v in ct.items():
        por_time[t].append((a, v))
    for t, lst in por_time.items():
        n = len(lst)
        obs = float(np.mean([v['va'] for _, v in lst]))
        var_obs = float(np.mean([v['var'] for _, v in lst])) / n + (entre_temporadas - tau2) / n
        peso = tau2 / (tau2 + var_obs) if tau2 > 0 else 0.0
        saida.append({'time': t, 'temporadas': n, 'observada': round(obs, 3), 'estimada': round(media + peso * (obs - media), 3),
                      'peso': round(peso, 3), 'ppg_casa': round(float(np.mean([v['casa'] for _, v in lst])), 3),
                      'ppg_fora': round(float(np.mean([v['fora'] for _, v in lst])), 3),
                      'por_temporada': {a: round(float(v['va']), 2) for a, v in sorted(lst)}})
    saida.sort(key=lambda c: -c['estimada'])
    return saida, {'media': round(media, 3), 'ruido_dp': round(math.sqrt(ruido), 3), 'dp_observado': round(float(vas.std(ddof=1)), 3),
                   'dp_verdadeiro_estavel': round(math.sqrt(tau2), 3), 'r_temporadas': round(r, 3),
                   'r_ic90': [round(float(np.percentile(rb, 5)), 3), round(float(np.percentile(rb, 95)), 3)], 'n_pares': len(pares)}


def viagem(jogos):
    js = [j for j in jogos if j['ano'] in COM_PUBLICO]
    X = np.array([[1, j['forca'], math.log1p(j['km'] / 100), j['alt']] for j in js])
    y = np.array([j['gm'] - j['gv'] for j in js], dtype=float)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    bs = []
    idx = np.arange(len(js))
    for _ in range(1000):
        i = rng.choice(idx, len(idx))
        bs.append(np.linalg.lstsq(X[i], y[i], rcond=None)[0])
    bs = np.array(bs)
    ic = lambda k: [round(float(np.percentile(bs[:, k], 5)), 3), round(float(np.percentile(bs[:, k], 95)), 3)]
    # saldo do mandante acima do previsto só pela força, por faixa de distância
    b0 = np.linalg.lstsq(X[:, :2], y, rcond=None)[0]
    res = y - X[:, :2] @ b0
    faixas = [('Mesma cidade', -1, -1), ('Até 500 km', 0, 500), ('500 a 1.500 km', 500, 1500), ('1.500 a 2.500 km', 1500, 2500), ('Mais de 2.500 km', 2500, 99999)]
    tab = []
    for nome, a, b in faixas:
        sel = np.array([j['mesma_cidade'] if a < 0 else (not j['mesma_cidade'] and a <= j['km'] < b) for j in js])
        tab.append({'faixa': nome, 'jogos': int(sel.sum()), 'saldo_casa': round(float(y[sel].mean()), 3),
                    'vantagem': round(float(res[sel].mean() + b0[0]), 3), 'ic90': [round(float(v + b0[0]), 3) for v in boot_media(res[sel], 2000)],
                    'ppg_casa': round(float(np.mean([j['pm'] for j, s in zip(js, sel) if s])), 3)})
    return {'coef': {'constante': round(float(beta[0]), 3), 'forca': round(float(beta[1]), 3), 'log_distancia': round(float(beta[2]), 3),
                     'altitude_km': round(float(beta[3]), 3)},
            'ic90': {'log_distancia': ic(2), 'altitude_km': ic(3)},
            'efeito_100_vs_2000km': round(float(beta[2] * (math.log1p(20) - math.log1p(1))), 3), 'faixas': tab}


def publico(jogos):
    if not os.path.exists(PUBLICO):
        return None
    pub = json.load(open(PUBLICO, encoding='utf-8'))
    chave = {(j['data'], j['m']): j for j in jogos}
    js = [j for j in jogos if j['ano'] in COM_PUBLICO]
    X = np.array([[1, j['forca']] for j in js])
    y = np.array([j['gm'] - j['gv'] for j in js], dtype=float)
    b0 = np.linalg.lstsq(X, y, rcond=None)[0]
    lig = []
    for p in pub:
        m = NOME_PUBLICO.get(p['mandante'])
        j = chave.get((p['data'], m))
        if j is None:
            for dd in (-1, 1):  # data pode diferir em um dia por fuso
                d2 = (datetime.date.fromisoformat(p['data']) + datetime.timedelta(days=dd)).isoformat()
                j = chave.get((d2, m)) or j
        if j and p.get('publico'):
            lig.append((p['publico'], j['gm'] - j['gv'] - (b0[0] * 0 + b0[1] * j['forca'])))
    pubs = np.array([x[0] for x in lig])
    res = np.array([x[1] for x in lig])
    cortes = [0, 10000, 20000, 35000, 10 ** 7]
    nomes = ['Até 10 mil', '10 a 20 mil', '20 a 35 mil', 'Mais de 35 mil']
    tab = []
    for n, a, b in zip(nomes, cortes, cortes[1:]):
        s = (pubs >= a) & (pubs < b)
        tab.append({'faixa': n, 'jogos': int(s.sum()), 'vantagem': round(float(res[s].mean()), 3), 'ic90': boot_media(res[s], 2000)})
    beta = np.polyfit(np.log(pubs), res, 1)
    return {'jogos_ligados': len(lig), 'jogos_publico': len(pub), 'faixas': tab, 'por_dobrar_publico': round(float(beta[0] * math.log(2)), 3)}


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    jogos, cid = carregar()
    por_ano, comp = liga(jogos)
    cl, cl_resumo = clubes(jogos)
    vg = viagem(jogos)
    pb = publico(jogos)
    for a, r in por_ano.items():
        print(a, r)
    print('torcida:', comp)
    print('clubes:', cl_resumo)
    for c in cl[:5] + cl[-5:]:
        print('  ', c['time'], c['observada'], c['estimada'], c['temporadas'])
    print('viagem:', vg)
    print('publico:', pb)
    resultado = {'gerado_em': datetime.date.today().isoformat(), 'fonte': 'Transfermarkt (jogos e público), Série A 2020-2026',
                 'liga': por_ano, 'torcida': comp, 'clubes': cl, 'clubes_resumo': cl_resumo, 'viagem': vg, 'publico': pb,
                 'cidades': {c: {'cidade': v['cidade'], 'lat': v['lat'], 'lon': v['lon'], 'alt': v['alt']} for c, v in cid.items()}}
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(resultado, f, ensure_ascii=False, separators=(',', ':'))
    print('salvo', saida)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
