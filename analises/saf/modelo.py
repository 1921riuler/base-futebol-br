"""Finanças x desempenho: quanto o gasto com futebol explica os pontos, e quem rende acima ou abaixo do que gasta.

Modelo: pontos = a + b * log2(custo relativo), em que custo relativo é o custo com futebol do clube dividido
pela mediana dos clubes da mesma Série A com dados. A razão elimina inflação e o crescimento do mercado.
O resíduo (pontos reais menos esperados) é a eficiência do clube na temporada.

Validações, sem olhar o futuro:
  1. deixar uma temporada de fora (2020-2025): ajusta nas outras e prevê a escondida;
  2. 2026: ajusta "custo do ano anterior -> pontos" em 2021-2025 e prevê 2026 só com o custo de 2025.

Uso: python analises/saf/modelo.py [saida.json]
"""
import csv
import datetime
import json
import os
import sys

import duckdb
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
BANCO = os.environ.get('DBT_DUCKDB_PATH', os.path.join(AQUI, '..', '..', 'futebol.duckdb'))
TEMPORADAS = list(range(2020, 2026))
N_BOOT = 2000
rng = np.random.default_rng(1921)


def ler_csv(nome):
    with open(os.path.join(AQUI, nome), encoding='utf-8') as f:
        return list(csv.DictReader(f))


def num(v):
    return float(v) if v not in ('', None) else None


def carregar():
    fin = {(r['clube'], int(r['ano'])): {k: num(r[k]) for k in ('receita', 'custos_futebol', 'resultado', 'divida')}
           for r in ler_csv('financas_sportsvalue.csv')}
    clubes = {r['clube']: r for r in ler_csv('clubes.csv')}
    con = duckdb.connect(BANCO, read_only=True)
    tab = con.sql('select temporada, time_tm, pontos::int, posicao::int from analise.classificacao_calculada').fetchall()
    pontos = {(t, c): (p, pos) for t, c, p, pos in tab}
    return fin, clubes, pontos


def natureza_na_temporada(info, temporada):
    if info['natureza'] == 'SAF':
        return 'SAF' if temporada >= int(info['primeira_temporada_saf']) else 'associativo'
    return info['natureza']


def montar_painel(fin, clubes, pontos, defasagem=0):
    """Linhas clube-temporada da Série A com custo do ano (temporada - defasagem)."""
    linhas = []
    for (t, c), (p, pos) in pontos.items():
        f = fin.get((c, t - defasagem))
        if not f or not f['custos_futebol']:
            continue
        linhas.append({'temporada': t, 'clube': c, 'pontos': p, 'posicao': pos, 'custo': f['custos_futebol'],
                       'receita': f['receita'], 'natureza': natureza_na_temporada(clubes[c], t)})
    for t in {l['temporada'] for l in linhas}:
        grupo = [l for l in linhas if l['temporada'] == t]
        med_c = np.median([l['custo'] for l in grupo])
        med_r = np.median([l['receita'] for l in grupo])
        for l in grupo:
            l['x_custo'] = np.log2(l['custo'] / med_c)
            l['x_receita'] = np.log2(l['receita'] / med_r)
            l['mediana_custo'] = med_c
    return linhas


def ajustar(linhas, var='x_custo'):
    x = np.array([l[var] for l in linhas])
    y = np.array([l['pontos'] for l in linhas], dtype=float)
    b, a = np.polyfit(x, y, 1)
    return a, b


def r2(linhas, a, b, var='x_custo'):
    y = np.array([l['pontos'] for l in linhas], dtype=float)
    p = a + b * np.array([l[var] for l in linhas])
    return 1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum()


def deixar_temporada_fora(painel, var):
    erros, erros_ing = [], []
    for t in TEMPORADAS:
        treino = [l for l in painel if l['temporada'] != t]
        teste = [l for l in painel if l['temporada'] == t]
        a, b = ajustar(treino, var)
        media = np.mean([l['pontos'] for l in treino])
        erros += [abs(l['pontos'] - (a + b * l[var])) for l in teste]
        erros_ing += [abs(l['pontos'] - media) for l in teste]
    return float(np.mean(erros)), float(np.mean(erros_ing)), len(erros)


def validar_2026(fin, clubes, pontos):
    painel = montar_painel(fin, clubes, pontos, defasagem=1)
    treino = [l for l in painel if 2021 <= l['temporada'] <= 2025]
    teste = [l for l in painel if l['temporada'] == 2026]
    a, b = ajustar(treino)
    anterior = {(c, t): p for (t, c), (p, _) in pontos.items()}
    media = np.mean([l['pontos'] for l in treino])
    linhas = []
    for l in teste:
        esp = a + b * l['x_custo']
        linhas.append({'clube': l['clube'], 'custo_2025': l['custo'], 'pontos': l['pontos'], 'esperado': round(esp, 1),
                       'diferenca': round(l['pontos'] - esp, 1), 'pontos_2025': anterior.get((l['clube'], 2025))})
    com_ant = [l for l in linhas if l['pontos_2025'] is not None]

    # modelo combinado: pontos do ano anterior + custo do ano anterior (só clubes que estavam na Série A no ano anterior)
    def com_anterior(ls):
        return [l for l in ls if (l['clube'], l['temporada'] - 1) in anterior]
    tr = com_anterior(treino)
    X = np.column_stack([np.ones(len(tr)), [anterior[(l['clube'], l['temporada'] - 1)] for l in tr], [l['x_custo'] for l in tr]])
    y = np.array([l['pontos'] for l in tr], dtype=float)
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    so_ant = np.polyfit([anterior[(l['clube'], l['temporada'] - 1)] for l in tr], y, 1)
    por_nome = {l['clube']: l for l in teste}
    for l in com_ant:
        x = por_nome[l['clube']]['x_custo']
        l['esperado_combinado'] = round(float(coef[0] + coef[1] * l['pontos_2025'] + coef[2] * x), 1)
        l['esperado_so_anterior'] = round(float(np.polyval(so_ant, l['pontos_2025'])), 1)
    # quanto "repetir os pontos do ano anterior" errou nas temporadas de treino, para pôr 2026 em contexto
    rep = {t: [abs(l['pontos'] - anterior[(l['clube'], t - 1)]) for l in com_anterior(treino) if l['temporada'] == t] for t in range(2021, 2026)}
    return {
        'repetir_por_temporada': {t: round(float(np.mean(v)), 2) for t, v in rep.items()},
        'combinado': {'constante': float(coef[0]), 'peso_pontos_anteriores': float(coef[1]), 'peso_log2_custo': float(coef[2]), 'n_treino': len(tr),
                      'erro': float(np.mean([abs(l['pontos'] - l['esperado_combinado']) for l in com_ant])),
                      'erro_so_anterior': float(np.mean([abs(l['pontos'] - l['esperado_so_anterior']) for l in com_ant]))},
        'a': a, 'b': b, 'n_treino': len(treino), 'n': len(linhas),
        'erro_modelo': float(np.mean([abs(l['diferenca']) for l in linhas])),
        'erro_media': float(np.mean([abs(l['pontos'] - media) for l in linhas])),
        # comparação justa com "repetir os pontos de 2025": só clubes que estavam na Série A em 2025
        'n_com_2025': len(com_ant),
        'erro_modelo_com_2025': float(np.mean([abs(l['diferenca']) for l in com_ant])),
        'erro_repetir_2025': float(np.mean([abs(l['pontos'] - l['pontos_2025']) for l in com_ant])),
        'clubes': sorted(linhas, key=lambda l: -l['diferenca']),
    }


def bootstrap_por_clube(linhas, grupo_a, grupo_b):
    """Diferença de eficiência média (pontos acima do esperado) entre dois grupos, reamostrando clubes."""
    por_clube = {}
    for l in linhas:
        por_clube.setdefault(l['clube'], []).append(l)
    nomes = list(por_clube)
    difs = []
    for _ in range(N_BOOT):
        amostra = [l for c in rng.choice(nomes, len(nomes)) for l in por_clube[c]]
        ra = [l['residuo'] for l in amostra if l['natureza'] == grupo_a]
        rb = [l['residuo'] for l in amostra if l['natureza'] == grupo_b]
        if ra and rb:
            difs.append(np.mean(ra) - np.mean(rb))
    ra = [l['residuo'] for l in linhas if l['natureza'] == grupo_a]
    rb = [l['residuo'] for l in linhas if l['natureza'] == grupo_b]
    return {'diferenca': float(np.mean(ra) - np.mean(rb)), 'ic90': [float(np.percentile(difs, 5)), float(np.percentile(difs, 95))],
            'n_a': len(ra), 'n_b': len(rb)}


def trajetorias(fin, clubes, painel):
    """Antes e depois da SAF: custo relativo, pontos, resultado e dívida, ano a ano."""
    saida = []
    por_chave = {(l['clube'], l['temporada']): l for l in painel}
    for c, info in clubes.items():
        if info['natureza'] != 'SAF':
            continue
        anos = []
        for ano in range(2019, 2026):
            f = fin.get((c, ano))
            if not f:
                continue
            l = por_chave.get((c, ano))
            anos.append({'ano': ano, 'receita': f['receita'], 'custo': f['custos_futebol'], 'resultado': f['resultado'],
                         'divida': f['divida'], 'serie_a': l is not None,
                         'pontos': l['pontos'] if l else None,
                         'custo_rel': round(l['custo'] / l['mediana_custo'], 2) if l else None,
                         'residuo': round(l['residuo'], 1) if l else None})
        ini = int(info['primeira_temporada_saf'])
        depois = [a for a in anos if a['ano'] >= ini]
        saida.append({'clube': c, 'nome': info['nome'], 'primeira_temporada_saf': ini, 'controlador': info['controlador'],
                      'observacao': info['observacao'], 'anos': anos,
                      'resultado_acumulado_saf': round(sum(a['resultado'] for a in depois), 1),
                      'custo_acumulado_saf': round(sum(a['custo'] for a in depois), 1)})
    return saida


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    fin, clubes, pontos = carregar()
    painel = [l for l in montar_painel(fin, clubes, pontos) if l['temporada'] in TEMPORADAS]

    comparacao = {}
    for var in ('x_custo', 'x_receita'):
        e, e0, n = deixar_temporada_fora(painel, var)
        a, b = ajustar(painel, var)
        comparacao[var] = {'erro': e, 'erro_media': e0, 'n': n, 'a': a, 'b': b, 'r2': r2(painel, a, b, var)}
        print(f'{var}: pontos = {a:.1f} + {b:.1f}*log2(rel)  R2={comparacao[var]["r2"]:.2f}  erro fora da amostra {e:.2f} (média: {e0:.2f})  n={n}')

    a, b = ajustar(painel)
    for l in painel:
        l['esperado'] = a + b * l['x_custo']
        l['residuo'] = l['pontos'] - l['esperado']
        l['custo_por_ponto'] = l['custo'] / l['pontos']

    v26 = validar_2026(fin, clubes, pontos)
    print(f"2026: erro {v26['erro_modelo']:.2f} (média: {v26['erro_media']:.2f}); clubes também na A em 2025 ({v26['n_com_2025']}): "
          f"modelo {v26['erro_modelo_com_2025']:.2f} x repetir 2025 {v26['erro_repetir_2025']:.2f}")

    c = v26['combinado']
    print(f"2026 combinado: pontos = {c['constante']:.1f} + {c['peso_pontos_anteriores']:.2f}*pontos_ant + {c['peso_log2_custo']:.1f}*log2(custo)  "
          f"erro {c['erro']:.2f} | só pontos anteriores (regredidos) {c['erro_so_anterior']:.2f}")

    saf_assoc = bootstrap_por_clube(painel, 'SAF', 'associativo')
    sem_fortaleza = bootstrap_por_clube([l for l in painel if l['clube'] != 'Fortaleza EC'], 'SAF', 'associativo')
    saf_assoc['sem_fortaleza'] = sem_fortaleza
    print('SAF - associativo:', saf_assoc)

    # saúde financeira por natureza, 2023-2025 (os 20 clubes da Sports Value, na Série A ou não)
    financeiro = {}
    for (cl, ano), f in fin.items():
        if ano < 2023 or f['receita'] is None:
            continue
        n = natureza_na_temporada(clubes[cl], ano)
        g = financeiro.setdefault(n, {'receita': 0, 'custo': 0, 'resultado': 0, 'clubes': set()})
        g['receita'] += f['receita']; g['custo'] += f['custos_futebol']; g['resultado'] += f['resultado']; g['clubes'].add(cl)
    financeiro = {n: {'receita': round(g['receita'], 1), 'custo': round(g['custo'], 1), 'resultado': round(g['resultado'], 1),
                      'margem': round(g['resultado'] / g['receita'], 3), 'custo_receita': round(g['custo'] / g['receita'], 3),
                      'clubes': len(g['clubes'])} for n, g in financeiro.items()}
    print('financeiro 2023-2025:', financeiro)

    # eficiência média por clube, 2020-2025
    por_clube = {}
    for l in painel:
        por_clube.setdefault(l['clube'], []).append(l)
    ranking = []
    for c, ls in por_clube.items():
        ranking.append({'clube': c, 'nome': clubes[c]['nome'], 'natureza': clubes[c]['natureza'], 'temporadas': len(ls),
                        'residuo_medio': round(float(np.mean([l['residuo'] for l in ls])), 1),
                        'custo_rel_medio': round(float(np.mean([l['custo'] / l['mediana_custo'] for l in ls])), 2),
                        'pontos_medios': round(float(np.mean([l['pontos'] for l in ls])), 1)})
    ranking.sort(key=lambda r: -r['residuo_medio'])

    # foto de 2025: todos os 20 clubes da Sports Value, mesmo os que não estavam na Série A
    foto = []
    chave = {(l['clube'], l['temporada']): l for l in painel}
    for c, info in clubes.items():
        f = fin[(c, 2025)]
        l = chave.get((c, 2025))
        foto.append({'clube': c, 'nome': info['nome'], 'natureza': natureza_na_temporada(info, 2025), **f,
                     'custo_receita': round(f['custos_futebol'] / f['receita'], 2),
                     'serie_a': l is not None, 'pontos': l['pontos'] if l else None, 'posicao': l['posicao'] if l else None,
                     'esperado': round(l['esperado'], 1) if l else None, 'residuo': round(l['residuo'], 1) if l else None,
                     'custo_por_ponto': round(l['custo_por_ponto'], 2) if l else None})
    foto.sort(key=lambda r: (r['posicao'] is None, r['posicao'] or 0))

    resultado = {
        'gerado_em': datetime.date.today().isoformat(),
        'fonte': 'Sports Value, Finanças TOP 20 clubes brasileiros em 2025 (maio de 2026); pontos: Transfermarkt',
        'modelo': {'a': a, 'b': b, 'r2': comparacao['x_custo']['r2'], 'n': len(painel), 'temporadas': TEMPORADAS},
        'comparacao': comparacao,
        'validacao_2026': v26,
        'saf_vs_associativo': saf_assoc,
        'financeiro_2023_2025': financeiro,
        'ranking': ranking,
        'foto_2025': foto,
        'trajetorias': trajetorias(fin, clubes, painel),
        'painel': [{'clube': l['clube'], 'nome': clubes[l['clube']]['nome'], 'temporada': l['temporada'], 'natureza': l['natureza'],
                    'pontos': l['pontos'], 'custo': l['custo'], 'custo_rel': round(l['custo'] / l['mediana_custo'], 3),
                    'esperado': round(l['esperado'], 1), 'residuo': round(l['residuo'], 1)} for l in painel],
    }
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(resultado, f, ensure_ascii=False, separators=(',', ':'))
    print('salvo', saida)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
