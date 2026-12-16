"""Radar de jovens promessas: Série A e Série B, 2015-2026.

1. Escala: a nota (rating da API-Football) é centrada na média da liga, da temporada e da posição, porque a escala
   muda de ano para ano (em 2026 a média caiu ~0,2 nas duas séries). A nota da Série B é convertida para a escala da A
   pelos jogadores que passaram pelas duas em temporadas vizinhas (média das idas e voltas, que cancela a evolução).
2. Ruído: quanto da nota de uma temporada se repete na seguinte, por faixa de minutos. Daí sai o encolhimento:
   nota_encolhida = nota_centrada x minutos / (minutos + M).
3. Validação (sem olhar o futuro): para jogadores de até 21 anos com 450+ minutos na temporada t (2015-2024),
   - nível na temporada t+2 (se ainda jogando A ou B);
   - chance de virar titular da Série A (1.500+ minutos na A em t+1 ou t+2).
   Compara a nota crua, a nota ajustada (centrada, convertida, encolhida), os minutos e o modelo que junta tudo
   com a idade, sempre com o modelo estimado sem a temporada testada.
4. Radar 2026: os jovens de até 21 anos com 450+ minutos, com a projeção do modelo; e o radar de 2025 contra o que
   aconteceu em 2026 (inclui as ligas estrangeiras da base).

Uso: python analises/promessas/analise.py [saida.json]
"""
import collections
import datetime
import json
import math
import os
import sys

import duckdb
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
BANCO = os.environ.get('DBT_DUCKDB_PATH', os.path.join(AQUI, '..', '..', 'futebol.duckdb'))
MIN_MINUTOS = 450
IDADE_MAX = 21
TITULAR = 1500
ULTIMA = 2026
rng = np.random.default_rng(1921)

NOMES = {}


def carregar(con):
    """Jogador x liga x temporada (soma dos clubes na mesma liga)."""
    q = """
    select f.jogador_id, f.liga_id, f.temporada, any_value(f.nome) nome, arg_max(f.posicao, f.minutos) pos,
           max(f.idade_na_temporada) idade, sum(f.minutos) mins,
           sum(f.rating * f.minutos) / sum(case when f.rating is not null then f.minutos end) r,
           sum(f.gols) gols, sum(f.assistencias) assist, arg_max(f.time_id, f.minutos) time_id, arg_max(f.time, f.minutos) time,
           sum(f.jogos) jogos, sum(f.jogos_titular) titular
    from core.fct_jogador_temporada f
    where f.minutos > 0
    group by 1, 2, 3
    """
    cols = ['j', 'l', 't', 'nome', 'pos', 'idade', 'mins', 'r', 'gols', 'assist', 'time_id', 'time', 'jogos', 'titular']
    linhas = [dict(zip(cols, x)) for x in con.sql(q).fetchall()]
    for x in linhas:
        x['nome'], x['time'] = consertar(x['nome']), consertar(x['time'])
    return linhas


def consertar(s):
    """Alguns nomes da origem vêm com UTF-8 lido como Latin-1 ("JoÃ£o")."""
    if s and ('Ã' in s or 'Â' in s):
        try:
            return s.encode('latin-1').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def logistica(X, y, l2=1e-3, it=50):
    X = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ b))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + l2 * np.eye(len(b))
        b += np.linalg.solve(H, X.T @ (y - p) - l2 * b)
    return b


def prob(b, X):
    return 1 / (1 + np.exp(-(b[0] + np.asarray(X) @ b[1:])))


def auc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, bool)
    ordem = np.argsort(s)
    rank = np.empty(len(s)); rank[ordem] = np.arange(1, len(s) + 1)
    # empates: rank médio
    for v in np.unique(s):
        m = s == v
        if m.sum() > 1: rank[m] = rank[m].mean()
    n1, n0 = y.sum(), (~y).sum()
    return float((rank[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    con = duckdb.connect(BANCO, read_only=True)
    for tid, nome in con.sql('select time_id, nome_exibicao from referencia.nomes_exibicao').fetchall():
        NOMES[tid] = nome
    ligas = {l: (n, p) for l, n, p in con.sql('select liga_id, liga, pais from core.dim_ligas').fetchall()}
    todas = carregar(con)

    # ---------- 1. escala ----------
    br = [x for x in todas if x['l'] in (71, 72) and x['r'] is not None and x['idade'] is not None and x['mins'] >= MIN_MINUTOS]
    grupos = collections.defaultdict(list)
    for x in br: grupos[(x['l'], x['t'], x['pos'])].append(x)
    media = {k: np.average([x['r'] for x in v], weights=[x['mins'] for x in v]) for k, v in grupos.items()}
    media_liga = {}
    for (l, t, p), v in grupos.items():
        media_liga.setdefault((l, t), []).extend(v)
    media_liga = {k: float(np.average([x['r'] for x in v], weights=[x['mins'] for x in v])) for k, v in media_liga.items()}
    for x in br: x['zc'] = x['r'] - media[(x['l'], x['t'], x['pos'])]
    idx = {(x['j'], x['l'], x['t']): x for x in br}
    ida = [idx[(j, 71, t + 1)]['zc'] - x['zc'] for (j, l, t), x in idx.items() if l == 72 and (j, 71, t + 1) in idx]
    volta = [idx[(j, 71, t - 1)]['zc'] - x['zc'] for (j, l, t), x in idx.items() if l == 72 and (j, 71, t - 1) in idx]
    conv_b = (np.mean(ida) + np.mean(volta)) / 2
    print(f'conversão B->A: {conv_b:.3f} (ida {np.mean(ida):.3f} n={len(ida)}, volta {np.mean(volta):.3f} n={len(volta)})')

    # jogador x temporada na escala da Série A (junta A e B pelos minutos)
    pt = collections.defaultdict(list)
    for x in br: pt[(x['j'], x['t'])].append(x)
    P = {}
    for k, v in pt.items():
        w = np.array([x['mins'] for x in v], float)
        z = np.average([x['zc'] + (conv_b if x['l'] == 72 else 0) for x in v], weights=w)
        princ = max(v, key=lambda x: x['mins'])
        P[k] = dict(z=float(z), mins=int(w.sum()), idade=princ['idade'], pos=princ['pos'], liga=princ['l'], nome=princ['nome'],
                    time_id=princ['time_id'], time=princ['time'], r=float(np.average([x['r'] for x in v], weights=w)),
                    gols=sum(x['gols'] for x in v), assist=sum(x['assist'] for x in v),
                    mins_a=sum(x['mins'] for x in v if x['l'] == 71))
    # minutos na Série A, com qualquer nota (para o desfecho "titular")
    mins_a = collections.defaultdict(int)
    for x in todas:
        if x['l'] == 71: mins_a[(x['j'], x['t'])] += x['mins']

    # ---------- 2. ruído ----------
    pares = np.array([(P[(j, t)]['mins'], P[(j, t)]['z'], P[(j, t + 1)]['z']) for (j, t) in P
                      if (j, t + 1) in P and P[(j, t + 1)]['mins'] >= 1350])
    faixas = [450, 900, 1350, 1800, 2400, 5000]
    pers = []
    for lo, hi in zip(faixas, faixas[1:]):
        s = pares[(pares[:, 0] >= lo) & (pares[:, 0] < hi)]
        pers.append(dict(de=lo, ate=hi, n=len(s), minutos_medios=float(s[:, 0].mean()), repete=float(np.polyfit(s[:, 1], s[:, 2], 1)[0])))
    melhor = None
    for M in range(0, 3001, 25):
        for rho in np.arange(0.30, 0.90, 0.005):
            err = sum(f['n'] * (rho * f['minutos_medios'] / (f['minutos_medios'] + M) - f['repete']) ** 2 for f in pers)
            if melhor is None or err < melhor[0]: melhor = (err, M, float(rho))
    _, M, rho = melhor
    print(f'ruído: M = {M} minutos, persistência = {rho:.3f}')
    for f in pers: print(f"  {f['de']}-{f['ate']}: repete {f['repete']:.3f} (modelo {rho * f['minutos_medios'] / (f['minutos_medios'] + M):.3f}, n={f['n']})")
    for v in P.values(): v['enc'] = v['z'] * v['mins'] / (v['mins'] + M)

    # curva de idade (todas as posições de linha, escala A centrada) e evolução de um ano para o outro
    curva = []
    for a in range(17, 37):
        v = [p for p in P.values() if p['idade'] == a and p['pos'] != 'Goleiro']
        d = [P[(j, t + 1)]['z'] - p['z'] for (j, t), p in P.items() if p['idade'] == a and (j, t + 1) in P]
        curva.append(dict(idade=a, n=len(v), nivel=float(np.average([p['z'] for p in v], weights=[p['mins'] for p in v])),
                          evolucao=float(np.mean(d)) if len(d) >= 20 else None, n_evolucao=len(d)))

    # ---------- 3. validação ----------
    def feat(p):
        return [p['enc'], p['idade'] - 19, math.log(p['mins'] / 1500), 1.0 if p['liga'] == 72 else 0.0]

    base = []
    for (j, t), p in P.items():
        if p['idade'] > IDADE_MAX or t > ULTIMA - 2: continue
        fut2 = P.get((j, t + 2))
        tit = max(mins_a.get((j, t + 1), 0), mins_a.get((j, t + 2), 0)) >= TITULAR
        base.append(dict(j=j, t=t, p=p, y_nivel=fut2['z'] if fut2 else None, y_tit=tit, ja_tit=mins_a.get((j, t), 0) >= TITULAR))
    print(f'base de validação: {len(base)} jovens-temporada, {sum(b["y_tit"] for b in base)} viraram titulares da A')

    temporadas = sorted({b['t'] for b in base})
    prev_nivel, prev_tit = {}, {}
    coef_por_temp = []
    for t in temporadas:
        treino = [b for b in base if b['t'] != t]
        tn = [b for b in treino if b['y_nivel'] is not None]
        X = np.array([feat(b['p']) for b in tn]); y = np.array([b['y_nivel'] for b in tn])
        bn = np.linalg.lstsq(np.column_stack([np.ones(len(X)), X]), y, rcond=None)[0]
        Xt = np.array([feat(b['p']) for b in treino]); yt = np.array([b['y_tit'] for b in treino], float)
        bt = logistica(Xt, yt)
        coef_por_temp.append(bt)
        for i, b in enumerate(base):
            if b['t'] == t:
                f = np.array(feat(b['p']))
                prev_nivel[i] = float(bn[0] + f @ bn[1:]); prev_tit[i] = float(prob(bt, f[None, :])[0])

    def comparar(sub, nome):
        ii = [i for i, b in enumerate(base) if sub(b)]
        yn = [(i, base[i]['y_nivel']) for i in ii if base[i]['y_nivel'] is not None]
        res = dict(grupo=nome, n=len(ii), n_nivel=len(yn), taxa_titular=float(np.mean([base[i]['y_tit'] for i in ii])))
        cands = {'nota_crua': lambda b, i: b['p']['r'], 'nota_ajustada': lambda b, i: b['p']['enc'], 'minutos': lambda b, i: b['p']['mins'],
                 'idade': lambda b, i: -b['p']['idade'], 'modelo': None}
        res['correlacao_nivel'], res['auc_titular'] = {}, {}
        for k, fn in cands.items():
            sn = [prev_nivel[i] if fn is None else fn(base[i], i) for i, _ in yn]
            res['correlacao_nivel'][k] = float(np.corrcoef(sn, [v for _, v in yn])[0, 1])
            st = [prev_tit[i] if fn is None else fn(base[i], i) for i in ii]
            res['auc_titular'][k] = auc(st, [base[i]['y_tit'] for i in ii])
        # incerteza do modelo vs nota crua no AUC (bootstrap por jogador)
        jog = sorted({base[i]['j'] for i in ii}); por = collections.defaultdict(list)
        for i in ii: por[base[i]['j']].append(i)
        difs = []
        for _ in range(300):
            amostra = [k for j in rng.choice(jog, len(jog)) for k in por[j]]
            y = [base[k]['y_tit'] for k in amostra]
            difs.append(auc([prev_tit[k] for k in amostra], y) - auc([base[k]['p']['r'] for k in amostra], y))
        res['auc_modelo_menos_nota_crua'] = [float(np.percentile(difs, 5)), float(np.percentile(difs, 95))]
        return res

    validacao = [comparar(lambda b: True, 'Todos os jovens'), comparar(lambda b: not b['ja_tit'], 'Ainda não titulares da A')]
    for v in validacao:
        print(v['grupo'], v['n'], 'taxa', round(v['taxa_titular'], 3))
        print('   corr nível t+2:', {k: round(x, 3) for k, x in v['correlacao_nivel'].items()}, 'n', v['n_nivel'])
        print('   AUC titular   :', {k: round(x, 3) for k, x in v['auc_titular'].items()}, [round(x, 3) for x in v['auc_modelo_menos_nota_crua']])

    # calibração (decis da probabilidade prevista)
    ii = sorted(prev_tit, key=lambda i: prev_tit[i])
    calib = []
    for parte in np.array_split(np.array(ii), 5):
        calib.append(dict(prevista=float(np.mean([prev_tit[i] for i in parte])), real=float(np.mean([base[i]['y_tit'] for i in parte])), n=len(parte)))
    print('calibração:', [(round(c['prevista'], 2), round(c['real'], 2)) for c in calib])

    # modelo final com todas as temporadas
    tn = [b for b in base if b['y_nivel'] is not None]
    X = np.array([feat(b['p']) for b in tn]); y = np.array([b['y_nivel'] for b in tn])
    bn = np.linalg.lstsq(np.column_stack([np.ones(len(X)), X]), y, rcond=None)[0]
    bt = logistica(np.array([feat(b['p']) for b in base]), np.array([b['y_tit'] for b in base], float))
    nomes_coef = ['constante', 'nota_ajustada', 'idade_menos_19', 'log_minutos_sobre_1500', 'serie_b']
    print('coef nível:', dict(zip(nomes_coef, np.round(bn, 3))))
    print('coef titular:', dict(zip(nomes_coef, np.round(bt, 3))))
    # efeitos legíveis: probabilidade para um jogador típico variando um fator
    tipico = dict(enc=0.0, idade=19, mins=1200, liga=71)
    def p_de(**kw):
        d = dict(tipico, **kw)
        return float(prob(bt, np.array([[d['enc'], d['idade'] - 19, math.log(d['mins'] / 1500), 1.0 if d['liga'] == 72 else 0.0]]))[0])
    efeitos = dict(
        tipico=p_de(),
        nota=[dict(rotulo=f'{v:+.2f}'.replace('.', ','), valor=v, p=p_de(enc=v)) for v in (-0.2, -0.1, 0, 0.1, 0.2)],
        idade=[dict(rotulo=f'{a} anos', valor=a, p=p_de(idade=a)) for a in (17, 18, 19, 20, 21)],
        minutos=[dict(rotulo=f'{m:,}'.replace(',', '.') + ' min', valor=m, p=p_de(mins=m)) for m in (500, 900, 1500, 2200, 3000)],
        serie_b=p_de(liga=72))
    print('efeitos:', json.dumps(efeitos, ensure_ascii=False)[:600])

    # passagem de cada jogador pelo clube em 2026, jogo a jogo (notas_partida): titular = começou jogando em pelo menos
    # metade dos jogos do clube entre a primeira e a última partida dele; quem parou de jogar bem antes do fim da
    # temporada (venda no meio do ano, lesão longa) fica marcado com a data do último jogo.
    passagem = {}
    jp = con.sql(f"""select jogador_id, time_id, liga_id, data, partida_id, titular from staging.stg_apif__notas_partida
                     where temporada = {ULTIMA} and liga_id in (71, 72)""").fetchall()
    jogos_time = collections.defaultdict(set)
    fim_liga = {}
    por_jt = collections.defaultdict(list)
    for j, tid, l, d, pid, tit in jp:
        jogos_time[tid].add((d, pid))
        fim_liga[l] = max(fim_liga.get(l, d), d)
        por_jt[(j, tid, l)].append((d, tit))
    for (j, tid, l), v in por_jt.items():
        ini, fim = min(d for d, _ in v), max(d for d, _ in v)
        n_time = sum(1 for d, _ in jogos_time[tid] if ini <= d <= fim)
        inicios = sum(t for _, t in v)
        parou = (fim_liga[l] - fim).days > 45
        passagem[(j, tid)] = dict(jogos_time=n_time, inicios=inicios, titular=inicios >= 0.5 * n_time and inicios >= 8,
                                  ultimo_jogo=fim.isoformat() if parou else None)

    # ---------- 4. radar ----------
    def nome_time(p):
        return NOMES.get(p['time_id'], p['time'])

    def jovem(j, t, p):
        f = np.array(feat(p))
        return dict(id=j, nome=p['nome'], time=nome_time(p), liga='A' if p['liga'] == 71 else 'B', posicao=p['pos'], idade=p['idade'],
                    minutos=p['mins'], gols=p['gols'], assist=p['assist'], nota=round(p['r'], 2),
                    nota_ajustada=round(p['enc'], 3), nivel_previsto=round(float(bn[0] + f @ bn[1:]), 3),
                    chance_titular=round(float(prob(bt, f[None, :])[0]), 3),
                    ja_titular=mins_a.get((j, t), 0) >= TITULAR or (t == ULTIMA and p['liga'] == 71 and passagem.get((j, p['time_id']), {}).get('titular', False)))

    radar = sorted([jovem(j, t, p) for (j, t), p in P.items() if t == ULTIMA and p['idade'] <= IDADE_MAX],
                   key=lambda x: -x['chance_titular'])
    print(f'radar {ULTIMA}: {len(radar)} jovens')
    for x in radar[:15]: print('  ', x['nome'], x['time'], x['liga'], x['posicao'], x['idade'], x['minutos'], x['nota'], x['nota_ajustada'], x['nivel_previsto'], x['chance_titular'])

    # radar do ano anterior x o que aconteceu (com ligas estrangeiras da base)
    onde = collections.defaultdict(list)
    for x in todas:
        if x['t'] == ULTIMA: onde[x['j']].append(x)
    anterior = sorted([jovem(j, t, p) for (j, t), p in P.items() if t == ULTIMA - 1 and p['idade'] <= IDADE_MAX],
                      key=lambda x: -x['chance_titular'])
    for x in anterior:
        v = onde.get(x['id'], [])
        if not v:
            x['depois'] = dict(situacao='fora da base', texto='Não aparece nas ligas da base em 2026 (vendido para fora delas, ou sem jogar)')
            continue
        principal = max(v, key=lambda y: y['mins'])
        tot = sum(y['mins'] for y in v)
        if principal['l'] in (71, 72):
            p2 = P.get((x['id'], ULTIMA))
            x['depois'] = dict(situacao='Série ' + ('A' if principal['l'] == 71 else 'B'), time=NOMES.get(principal['time_id'], principal['time']),
                               minutos=tot, nota_ajustada=round(p2['z'], 3) if p2 else None)
            x['depois'].update(passagem.get((x['id'], principal['time_id']), {}))
        else:
            n, pais = ligas.get(principal['l'], ('?', '?'))
            x['depois'] = dict(situacao='exterior', time=principal['time'], liga=f'{n} ({pais})', minutos=tot)

    def resumo(lista):
        c = collections.Counter()
        for x in lista:
            d = x['depois']
            if d['situacao'] == 'Série A': c['titular A' if d.get('titular', d['minutos'] >= TITULAR) else 'reserva A'] += 1
            else: c[d['situacao']] += 1
        return dict(c)
    print('top 20 de 2025 em 2026:', resumo(anterior[:20]), '| resto:', resumo(anterior[20:]))

    dados = dict(
        gerado_em=datetime.date.today().isoformat(), temporada=ULTIMA, minutos_minimos=MIN_MINUTOS, idade_maxima=IDADE_MAX, titular_minutos=TITULAR,
        escala=dict(conversao_serie_b=round(float(conv_b), 3), n_ida=len(ida), n_volta=len(volta),
                    media_liga=[dict(liga='A' if l == 71 else 'B', temporada=t, media=round(v, 3)) for (l, t), v in sorted(media_liga.items())]),
        ruido=dict(M=M, persistencia=round(rho, 3), faixas=pers),
        curva_idade=curva,
        validacao=dict(n=len(base), temporadas=[temporadas[0], temporadas[-1]], comparacao=validacao, calibracao=calib,
                       coef_nivel=dict(zip(nomes_coef, map(float, bn))), coef_titular=dict(zip(nomes_coef, map(float, bt))), efeitos=efeitos),
        radar=radar,
        radar_anterior=dict(temporada=ULTIMA - 1, jogadores=anterior, resumo_top20=resumo(anterior[:20]), resumo_resto=resumo(anterior[20:])),
    )
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, separators=(',', ':'))
    print('->', saida, os.path.getsize(saida) // 1024, 'KB')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
