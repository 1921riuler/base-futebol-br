"""Força comparada de clubes e ligas: uma nota para os times de todas as ligas da base, ligadas pelas copas.

Modelo (mínimos quadrados com penalidade, pesos pelo tempo):
    saldo = mando + (força da liga do mandante + força própria do mandante) - (idem do visitante) + ruído
- saldo limitado a ±3 (goleadas pesam como 3 a 0);
- mando zerado nos jogos em campo neutro (Mundial de Clubes, Intercontinental, Supercopa da UEFA e finais únicas);
- a força própria de cada time é puxada para a média da liga dele (penalidade lambda), o que segura times com poucos jogos;
- a liga de um time é a da temporada mais recente em que ele jogou na base; times que só aparecem em copas formam
  grupos "outras ligas" por confederação;
- jogos antigos pesam menos: peso = 0,5 ^ (idade em dias / meia-vida).
Os jogos dentro de uma liga só medem diferenças entre os times dela; a diferença entre ligas vem dos jogos de copa.

Validação: meia-vida e lambda escolhidos prevendo os jogos de 2025 mês a mês (modelo estimado só com o passado);
depois o modelo escolhido é avaliado nos jogos de 2026, contra (a) o mesmo modelo sem os jogos de copa (todas as ligas
iguais) e (b) só o mando. O destaque é a previsão dos jogos entre ligas diferentes.

Uso: python analises/forca/analise.py [saida.json]
"""
import collections
import csv
import datetime
import json
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.realpath(os.environ.get('FUT_DADOS', os.path.join(AQUI, '..', '..', 'dados')))
JOGOS = os.path.join(DADOS, 'jogos_ligas.csv')
SEED = os.path.join(AQUI, '..', '..', 'seeds', 'ligas.csv')
NOMES_BR = os.path.join(AQUI, '..', '..', 'seeds', 'nomes_exibicao.csv')
CAP = 3
NEUTRO = {'15', '1168', '531'}
COPAS_CONF = {'13': 'CONMEBOL', '11': 'CONMEBOL', '541': 'CONMEBOL', '2': 'UEFA', '3': 'UEFA', '848': 'UEFA', '531': 'UEFA',
              '16': 'CONCACAF', '772': 'CONCACAF', '17': 'AFC', '15': 'FIFA', '1168': 'FIFA'}
OUTRAS = {'CONMEBOL': 'Outras ligas sul-americanas', 'UEFA': 'Outras ligas europeias', 'CONCACAF': 'Outras ligas da Concacaf',
          'AFC': 'Outras ligas asiáticas', 'FIFA': 'Outras ligas (Mundial)'}
rng = np.random.default_rng(1921)


def ler():
    ligas = {}
    with open(SEED, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            ligas[r['liga_id']] = (r['liga'], r['pais'], r['continente'])
    jogos = []
    with open(JOGOS, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            r['data'] = datetime.date.fromisoformat(r['data'])
            r['gm'], r['gv'] = int(r['gols_mandante']), int(r['gols_visitante'])
            jogos.append(r)
    jogos.sort(key=lambda r: (r['data'], r['fixture_id']))
    return ligas, jogos


def grupo_liga(ligas, liga_id):
    """Apertura e Clausura do mesmo país contam como uma liga."""
    nome, pais, _ = ligas[liga_id]
    if pais in ('Uruguai', 'Paraguai'):
        return f'Primera División ({pais})'
    return nome if pais == 'Brasil' else f'{nome} ({pais})'


def montar(ligas, jogos):
    dom = set(ligas)
    liga_time, nome_time = {}, {}
    for j in jogos:  # em ordem de data: fica a liga mais recente
        for lado in ('mandante', 'visitante'):
            nome_time[j[lado + '_id']] = j[lado]
        if j['liga_id'] in dom:
            for lado in ('mandante', 'visitante'):
                liga_time[j[lado + '_id']] = grupo_liga(ligas, j['liga_id'])
    for j in jogos:
        if j['liga_id'] not in dom:
            conf = COPAS_CONF.get(j['liga_id'], 'FIFA')
            for lado in ('mandante', 'visitante'):
                liga_time.setdefault(j[lado + '_id'], OUTRAS[conf])
    times = sorted(liga_time)
    grupos = sorted(set(liga_time.values()))
    return liga_time, nome_time, times, grupos


def neutro(j):
    return j['liga_id'] in NEUTRO or 'Final' == j['rodada'].strip() and j['liga_id'] in ('13', '11', '2', '3', '848')


def ajustar(jogos, ate, it, ig, g_de, meia_vida, lam, lam_g=0.05, com_copas=True, dom=None):
    """Resolve o sistema com os jogos anteriores a `ate`. Retorna (mando, força da liga, força própria, sigma)."""
    sel = [j for j in jogos if j['data'] < ate and (com_copas or j['liga_id'] in dom)]
    nT, nG = len(it), len(ig)
    P = 1 + nG + nT
    A = np.zeros((P, P)); b = np.zeros(P)
    idx_h = np.array([it[j['mandante_id']] for j in sel]); idx_a = np.array([it[j['visitante_id']] for j in sel])
    y = np.clip(np.array([j['gm'] - j['gv'] for j in sel], float), -CAP, CAP)
    hm = np.array([0.0 if neutro(j) else 1.0 for j in sel])
    idade = np.array([(ate - j['data']).days for j in sel], float)
    w = 0.5 ** (idade / meia_vida)
    gh, ga = g_de[idx_h], g_de[idx_a]
    # colunas: 0 mando | 1..nG ligas | 1+nG.. times ; cada jogo tem +1 em (liga h, time h), -1 em (liga a, time a)
    cols = np.stack([np.zeros(len(sel), int), 1 + gh, 1 + nG + idx_h, 1 + ga, 1 + nG + idx_a], 1)
    vals = np.stack([hm, np.ones(len(sel)), np.ones(len(sel)), -np.ones(len(sel)), -np.ones(len(sel))], 1)
    for p in range(5):
        for q in range(5):
            np.add.at(A, (cols[:, p], cols[:, q]), w * vals[:, p] * vals[:, q])
        np.add.at(b, cols[:, p], w * vals[:, p] * y)
    A[1 + nG:, 1 + nG:] += lam * np.eye(nT)
    A[1:1 + nG, 1:1 + nG] += lam_g * np.eye(nG)
    x = np.linalg.solve(A, b)
    pred = x[0] * hm + x[1 + gh] + x[1 + nG + idx_h] - x[1 + ga] - x[1 + nG + idx_a]
    sigma = float(np.sqrt(np.average((y - pred) ** 2, weights=w)))
    return x[0], x[1:1 + nG], x[1 + nG:], sigma


def probs(mu, sigma):
    from math import erf
    Phi = lambda z: 0.5 * (1 + erf(z / math.sqrt(2)))
    pa = Phi((-0.5 - mu) / sigma); pv = 1 - Phi((0.5 - mu) / sigma)
    return pv, 1 - pv - pa, pa  # mandante, empate, visitante


def avaliar(jogos, meses, it, ig, g_de, liga_time, meia_vida, lam, com_copas=True, so_mando=False, dom=None):
    """Previsão mês a mês: estima com o passado e prevê o mês. Devolve lista de (jogo, mu, sigma)."""
    out = []
    for ini, fim in meses:
        if so_mando:
            passado = [j for j in jogos if j['data'] < ini and not neutro(j)]
            ys = np.clip([j['gm'] - j['gv'] for j in passado], -CAP, CAP)
            h, sig = float(np.mean(ys)), float(np.std(ys))
            G = np.zeros(len(ig)); T = np.zeros(len(it))
        else:
            h, G, T, sig = ajustar(jogos, ini, it, ig, g_de, meia_vida, lam, com_copas=com_copas, dom=dom)
        for j in jogos:
            if ini <= j['data'] < fim:
                a, v = it[j['mandante_id']], it[j['visitante_id']]
                mu = (0 if neutro(j) else h) + G[g_de[a]] + T[a] - G[g_de[v]] - T[v]
                out.append((j, mu, sig))
    return out


def metricas(prev, filtro):
    L = [(j, mu, s) for j, mu, s in prev if filtro(j)]
    if not L: return None
    ll, rmse, brier, acerto = [], [], [], []
    for j, mu, s in L:
        p = probs(mu, s)
        r = 0 if j['gm'] > j['gv'] else 1 if j['gm'] == j['gv'] else 2
        ll.append(-math.log(max(p[r], 1e-9)))
        brier.append(sum((p[k] - (k == r)) ** 2 for k in range(3)))
        rmse.append((np.clip(j['gm'] - j['gv'], -CAP, CAP) - mu) ** 2)
        acerto.append(int(np.argmax(p)) == r)
    return dict(n=len(L), log_loss=float(np.mean(ll)), brier=float(np.mean(brier)), rmse=float(np.sqrt(np.mean(rmse))), acerto=float(np.mean(acerto)))


def meses_de(ano, ate=None):
    m = []
    for k in range(1, 13):
        ini = datetime.date(ano, k, 1)
        fim = datetime.date(ano + (k == 12), k % 12 + 1, 1)
        if ate and ini >= ate: break
        m.append((ini, fim))
    return m


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    ligas, jogos = ler()
    dom = set(ligas)
    liga_time, nome_time, times, grupos = montar(ligas, jogos)
    it = {t: i for i, t in enumerate(times)}; ig = {g: i for i, g in enumerate(grupos)}
    g_de = np.array([ig[liga_time[t]] for t in times])
    entre = lambda j: j['liga_id'] not in dom and liga_time[j['mandante_id']] != liga_time[j['visitante_id']]
    dentro = lambda j: j['liga_id'] in dom
    hoje = max(j['data'] for j in jogos) + datetime.timedelta(days=1)
    print(f'{len(jogos)} jogos, {len(times)} times, {len(grupos)} grupos de liga; último jogo {hoje - datetime.timedelta(days=1)}')

    # 1. escolha de meia-vida e lambda prevendo 2025
    m25 = meses_de(2025)
    grade = []
    for mv in (180, 365, 730):
        for lam in (1, 3, 10):
            p = avaliar(jogos, m25, it, ig, g_de, liga_time, mv, lam)
            t, e = metricas(p, lambda j: True), metricas(p, entre)
            grade.append(dict(meia_vida=mv, lam=lam, log_loss=t['log_loss'], log_loss_entre=e['log_loss']))
            print(f'  2025 meia-vida {mv} lambda {lam}: log-loss {t["log_loss"]:.4f} | entre ligas {e["log_loss"]:.4f} (n={e["n"]})')
    melhor = min(grade, key=lambda g: g['log_loss'])
    MV, LAM = melhor['meia_vida'], melhor['lam']
    print('escolhido:', MV, LAM)

    # 2. avaliação em 2026: completo x sem copas x só mando
    m26 = meses_de(2026, ate=hoje)
    variantes = {'completo': avaliar(jogos, m26, it, ig, g_de, liga_time, MV, LAM),
                 'sem_copas': avaliar(jogos, m26, it, ig, g_de, liga_time, MV, LAM, com_copas=False, dom=dom),
                 'so_mando': avaliar(jogos, m26, it, ig, g_de, liga_time, MV, LAM, so_mando=True)}
    validacao = {}
    for k, p in variantes.items():
        validacao[k] = dict(todos=metricas(p, lambda j: True), entre_ligas=metricas(p, entre), dentro_da_liga=metricas(p, dentro))
        print(k, {g: (v['n'], round(v['log_loss'], 4), round(v['acerto'], 3)) for g, v in validacao[k].items()})
    # calibração no modelo completo (jogos entre ligas): favorito pela probabilidade
    calib = []
    pe = [(j, mu, s) for j, mu, s in variantes['completo'] if entre(j)]
    pf = sorted([(max(probs(mu, s)[0], probs(mu, s)[2]), (j['gm'] > j['gv']) if probs(mu, s)[0] >= probs(mu, s)[2] else (j['gv'] > j['gm'])) for j, mu, s in pe])
    for parte in np.array_split(np.array(pf, dtype=float), 5):
        calib.append(dict(prevista=float(parte[:, 0].mean()), real=float(parte[:, 1].mean()), n=len(parte)))
    print('calibração entre ligas:', [(round(c['prevista'], 2), round(c['real'], 2)) for c in calib])

    # 3. modelo final com todos os jogos
    h, G, T, sig = ajustar(jogos, hoje, it, ig, g_de, MV, LAM)
    forca = {t: G[g_de[i]] + T[i] for t, i in it.items()}
    # times "da liga agora": jogaram a temporada mais recente da liga na base
    ult = {}
    for j in jogos:
        if j['liga_id'] in dom:
            g = grupo_liga(ligas, j['liga_id'])
            ult[g] = max(ult.get(g, 0), int(j['temporada']))
    membros = collections.defaultdict(set)
    for j in jogos:
        if j['liga_id'] in dom and int(j['temporada']) == ult[grupo_liga(ligas, j['liga_id'])]:
            for lado in ('mandante_id', 'visitante_id'):
                membros[grupo_liga(ligas, j['liga_id'])].add(j[lado])
    ref = float(np.mean([forca[t] for t in membros['Série A']]))

    # incerteza das ligas: reamostragem dos jogos (bootstrap), 100 vezes
    boot = collections.defaultdict(list)
    for _ in range(100):
        amostra = [jogos[k] for k in rng.integers(0, len(jogos), len(jogos))]
        hb, Gb, Tb, _ = ajustar(amostra, hoje, it, ig, g_de, MV, LAM)
        fb = {t: Gb[g_de[i]] + Tb[i] for t, i in it.items()}
        rb = np.mean([fb[t] for t in membros['Série A']])
        for g, ms in membros.items():
            boot[g].append(float(np.mean([fb[t] for t in ms]) - rb))

    pais_de = {grupo_liga(ligas, l): ligas[l][1] for l in ligas}
    cont_de = {grupo_liga(ligas, l): ligas[l][2] for l in ligas}
    tabela_ligas = []
    for g, ms in membros.items():
        v = sorted(forca[t] - ref for t in ms)
        tabela_ligas.append(dict(liga=g, pais=pais_de[g], continente=cont_de[g], times=len(ms), forca=float(np.mean(v)),
                                 ic90=[float(np.percentile(boot[g], 5)), float(np.percentile(boot[g], 95))],
                                 melhor=float(v[-1]), pior=float(v[0]), mediana=float(np.median(v)),
                                 jogos_entre_ligas=sum(1 for j in jogos if j['liga_id'] not in dom and (liga_time[j['mandante_id']] == g) != (liga_time[j['visitante_id']] == g))))
    tabela_ligas.sort(key=lambda x: -x['forca'])
    for k, l in enumerate(tabela_ligas, 1):
        l['posicao'] = k
        print(f"{k:2d} {l['liga']:42s} {l['forca']:+.2f} [{l['ic90'][0]:+.2f}, {l['ic90'][1]:+.2f}] times {l['times']} jogos entre ligas {l['jogos_entre_ligas']}")

    # times: todos os que jogaram a temporada mais recente de alguma liga da base
    nomes_br = {}
    if os.path.exists(NOMES_BR):
        with open(NOMES_BR, encoding='utf-8') as f:
            nomes_br = {r['time_id']: r['nome_exibicao'] for r in csv.DictReader(f)}
    n_jogos = collections.Counter()
    for j in jogos:
        if (hoje - j['data']).days <= 365:
            n_jogos[j['mandante_id']] += 1; n_jogos[j['visitante_id']] += 1
    lista = []
    for g, ms in membros.items():
        for t in ms:
            lista.append(dict(id=int(t), time=nomes_br.get(t, nome_time[t]), liga=g, pais=pais_de[g], forca=round(float(forca[t] - ref), 3),
                              forca_liga=round(float(G[ig[liga_time[t]]] - ref), 3) if liga_time[t] == g else None, jogos_12m=n_jogos[t]))
    lista.sort(key=lambda x: -x['forca'])
    for k, x in enumerate(lista, 1): x['posicao'] = k
    print('top 15:', [(x['time'], x['liga'], round(x['forca'], 2)) for x in lista[:15]])
    print('brasileiros no top 50:', [(x['posicao'], x['time']) for x in lista[:50] if x['pais'] == 'Brasil'])

    # comparação com os fatores de nota de jogador (Quanto rende): ligas mais fortes, nota mais difícil?
    fat_path = os.path.join(AQUI, '..', 'ligas', 'fatores.json')
    comp = []
    if os.path.exists(fat_path):
        ef = json.load(open(fat_path, encoding='utf-8'))['efeitos']
        mapa = {'Brasil - Série A': 'Série A', 'Brasil - Série B': 'Série B', 'Espanha - La Liga': 'La Liga (Espanha)',
                'Espanha - Segunda División': 'Segunda División (Espanha)', 'Uruguai': 'Primera División (Uruguai)',
                'Paraguai': 'Primera División (Paraguai)'}
        por_pais = {l['pais']: l for l in tabela_ligas if l['pais'] not in ('Brasil', 'Espanha', 'Uruguai', 'Paraguai')}
        for u, e in ef.items():
            l = next((x for x in tabela_ligas if x['liga'] == mapa.get(u)), None) or por_pais.get(u)
            if l: comp.append(dict(liga=l['liga'], forca=l['forca'], fator_nota=e['efeito']))
        r = float(np.corrcoef([c['forca'] for c in comp], [c['fator_nota'] for c in comp])[0, 1])
        print(f'correlação força da liga x fator de nota (Quanto rende): {r:.2f} (n={len(comp)})')
    else:
        r = None

    dados = dict(
        gerado_em=datetime.date.today().isoformat(), ultimo_jogo=(hoje - datetime.timedelta(days=1)).isoformat(),
        jogos=len(jogos), jogos_copas=sum(1 for j in jogos if j['liga_id'] not in dom), jogos_entre_ligas=sum(1 for j in jogos if entre(j)),
        times=len(times), meia_vida=MV, lam=LAM, mando=round(float(h), 3), sigma=round(sig, 3), grade=grade,
        validacao=validacao, calibracao_entre_ligas=calib,
        ligas=tabela_ligas, clubes=lista, comparacao_fator_nota=dict(r=r, ligas=comp),
    )
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, separators=(',', ':'))
    print('->', saida, os.path.getsize(saida) // 1024, 'KB')


if __name__ == '__main__':
    main()
