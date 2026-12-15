"""Pontos no fim do jogo: o que muda depois dos 75 minutos na Série A, de 2020 a 2026.

Fonte: gols com minuto e acréscimo do Sofascore (dados/raw/sofascore/sofascore_<ano>.json, os mesmos do painel de arbitragem),
e o tempo de acréscimo do segundo tempo (sofascore_acrescimos_<ano>.json).

Medidas por time e temporada:
  - pontos que o time teria se o jogo acabasse aos 75' e os pontos reais;
  - pontos esperados a partir do placar aos 75' (taxas de conversão das OUTRAS temporadas, com mando) e a diferença
    real - esperado, que é o "rendimento no fim do jogo";
  - pontos deixados escapar quando vencia (em qualquer momento ou aos 75') e viradas sofridas e conquistadas.

Teste de habilidade x sorte: correlação do rendimento no fim do jogo entre o 1º e o 2º turno do mesmo time e entre
temporadas seguidas. Correlação perto de zero indica que o número de um ano diz pouco sobre o próximo.

Uso: python analises/fim_de_jogo/analise.py [saida.json]
"""
import collections
import datetime
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
DADOS = os.environ.get('FUT_DADOS', os.path.join(AQUI, '..', '..', 'dados'))
SOFA = os.path.join(DADOS, 'raw', 'sofascore')
ANOS = list(range(2020, 2027))
CORTE = 75
FAIXAS = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75), (76, 90)]
rng = np.random.default_rng(1921)


def pontos(gp, gc):
    return 3 if gp > gc else 1 if gp == gc else 0


def carregar():
    jogos, descartados = [], []
    for ano in ANOS:
        acr = {j['id']: j for j in json.load(open(os.path.join(SOFA, f'sofascore_acrescimos_{ano}.json'), encoding='utf-8'))}
        for j in json.load(open(os.path.join(SOFA, f'sofascore_{ano}.json'), encoding='utf-8')):
            gols = sorted(((i['m'], i.get('a') or 0, bool(i['h']), i['c']) for i in j['inc'] if i['t'] == 'goal'))
            if (sum(g[2] for g in gols), sum(not g[2] for g in gols)) != (j['gh'], j['ga']):
                descartados.append(f"{ano} {j['h']} x {j['a']}")
                continue
            jogos.append({'ano': ano, 'id': j['id'], 'ts': j['ts'], 'rodada': j['rd'], 'mandante': j['h'], 'visitante': j['a'],
                          'gm': j['gh'], 'gv': j['ga'], 'gols': gols, 'acrescimo_2t': (acr.get(j['id']) or {}).get('inj2')})
    return jogos, descartados


def placar_em(gols, minuto):
    """Placar (mandante, visitante) ao fim do minuto dado, sem contar acréscimos do 2º tempo."""
    m = sum(1 for g in gols if g[2] and g[0] <= minuto and not (g[0] == 90 and g[1]))
    v = sum(1 for g in gols if not g[2] and g[0] <= minuto and not (g[0] == 90 and g[1]))
    return m, v


def linha_do_tempo(gols):
    """Placares depois de cada gol, na ordem."""
    m = v = 0
    saida = []
    for g in gols:
        m += g[2]
        v += not g[2]
        saida.append((m, v))
    return saida


def estado(dif):
    return max(-2, min(2, dif))


def visoes_por_time(jogos):
    """Uma linha por time e jogo, do ponto de vista do time."""
    linhas = []
    for j in jogos:
        m75, v75 = placar_em(j['gols'], CORTE)
        tl = linha_do_tempo(j['gols'])
        for casa in (True, False):
            gp, gc = (j['gm'], j['gv']) if casa else (j['gv'], j['gm'])
            p75, c75 = (m75, v75) if casa else (v75, m75)
            esteve_na_frente = any((a - b if casa else b - a) > 0 for a, b in tl)
            esteve_atras = any((a - b if casa else b - a) < 0 for a, b in tl)
            depois90 = [g for g in j['gols'] if g[0] == 90 and g[1]]
            linhas.append({
                'ano': j['ano'], 'id': j['id'], 'ts': j['ts'], 'time': j['mandante'] if casa else j['visitante'],
                'adversario': j['visitante'] if casa else j['mandante'], 'casa': casa, 'gp': gp, 'gc': gc,
                'pontos': pontos(gp, gc), 'dif75': p75 - c75, 'pontos75': pontos(p75, c75),
                'na_frente': esteve_na_frente, 'atras': esteve_atras,
                'gols_pro_fim': sum(1 for g in j['gols'] if g[2] == casa and g[0] > CORTE),
                'gols_contra_fim': sum(1 for g in j['gols'] if g[2] != casa and g[0] > CORTE),
                'gols_pro_acr': sum(1 for g in depois90 if g[2] == casa),
                'gols_contra_acr': sum(1 for g in depois90 if g[2] != casa),
            })
    return linhas


def taxas(linhas):
    """Pontos médios finais por (mando, diferença aos 75')."""
    soma = collections.defaultdict(lambda: [0, 0])
    for l in linhas:
        k = (l['casa'], estado(l['dif75']))
        soma[k][0] += l['pontos']
        soma[k][1] += 1
    return {k: s / n for k, (s, n) in soma.items()}


def esperar(linhas):
    """Pontos esperados com as taxas das outras temporadas (sem olhar a própria temporada)."""
    for ano in ANOS:
        tx = taxas([l for l in linhas if l['ano'] != ano])
        for l in linhas:
            if l['ano'] == ano:
                l['esperado'] = tx[(l['casa'], estado(l['dif75']))]
                l['extra'] = l['pontos'] - l['esperado']


def resumo_time(ls):
    vencendo75 = [l for l in ls if l['dif75'] > 0]
    perdendo75 = [l for l in ls if l['dif75'] < 0]
    frente = [l for l in ls if l['na_frente']]
    return {
        'jogos': len(ls), 'pontos': sum(l['pontos'] for l in ls), 'pontos75': sum(l['pontos75'] for l in ls),
        'saldo_fim': sum(l['pontos'] - l['pontos75'] for l in ls),
        'extra': round(sum(l['extra'] for l in ls), 1),
        'perdidos_vencendo75': sum(3 - l['pontos'] for l in vencendo75), 'jogos_vencendo75': len(vencendo75),
        'ganhos_perdendo75': sum(l['pontos'] for l in perdendo75), 'jogos_perdendo75': len(perdendo75),
        'perdidos_na_frente': sum(3 - l['pontos'] for l in frente),
        'viradas_sofridas': sum(1 for l in frente if l['pontos'] == 0),
        'viradas_feitas': sum(1 for l in ls if l['atras'] and l['pontos'] == 3),
        'gols_pro_fim': sum(l['gols_pro_fim'] for l in ls), 'gols_contra_fim': sum(l['gols_contra_fim'] for l in ls),
        'gols_pro_acr': sum(l['gols_pro_acr'] for l in ls), 'gols_contra_acr': sum(l['gols_contra_acr'] for l in ls),
    }


def correlacao(pares):
    x, y = np.array(pares, dtype=float).T
    r = float(np.corrcoef(x, y)[0, 1])
    boots = []
    for _ in range(2000):
        i = rng.integers(0, len(x), len(x))
        boots.append(np.corrcoef(x[i], y[i])[0, 1])
    return {'r': round(r, 3), 'ic90': [round(float(np.percentile(boots, 5)), 3), round(float(np.percentile(boots, 95)), 3)], 'n': len(x)}


def habilidade(linhas):
    """Correlação do rendimento no fim do jogo entre turnos e entre temporadas; compara com pontos aos 75'."""
    por_time_ano = collections.defaultdict(list)
    for l in linhas:
        por_time_ano[(l['time'], l['ano'])].append(l)
    turnos_extra, turnos_75, anos_extra, anos_75, pares = [], [], [], [], []
    for (t, a), ls in por_time_ano.items():
        ls = sorted(ls, key=lambda l: l['ts'])
        h = len(ls) // 2
        turnos_extra.append((sum(l['extra'] for l in ls[:h]), sum(l['extra'] for l in ls[h:])))
        turnos_75.append((sum(l['pontos75'] for l in ls[:h]), sum(l['pontos75'] for l in ls[h:])))
        pares.append([t, a, round(turnos_extra[-1][0], 1), round(turnos_extra[-1][1], 1), turnos_75[-1][0], turnos_75[-1][1]])
        prox = por_time_ano.get((t, a + 1))
        if prox:
            anos_extra.append((sum(l['extra'] for l in ls), sum(l['extra'] for l in prox)))
            anos_75.append((sum(l['pontos75'] for l in ls), sum(l['pontos75'] for l in prox)))
    # quanto da variação do "extra" seria esperado só por acaso: simula cada jogo com as probabilidades do estado aos 75'
    dist = collections.defaultdict(list)
    for l in linhas:
        dist[(l['casa'], estado(l['dif75']))].append(l['pontos'])
    sd_real = float(np.std([sum(l['extra'] for l in ls) for ls in por_time_ano.values()]))
    sims = []
    chaves = list(por_time_ano.values())
    for _ in range(100):
        tot = []
        for ls in chaves:
            tot.append(sum(rng.choice(dist[(l['casa'], estado(l['dif75']))]) - l['esperado'] for l in ls))
        sims.append(np.std(tot))
    return {
        'turnos_extra': correlacao(turnos_extra), 'turnos_pontos75': correlacao(turnos_75),
        'anos_extra': correlacao(anos_extra), 'anos_pontos75': correlacao(anos_75),
        'pares_turnos': pares,
        'desvio_real': round(sd_real, 2), 'desvio_acaso': round(float(np.mean(sims)), 2),
    }


def liga(jogos, linhas):
    por_ano = {}
    for ano in ANOS:
        js = [j for j in jogos if j['ano'] == ano]
        gols = [g for j in js for g in j['gols']]
        faixas = []
        for a, b in FAIXAS:
            faixas.append(sum(1 for g in gols if a <= g[0] <= b and not ((g[0] == 45 or g[0] == 90) and g[1])))
        acr1 = sum(1 for g in gols if g[0] == 45 and g[1])
        acr2 = sum(1 for g in gols if g[0] == 90 and g[1])
        mudou = sum(1 for j in js if pontos(*placar_em(j['gols'], CORTE)) != pontos(j['gm'], j['gv']))
        mudou_acr = sum(1 for j in js if pontos(*placar_em(j['gols'], 90)) != pontos(j['gm'], j['gv']))
        acrescimos = [j['acrescimo_2t'] for j in js if j['acrescimo_2t'] is not None]
        ls = [l for l in linhas if l['ano'] == ano]
        venc = [l for l in ls if l['dif75'] == 1]
        por_ano[ano] = {
            'jogos': len(js), 'gols': len(gols), 'faixas': faixas, 'acr_1t': acr1, 'acr_2t': acr2,
            'pct_gols_fim': round(sum(1 for g in gols if g[0] > CORTE) / len(gols), 3),
            'jogos_mudaram_depois75': mudou, 'jogos_mudaram_acrescimos': mudou_acr,
            'acrescimo_medio_2t': round(float(np.mean(acrescimos)), 1) if acrescimos else None,
            'vencendo_por_1_aos75_venceu': round(sum(1 for l in venc if l['pontos'] == 3) / len(venc), 3),
        }
    tx = taxas(linhas)
    return por_ano, {f"{'casa' if c else 'fora'}_{d}": round(v, 3) for (c, d), v in sorted(tx.items())}


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    jogos, descartados = carregar()
    linhas = visoes_por_time(jogos)
    esperar(linhas)
    por_ano, tx = liga(jogos, linhas)
    hab = habilidade(linhas)

    times = []
    agrupado = collections.defaultdict(list)
    for l in linhas:
        agrupado[(l['time'], l['ano'])].append(l)
    for (t, a), ls in agrupado.items():
        times.append({'time': t, 'ano': a, **resumo_time(ls)})
    total = collections.defaultdict(list)
    for l in linhas:
        total[l['time']].append(l)
    historico = [{'time': t, 'temporadas': len({l['ano'] for l in ls}), **resumo_time(ls)} for t, ls in total.items()]

    # jogos decididos depois dos 75': algum gol depois dos 75' mudou quem vencia (mesmo que o resultado final repita o dos 75')
    dramas = []
    brasilia = datetime.timezone(datetime.timedelta(hours=-3))
    for j in jogos:
        m75, v75 = placar_em(j['gols'], CORTE)
        m, v, mudancas = m75, v75, 0
        for g in j['gols']:
            if g[0] <= CORTE:
                continue
            antes = np.sign(m - v)
            m += g[2]
            v += not g[2]
            mudancas += np.sign(m - v) != antes
        if not mudancas:
            continue
        s75, sf = np.sign(m75 - v75), np.sign(j['gm'] - j['gv'])
        tipo = ('vai e volta' if s75 == sf else 'virada' if s75 * sf < 0 else 'vitória no fim' if s75 == 0 else 'empate no fim')
        fim = [f"{g[0]}{'+' + str(g[1]) if g[1] else ''}' {'M' if g[2] else 'V'}" for g in j['gols'] if g[0] > CORTE]
        dramas.append({'ano': j['ano'], 'rodada': j['rodada'], 'data': datetime.datetime.fromtimestamp(j['ts'], brasilia).strftime('%Y-%m-%d'),
                       'mandante': j['mandante'], 'visitante': j['visitante'], 'placar75': [m75, v75], 'placar': [j['gm'], j['gv']],
                       'tipo': tipo, 'gols_fim': fim})
    for ano in ANOS:
        por_ano[ano]['jogos_decididos_depois75'] = sum(1 for d in dramas if d['ano'] == ano)

    print('descartados:', descartados)
    for a, r in por_ano.items():
        print(a, r)
    print('taxas:', tx)
    print('habilidade:', {k: v for k, v in hab.items() if k != 'pares_turnos'})
    resultado = {
        'gerado_em': datetime.date.today().isoformat(), 'fonte': 'Sofascore (gols com minuto), Série A 2020-2026',
        'corte': CORTE, 'faixas': FAIXAS, 'descartados': descartados, 'liga': por_ano, 'taxas': tx, 'habilidade': hab,
        'times': times, 'historico': historico, 'dramas': dramas,
    }
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(resultado, f, ensure_ascii=False, separators=(',', ':'))
    print('salvo', saida, f'({len(times)} times-temporada, {len(dramas)} jogos decididos depois dos {CORTE})')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
