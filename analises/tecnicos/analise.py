"""Efeito da troca de técnico na Série A (2020-2026): melhora de verdade ou volta à média?

Dados:
  - jogos: core.fct_partidas (Transfermarkt), com data, mandante, visitante e placar;
  - técnicos: dados/tecnicos_tm.csv (coleta/coletar_tecnicos_tm.py no fut_data), passagens com início e fim.

Técnico de cada jogo: a passagem do clube que cobre a data. Passagens com 0 jogos são ignoradas; se duas se
sobrepõem, vale a mais curta (a mais específica); jogo sem passagem vira "interino (sem registro)".

Troca: primeiro jogo de um técnico novo na mesma temporada, quando o anterior tinha dirigido pelo menos 5 jogos
seguidos na Série A daquele ano. Um interino seguido do contratado conta como uma troca só.

Efeito: pontos nos K jogos depois da troca, comparados com os de times de CONTROLE, que tinham a mesma pontuação
nos K jogos anteriores e não trocaram de técnico. A diferença simples "depois - antes" mistura o efeito do técnico
com a volta natural à média de quem estava em fase ruim; o controle separa as duas coisas.

Uso: python analises/tecnicos/analise.py [saida.json]
"""
import collections
import csv
import datetime
import json
import os
import sys

import duckdb
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
DADOS = os.environ.get('FUT_DADOS', os.path.join(AQUI, '..', '..', 'dados'))
BANCO = os.environ.get('DBT_DUCKDB_PATH', os.path.join(AQUI, '..', '..', 'futebol.duckdb'))
MIN_JOGOS_ANTERIOR = 5
JANELAS = (5, 10)
INTERINO = 'Interino (sem registro)'
rng = np.random.default_rng(1921)


def carregar_tecnicos():
    hoje = datetime.date.today().isoformat()
    tec = collections.defaultdict(list)
    with open(os.path.join(DADOS, 'tecnicos_tm.csv'), encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if int(r['jogos']) > 0 and r['inicio']:
                r['fim_efetivo'] = r['fim'] or hoje
                tec[r['clube']].append(r)
    return tec


def tecnico_em(passagens, data):
    cand = [p for p in passagens if p['inicio'] <= data <= p['fim_efetivo']]
    if not cand:
        return INTERINO, None
    p = min(cand, key=lambda p: (datetime.date.fromisoformat(p['fim_efetivo']) - datetime.date.fromisoformat(p['inicio'])).days)
    return p['tecnico'], p['tecnico_id']


def carregar_jogos(tec):
    con = duckdb.connect(BANCO, read_only=True)
    linhas = con.sql("""select temporada, data_jogo::varchar, mandante_tm, visitante_tm, gols_mandante, gols_visitante
                        from core.fct_partidas order by data_jogo""").fetchall()
    por_time = collections.defaultdict(list)
    for t, d, m, v, gm, gv in linhas:
        for casa, time, adv, gp, gc in ((True, m, v, gm, gv), (False, v, m, gv, gm)):
            nome, tid = tecnico_em(tec[time], d)
            por_time[(time, t)].append({'data': d, 'casa': casa, 'adversario': adv, 'gp': gp, 'gc': gc,
                                        'pontos': 3 if gp > gc else 1 if gp == gc else 0, 'tecnico': nome, 'tecnico_id': tid})
    return por_time


def esperados(por_time):
    """Pontos esperados de cada jogo pelo mando e pela força do adversário (aproveitamento dele na temporada,
    sem contar o próprio jogo). Corrige trocas que coincidem com tabela fácil ou difícil."""
    ppg = {}
    for (time, t), js in por_time.items():
        ppg[(time, t)] = (sum(j['pontos'] for j in js), len(js))
    pares = []
    for (time, t), js in por_time.items():
        for j in js:
            s, n = ppg[(j['adversario'], t)]
            pa = 3 if j['gc'] > j['gp'] else 1 if j['gc'] == j['gp'] else 0
            j['forca_adv'] = (s - pa) / (n - 1)
            pares.append((j['casa'], j['forca_adv'], j['pontos']))
    # regressão linear simples por mando: pontos ~ a + b * força do adversário
    coefs = {}
    for casa in (True, False):
        x = np.array([p[1] for p in pares if p[0] == casa])
        y = np.array([p[2] for p in pares if p[0] == casa], dtype=float)
        coefs[casa] = np.polyfit(x, y, 1)
    for js in por_time.values():
        for j in js:
            j['esperado'] = float(np.polyval(coefs[j['casa']], j['forca_adv']))
    return {('casa' if c else 'fora'): [round(float(v), 3) for v in coefs[c]] for c in coefs}


def trocas(por_time):
    eventos = []
    for (time, t), js in por_time.items():
        # sequências de jogos com o mesmo técnico
        runs = []
        for i, j in enumerate(js):
            if runs and runs[-1]['tecnico'] == j['tecnico']:
                runs[-1]['fim'] = i
            else:
                runs.append({'tecnico': j['tecnico'], 'ini': i, 'fim': i})
        for r_ant, r in zip(runs, runs[1:]):
            n_ant = r_ant['fim'] - r_ant['ini'] + 1
            if n_ant < MIN_JOGOS_ANTERIOR:
                continue  # o anterior era interino ou passagem relâmpago: a troca já foi contada
            seguintes = [x['tecnico'] for x in runs if x['ini'] >= r['ini']][:2]
            i = r['ini']
            ev = {'time': time, 'temporada': t, 'indice': i, 'data': js[i]['data'], 'jogo_n': i + 1, 'saiu': r_ant['tecnico'],
                  'jogos_saiu': n_ant, 'entrou': r['tecnico'], 'depois': seguintes[1] if r['fim'] - r['ini'] + 1 < MIN_JOGOS_ANTERIOR and len(seguintes) > 1 else None}
            eventos.append(ev)
    return eventos


def janela(js, i, k, campo):
    return sum(j[campo] for j in js[i:i + k]) if 0 <= i and i + k <= len(js) else None


MIN_JOGOS_PREVIOS = 3


def amostra(js, i, k):
    """Variáveis de um ponto (time, jogo i): pontos nos k anteriores, força (aproveitamento antes disso,
    só com jogos passados), tabela dos k seguintes e pontos nos k seguintes."""
    if i - k < MIN_JOGOS_PREVIOS or i + k > len(js):
        return None
    previos = js[:i - k]
    return {'antes': janela(js, i - k, k, 'pontos'), 'forca': sum(j['pontos'] for j in previos) / len(previos),
            'esp_depois': janela(js, i, k, 'esperado'), 'depois': janela(js, i, k, 'pontos')}


def efeito(por_time, eventos, k):
    marcados = collections.defaultdict(set)
    for e in eventos:
        marcados[(e['time'], e['temporada'])].add(e['indice'])
    # controle: todo ponto (time, jogo i) sem troca entre i-k e i+k-1
    ctrl = []
    for chave, js in por_time.items():
        for i in range(len(js)):
            if any(i - k < m < i + k for m in marcados[chave]):
                continue
            a = amostra(js, i, k)
            if a:
                ctrl.append(a)
    X = np.array([[1, c['antes'], c['forca'], c['esp_depois']] for c in ctrl])
    y = np.array([c['depois'] for c in ctrl], dtype=float)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    res = []
    for e in eventos:
        js = por_time[(e['time'], e['temporada'])]
        a = amostra(js, e['indice'], k)
        if not a:
            continue
        previsto = float(beta @ [1, a['antes'], a['forca'], a['esp_depois']])
        so_forma = [c['depois'] for c in ctrl if c['antes'] == a['antes']]
        res.append({**e, 'antes': a['antes'], 'depois': a['depois'], 'forca': round(a['forca'], 2),
                    'controle_forma': round(float(np.mean(so_forma)), 2) if so_forma else None,
                    'controle_ajustado': round(previsto, 2), 'esperado_depois': round(a['esp_depois'], 2)})
    dif = np.array([r['depois'] - r['antes'] for r in res], dtype=float)
    ef = np.array([r['depois'] - r['controle_ajustado'] for r in res])
    ef_forma = np.array([r['depois'] - r['controle_forma'] for r in res if r['controle_forma'] is not None])
    boots = [ef[rng.integers(0, len(ef), len(ef))].mean() for _ in range(4000)]
    return res, {
        'k': k, 'n': len(res), 'n_controle': len(ctrl), 'coef_controle': [round(float(b), 3) for b in beta],
        'antes': round(float(np.mean([r['antes'] for r in res])), 2),
        'depois': round(float(np.mean([r['depois'] for r in res])), 2),
        'controle': round(float(np.mean([r['controle_ajustado'] for r in res])), 2),
        'forca_media': round(float(np.mean([r['forca'] for r in res])), 2),
        'forca_media_controle': round(float(np.mean([c['forca'] for c in ctrl])), 2),
        'melhora_bruta': round(float(dif.mean()), 2),
        'volta_a_media': round(float(np.mean([r['controle_ajustado'] - r['antes'] for r in res])), 2),
        'efeito': round(float(ef.mean()), 2), 'ic90': [round(float(np.percentile(boots, 5)), 2), round(float(np.percentile(boots, 95)), 2)],
        'efeito_so_forma': round(float(ef_forma.mean()), 2),
        'pct_melhorou': round(float((dif > 0).mean()), 3), 'pct_acima_controle': round(float((ef > 0).mean()), 3),
    }


def robustez(por_time, eventos, k=5):
    """Placebo (times em má fase que não trocaram: o método deve dar ~0), controle com uma categoria por pontuação
    anterior, pareamento por vizinhos e separação das trocas com e sem interino."""
    marcados = collections.defaultdict(set)
    for e in eventos:
        marcados[(e['time'], e['temporada'])].add(e['indice'])
    ctrl, trat = [], []
    for chave, js in por_time.items():
        for i in range(len(js)):
            if not any(i - k < m < i + k for m in marcados[chave]):
                a = amostra(js, i, k)
                if a:
                    ctrl.append(a)
    for e in eventos:
        a = amostra(por_time[(e['time'], e['temporada'])], e['indice'], k)
        if a:
            a['interino'] = e['depois'] is not None or e['entrou'] == INTERINO
            trat.append(a)

    def X(rows, dummies):
        if dummies:
            return np.array([[1, r['forca'], r['esp_depois']] + [1.0 * (r['antes'] == v) for v in range(1, 16)] for r in rows])
        return np.array([[1, r['antes'], r['forca'], r['esp_depois']] for r in rows])

    y = np.array([c['depois'] for c in ctrl], dtype=float)
    plac = [c for c in ctrl if c['antes'] <= 6]
    out = {}
    for nome, dum in (('linear', False), ('categorias', True)):
        b = np.linalg.lstsq(X(ctrl, dum), y, rcond=None)[0]
        ef = np.array([r['depois'] for r in trat]) - X(trat, dum) @ b
        pe = np.array([c['depois'] for c in plac]) - X(plac, dum) @ b
        inter = np.array([r['interino'] for r in trat])
        out[nome] = {'efeito': round(float(ef.mean()), 2), 'placebo': round(float(pe.mean()), 2), 'n_placebo': len(plac),
                     'com_interino': round(float(ef[inter].mean()), 2), 'n_com_interino': int(inter.sum()),
                     'direto': round(float(ef[~inter].mean()), 2), 'n_direto': int((~inter).sum())}
    C = np.array([[c['antes'], c['forca'], c['esp_depois'], c['depois']] for c in ctrl])
    ef = []
    for r in trat:
        m = C[C[:, 0] == r['antes']]
        d = np.hypot((m[:, 1] - r['forca']) / 0.3, (m[:, 2] - r['esp_depois']) / 1.0)
        ef.append(r['depois'] - m[np.argsort(d)[:20], 3].mean())
    out['pareamento'] = round(float(np.mean(ef)), 2)
    return out


def curva(por_time, eventos, raio=10):
    """Aproveitamento médio jogo a jogo, de 10 antes a 10 depois da troca (só trocas com janela completa)."""
    tr = collections.defaultdict(list)
    for e in eventos:
        js = por_time[(e['time'], e['temporada'])]
        if e['indice'] - raio < 0 or e['indice'] + raio > len(js):
            continue
        for d in range(-raio, raio):
            j = js[e['indice'] + d]
            tr[d].append((j['pontos'], j['esperado']))
    return [{'rel': d, 'pontos': round(float(np.mean([x[0] for x in tr[d]])), 3), 'esperado': round(float(np.mean([x[1] for x in tr[d]])), 3),
             'n': len(tr[d])} for d in sorted(tr)]


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    tec = carregar_tecnicos()
    por_time = carregar_jogos(tec)
    coefs = esperados(por_time)
    eventos = trocas(por_time)

    sem_registro = sum(1 for js in por_time.values() for j in js if j['tecnico'] == INTERINO)
    print(f'jogos-time: {sum(len(js) for js in por_time.values())}, sem técnico registrado: {sem_registro}')
    print(f'trocas: {len(eventos)}')
    resultados = {}
    lista = None
    for k in JANELAS:
        res, resumo = efeito(por_time, eventos, k)
        resultados[k] = resumo
        print(resumo)
        if k == JANELAS[0]:
            lista = res

    rob = robustez(por_time, eventos)
    print('robustez:', rob)
    por_temporada = collections.Counter(e['temporada'] for e in eventos)
    tecnicos_por_clube = collections.defaultdict(lambda: collections.defaultdict(set))
    for (time, t), js in por_time.items():
        for j in js:
            if j['tecnico'] != INTERINO:
                tecnicos_por_clube[time][t].add(j['tecnico'])
    clubes = []
    for time, anos in tecnicos_por_clube.items():
        tr = [e for e in eventos if e['time'] == time]
        clubes.append({'time': time, 'temporadas': len(anos), 'trocas': len(tr),
                       'tecnicos': len(set().union(*anos.values())), 'por_temporada': {t: len(s) for t, s in sorted(anos.items())}})
    clubes.sort(key=lambda c: (-c['trocas'] / c['temporadas'], c['time']))

    # sequência de técnicos de cada clube por temporada (para a linha do tempo)
    linha = []
    for (time, t), js in sorted(por_time.items()):
        runs = []
        for i, j in enumerate(js):
            if runs and runs[-1]['tecnico'] == j['tecnico']:
                runs[-1]['jogos'] += 1
                runs[-1]['pontos'] += j['pontos']
            else:
                runs.append({'tecnico': j['tecnico'], 'de': i + 1, 'jogos': 1, 'pontos': j['pontos'], 'data': j['data']})
        linha.append({'time': time, 'temporada': t, 'passagens': runs})

    resultado = {
        'gerado_em': datetime.date.today().isoformat(), 'fonte': 'Transfermarkt (jogos e histórico de técnicos), Série A 2020-2026',
        'min_jogos_anterior': MIN_JOGOS_ANTERIOR, 'coef_esperado': coefs, 'sem_registro': sem_registro,
        'resumo': resultados, 'trocas_por_temporada': dict(sorted(por_temporada.items())),
        'robustez': rob,
        'curva': curva(por_time, eventos), 'trocas': lista, 'clubes': clubes, 'linha_do_tempo': linha,
    }
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(resultado, f, ensure_ascii=False, separators=(',', ':'))
    print('salvo', saida)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
