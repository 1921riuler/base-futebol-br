"""Retorno das contratações da Série A (2022-2026): quanto cada reforço custou e quanto entregou.

1. Contratações: tabela `transfers` do transfermarkt-datasets (CC0), destino = clube da Série A na temporada de chegada.
   Ficam de fora voltas de empréstimo e promoções da base do próprio clube.
2. Ligação com a API-Football: data de nascimento exata + nome (cache `players_71_*` do fut_data, que tem nome
   completo e nascimento). O clube de destino do Transfermarkt é ligado ao time da API por votação dos jogadores.
3. Entrega: na temporada de chegada e na seguinte, enquanto o jogador ficou no clube:
   - uso = minutos jogados na Série A / minutos possíveis (jogos do clube na Série A no período x 90);
   - nível = nota média (encolhida pelos minutos, M = 625) menos a média da posição na Série A da temporada;
   - jogos acima da reposição = (nota - nota de reposição da posição) x minutos / 90, em que reposição é o
     percentil 25 dos jogadores da posição com 900+ minutos (o nível de um reserva comum).
4. Perguntas: preço, idade e origem preveem o acerto? Faixas de preço com intervalo por bootstrap, regressão
   logística com validação deixando uma temporada de fora, e ranking por clube (gasto x entrega x vendas).

Uso: python analises/contratacoes/analise.py [saida.json]
"""
import collections
import datetime
import glob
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
TRANSFERS = os.path.join(FUT, 'externo', 'transfers.csv.gz')
PLAYERS_TM = os.path.join(FUT, 'externo', 'players.csv.gz')
INICIO, FIM = 2022, 2026
M = 625
CORTE = datetime.date(2026, 9, 5)     # data do retrato do transfermarkt-datasets
RNG = np.random.default_rng(10)
ALIAS = {22722: 132}   # a API usa um 'Chapecoense B' (22722) em parte dos jogos da Série A 2026


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]+', ' ', s)


def toks(s):
    return {t for t in norm(s).split() if len(t) > 1}


def consertar(s):
    if s and ('Ã' in s or 'Â' in s):
        try:
            return s.encode('latin-1').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def temporada_chegada(d):
    return d.year if d.month <= 9 else d.year + 1


def jogadores_api():
    """id -> (tokens do nome, nascimento) a partir do cache /players da Série A."""
    out = {}
    for t in range(INICIO - 1, FIM + 1):
        for f in glob.glob(os.path.join(FUT, 'raw', f'players_71_{t}_p*.json')):
            for r in json.load(open(f, encoding='utf-8')).get('response', []):
                p = r['player']
                nasc = (p.get('birth') or {}).get('date')
                if not nasc:
                    continue
                tk = toks(p.get('firstname')) | toks(p.get('lastname')) | toks(p.get('name'))
                out[p['id']] = (tk, nasc)
    return out


def ligar_jogadores(con, api):
    """player_id do Transfermarkt -> jogador_id da API (mesmo nascimento e algum sobrenome em comum)."""
    por_nasc = collections.defaultdict(list)
    for j, (tk, nasc) in api.items():
        por_nasc[nasc].append((j, tk))
    tm = con.sql(f"""select player_id, name, first_name, last_name, cast(date_of_birth as date)::varchar
                     from read_csv_auto('{PLAYERS_TM}') where date_of_birth is not null""").fetchall()
    lig = {}
    for pid, nome, pn, sn, nasc in tm:
        d0 = datetime.date.fromisoformat(nasc)
        cands = [c for k in (-1, 0, 1) for c in por_nasc.get((d0 + datetime.timedelta(days=k)).isoformat(), [])]
        if not cands:
            continue
        tk = toks(nome) | toks(pn) | toks(sn)
        melhor = max(cands, key=lambda c: len(tk & c[1]))
        if len(tk & melhor[1]) >= 1 and sum(1 for c in cands if len(tk & c[1]) == len(tk & melhor[1])) == 1:
            lig[pid] = melhor[0]
    return lig


def bootstrap_media(v, n=2000):
    v = np.asarray(v, float)
    if len(v) == 0:
        return None, None
    b = RNG.choice(v, (n, len(v))).mean(1)
    return float(np.percentile(b, 5)), float(np.percentile(b, 95))


def logistica(X, y, lam=1.0, it=50):
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    R = lam * np.eye(X.shape[1]); R[0, 0] = 0
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + R @ w
        H = (X * (p * (1 - p))[:, None]).T @ X + R
        w -= np.linalg.solve(H, g)
    return w


def prever(w, X):
    return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X)), X]) @ w)))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    con = duckdb.connect(BANCO, read_only=True)
    nomes = dict(con.sql('select time_id, nome_exibicao from referencia.nomes_exibicao').fetchall())

    api = jogadores_api()
    lig = ligar_jogadores(con, api)
    print(f'jogadores da API (Série A {INICIO - 1}-{FIM}) com nascimento: {len(api)}; ligados ao Transfermarkt: {len(lig)}')

    # --- desempenho na Série A por jogador, time e temporada
    fct = con.sql(f"""select f.jogador_id, f.time_id, f.temporada, coalesce(f.posicao, d.posicao_principal), f.minutos, f.rating,
                             f.jogos_titular, f.gols, f.assistencias
                      from core.fct_jogador_temporada f join core.dim_jogadores d using (jogador_id)
                      where f.liga_id = 71 and f.temporada between {INICIO} and {FIM}""").fetchall()
    desemp = {}
    times_temp = collections.defaultdict(set)
    for j, tid, t, pos, mins, r, tit, g, a in fct:
        tid = ALIAS.get(tid, tid)
        d = desemp.setdefault((j, tid, t), dict(pos=pos, mins=0, r=None, rs=0.0, rm=0, tit=0, g=0, a=0))
        d['mins'] += mins or 0; d['tit'] += tit or 0; d['g'] += g or 0; d['a'] += a or 0
        if r:
            d['rs'] += r * (mins or 0); d['rm'] += mins or 0; d['r'] = d['rs'] / d['rm'] if d['rm'] else r
        times_temp[t].add(tid)
    # média e reposição (p25) por posição e temporada
    ref = collections.defaultdict(list)
    for (j, tid, t), d in desemp.items():
        if d['r'] and d['mins'] >= 900 and d['pos']:
            ref[(d['pos'], t)].append((d['r'], d['mins']))
    media_pos, repos = {}, {}
    for k, v in ref.items():
        r = np.array([x[0] for x in v]); w = np.array([x[1] for x in v])
        media_pos[k] = float((r * w).sum() / w.sum())
        repos[k] = float(np.percentile(r, 25))

    # jogos do clube na Série A, por data (minutos possíveis)
    jogos = collections.defaultdict(list)
    for t, dj, m, v in con.sql(f"""select temporada, data_jogo::date, mandante_id, visitante_id from core.fct_partidas
                                   where temporada between {INICIO} and {FIM} and gols_mandante is not null""").fetchall():
        jogos[ALIAS.get(m, m)].append((dj, t)); jogos[ALIAS.get(v, v)].append((dj, t))

    # --- transferências
    tr = con.sql(f"""select player_id, cast(transfer_date as date), from_club_id, to_club_id, from_club_name, to_club_name,
                            try_cast(transfer_fee as double), try_cast(market_value_in_eur as double), player_name
                     from read_csv_auto('{TRANSFERS}', all_varchar = true)
                     where transfer_date is not null""").fetchall()
    tr = [dict(zip(['pid', 'data', 'de', 'para', 'de_nome', 'para_nome', 'valor', 'mercado', 'nome'], x)) for x in tr]
    for x in tr:
        x['de_nome'] = consertar(x['de_nome']); x['para_nome'] = consertar(x['para_nome']); x['nome'] = consertar(x['nome'])
    por_jog = collections.defaultdict(list)
    for x in tr:
        por_jog[x['pid']].append(x)
    for pid, v in por_jog.items():
        v.sort(key=lambda x: x['data'])
        # fim de empréstimo seguido de compra (ou de novo empréstimo) em até 60 dias: o jogador não saiu do clube.
        # O par some e o valor da compra soma na chegada anterior a esse clube.
        limpo = []
        k = 0
        while k < len(v):
            h = v[k]
            if k + 1 < len(v) and v[k + 1]['de'] == h['para'] and v[k + 1]['para'] == h['de'] \
                    and (v[k + 1]['data'] - h['data']).days <= 60:
                chegada = next((c for c in reversed(limpo) if c['para'] == h['de']), None)
                if chegada is not None and v[k + 1]['valor']:
                    chegada['valor'] = (chegada['valor'] or 0) + v[k + 1]['valor']
                k += 2
                continue
            limpo.append(dict(h))
            k += 1
        por_jog[pid] = limpo

    # ligação clube TM -> time da API por votação
    votos = collections.defaultdict(collections.Counter)
    for x in tr:
        j = lig.get(int(x['pid']))
        if j is None or not (INICIO <= x['data'].year <= FIM):
            continue
        t = temporada_chegada(x['data'])
        for tid in times_temp.get(t, ()):
            if (j, tid, t) in desemp and desemp[(j, tid, t)]['mins'] > 0:
                votos[x['para']][tid] += 1
    # nomes do time na API (nome, nome no Transfermarkt já mapeado pela base, nome de exibição) para conferir a votação:
    # clubes de uma mesma rede (ex.: RWDM e Botafogo) recebem jogadores do mesmo elenco e enganariam a votação
    nomes_api = collections.defaultdict(set)
    for tid, n1, n2 in con.sql("select time_id, time, time_tm from core.dim_times").fetchall():
        nomes_api[ALIAS.get(tid, tid)] |= toks(consertar(n1)) | toks(consertar(n2)) | toks(nomes.get(tid))
    nome_tm = {}
    for x in tr:
        nome_tm[x['para']] = x['para_nome']
    genericos = {'fc', 'ec', 'sc', 'cr', 'se', 'ac', 'de', 'da', 'do', 'clube', 'esporte', 'futebol', 'club', 'sport'}
    clube = {}
    for c, cnt in votos.items():
        tid, n = cnt.most_common(1)[0]
        if re.search(r'\b(u\d\d|sub \d\d|yth|youth|b)\b', norm(nome_tm.get(c))):
            continue   # time de base ou B: contratação para a base não é reforço do elenco principal
        if n >= 3 and n / sum(cnt.values()) >= 0.6:
            comum = (toks(nome_tm.get(c)) & nomes_api[tid]) - genericos
            comum |= {t for t in toks(nome_tm.get(c)) - genericos for u in nomes_api[tid] if len(t) >= 5 and (t in u or u in t)}
            if comum:
                clube[c] = tid
            else:
                print(f'  votação descartada: {nome_tm.get(c)} -> {nomes.get(tid, tid)} ({n} votos)')
    print('clubes do Transfermarkt ligados a times da API:', len(clube))
    print('  ', sorted(f'{nome_tm.get(c)}={nomes.get(t, t)}' for c, t in clube.items()))

    # --- contratações
    nasc_por_pid = {pid: d for pid, d in con.sql(f"""select player_id, cast(date_of_birth as date) from read_csv_auto('{PLAYERS_TM}')
                                                    where date_of_birth is not null""").fetchall()}
    contr = []
    for pid, hist in por_jog.items():
        j = lig.get(int(pid))
        for i, x in enumerate(hist):
            tid = clube.get(x['para'])
            if tid is None or x['data'] > CORTE:
                continue
            t = temporada_chegada(x['data'])
            if not (INICIO <= t <= FIM) or tid not in times_temp.get(t, ()):
                continue
            # volta de empréstimo: antes, o jogador foi deste clube para o clube de origem
            if any(h['de'] == x['para'] and h['para'] == x['de'] for h in hist[:i]):
                continue
            # empréstimo que virou compra sem registro de fim de empréstimo: o valor soma na contratação original
            if i > 0 and hist[i - 1]['para'] == x['para']:
                orig = next((c for c in reversed(contr) if c['pid'] == pid and c['tid'] == tid), None)
                if orig is not None and x['valor'] is not None:
                    orig['valor'] = (orig['valor'] or 0) + x['valor']
                continue
            # mesmo clube com outro registro (ex.: Botafogo associação -> SAF)
            if norm(x['de_nome']).split() == norm(x['para_nome']).split() or x['de'] == x['para']:
                continue
            # base do próprio clube (ex.: "Palmeiras U20" -> "Palmeiras")
            base = re.sub(r'\b(u\d\d|sub \d\d|yth|youth|b|ii)\b', '', norm(x['de_nome'])).split()
            if re.search(r'\b(u\d\d|sub\d\d|yth|youth)\b', norm(x['de_nome'])) and set(base) & toks(x['para_nome']):
                continue
            # saída: próxima transferência para fora deste clube
            saida_ev = next((h for h in hist[i + 1:] if h['de'] == x['para'] and h['data'] <= CORTE), None)
            fim_janela = datetime.date(min(t + 1, FIM), 12, 31)
            ate = min(fim_janela, saida_ev['data'] if saida_ev else fim_janela)
            possiveis = sum(1 for dj, tt in jogos[tid] if x['data'] <= dj <= ate and tt in (t, t + 1)) * 90
            if j is None:
                # sem ligação pelo nome: jogador do elenco do clube com o mesmo nascimento (+-1 dia)
                nasc_tm = nasc_por_pid.get(int(pid))
                if nasc_tm:
                    cands = {jj for (jj, ti, tt), d in desemp.items() if ti == tid and tt in (t, t + 1) and d['mins'] > 0
                             and jj in api and abs((datetime.date.fromisoformat(api[jj][1]) - nasc_tm).days) <= 1}
                    if len(cands) == 1:
                        j = cands.pop()
            mins = rsum = rmin = tit = g = a = 0; nv = var = 0.0; pos = None; temps = []
            if j is not None:
                for tt in (t, t + 1):
                    d = desemp.get((j, tid, tt))
                    if d and d['mins'] > 0:
                        mins += d['mins']; tit += d['tit']; g += d['g']; a += d['a']; temps.append(tt)
                        pos = pos or d['pos']
                        if d['r']:
                            rsum += d['r'] * d['mins']; rmin += d['mins']
                            if (d['pos'], tt) in media_pos:
                                nv += (d['r'] - media_pos[(d['pos'], tt)]) * d['mins']
                                var += (d['r'] - repos[(d['pos'], tt)]) * d['mins'] / 90
            contr.append(dict(pid=pid, j=j, nome=x['nome'], tid=tid, time=nomes.get(tid, x['para_nome']), t=t,
                              data=x['data'], de=x['de_nome'], de_id=x['de'], valor=x['valor'], mercado=x['mercado'],
                              mins=mins, possiveis=possiveis, rsum=rsum, rmin=rmin, nv=nv, var=var, tit=tit, g=g, a=a, pos=pos, temps=temps,
                              saida=saida_ev))
    print('contratações:', len(contr), 'ligadas a um jogador da API:', sum(c['j'] is not None for c in contr))
    for t in range(INICIO, FIM + 1):
        cs = [c for c in contr if c['t'] == t]
        print(t, len(cs), 'pagas', sum(1 for c in cs if c['valor'] and c['valor'] > 0),
              'com minutos', sum(1 for c in cs if c['mins'] > 0), 'times', len({c['tid'] for c in cs}))
    analisar(con, contr, desemp, clube, nasc_por_pid, saida)
    return con, contr, media_pos, repos, saida


EUROPA = {'A1', 'BE1', 'C1', 'DK1', 'ES1', 'FR1', 'GB1', 'GR1', 'IT1', 'L1', 'NL1', 'NO1', 'PL1', 'PO1', 'RO1', 'RSK1',
          'RU1', 'SC1', 'SE1', 'SER1', 'TR1', 'TS1', 'UKR1'}
AMSUL = {'ARG1', 'COL1'}
FAIXAS_PRECO = [('Sem custo', 0, 0), ('Até 1 mi', 0.001, 1), ('1 a 3 mi', 1, 3), ('3 a 7 mi', 3, 7), ('7 mi ou mais', 7, 1e9)]


def faixa_preco(v):
    if v is None:
        return 'Não divulgado'
    v = v / 1e6
    if v == 0:
        return 'Sem custo'
    for nome, lo, hi in FAIXAS_PRECO[1:]:
        if lo <= v < hi:
            return nome
    return FAIXAS_PRECO[-1][0]


def faixa_idade(i):
    if i is None:
        return None
    return 'Até 22' if i <= 22 else '23 a 26' if i <= 26 else '27 a 29' if i <= 29 else '30 ou mais'


def resumo(grupo):
    """Taxas de um grupo de contratações avaliáveis, com intervalo de 90% por bootstrap."""
    tit = [1.0 if c['uso'] >= 0.5 else 0.0 for c in grupo]
    ac = [1.0 if c['acerto'] else 0.0 for c in grupo]
    fr = [1.0 if c['uso'] < 0.2 else 0.0 for c in grupo]
    r = dict(n=len(grupo))
    if not grupo:
        return r
    for k, v in (('titular', tit), ('acerto', ac), ('pouco_usado', fr)):
        lo, hi = bootstrap_media(v)
        r[k] = round(float(np.mean(v)), 3); r[k + '_ic'] = [round(lo, 3), round(hi, 3)]
    r['uso'] = round(float(np.mean([c['uso'] for c in grupo])), 3)
    r['nivel'] = round(float(np.mean([c['nivel'] for c in grupo])), 3)
    return r


def auc(p, y):
    o = np.argsort(p); r = np.empty(len(p)); r[o] = np.arange(1, len(p) + 1)
    n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def analisar(con, contr, desemp, clube, nasc_por_pid, saida):
    # nomes de clubes brasileiros (Série A ou B em algum ano da base) para classificar a origem
    br = set()
    for nome, tm in con.sql("select time, time_tm from core.dim_times where liga_id_mais_recente in (71, 72)").fetchall():
        for n in (nome, tm):
            if n:
                br.add(' '.join(sorted(toks(consertar(n)) - {'ec', 'fc', 'sc', 'ac', 'cr', 'se', 'esporte', 'clube', 'de', 'da', 'do', 'futebol'})))
    comp = dict(con.sql(f"""select club_id::varchar, domestic_competition_id
                             from read_csv_auto('{os.path.join(FUT, 'externo', 'clubs.csv.gz')}')""").fetchall())
    liga_ant = collections.defaultdict(dict)
    for j, t, l in con.sql("""select f.jogador_id, f.temporada, l.continente || '|' || f.liga_id
                              from core.fct_jogador_temporada f join referencia.ligas l using (liga_id)
                              where f.minutos > 0 order by f.minutos""").fetchall():
        liga_ant[j][t] = l
    series_a = {}
    for x in con.sql("select time_id, temporada from core.fct_jogador_temporada where liga_id = 71 group by all").fetchall():
        series_a[(ALIAS.get(x[0], x[0]), x[1])] = True

    def origem(c):
        nome = norm(c['de'])
        if 'without club' in nome or 'sem clube' in nome or nome.strip() in ('unknown', ''):
            return 'Sem clube'
        if 'retired' in nome or 'career break' in nome:
            return 'Sem clube'
        cod = comp.get(str(c['de_id']))
        tid_de = clube.get(c['de_id'])
        if tid_de is not None and (series_a.get((tid_de, c['t'])) or series_a.get((tid_de, c['t'] - 1))):
            return 'Série A'
        if re.search(r'\b(u\d\d|sub \d\d|yth|youth)\b', nome):
            return 'Base de outro clube'
        if cod == 'BRA1':
            return 'Série A'
        if cod in EUROPA:
            return 'Europa'
        if cod in AMSUL:
            return 'América do Sul'
        if cod:
            return 'Outros países'
        ant = liga_ant.get(c['j'], {}) if c['j'] else {}
        for tt in (c['t'] - 1, c['t']):
            l = ant.get(tt)
            if l and l.endswith('|72'):
                return 'Série B e abaixo'
        k = ' '.join(sorted(toks(c['de']) - {'ec', 'fc', 'sc', 'ac', 'cr', 'se', 'esporte', 'clube', 'de', 'da', 'do', 'futebol'}))
        if k in br or re.search(r'\b(sp|rj|mg|rs|pr|sc|ba|pe|ce|go|df|es|mt|ms|pa|am|al|se|pb|rn|pi|ma|to)\b$', norm(c['de']).strip()):
            return 'Série B e abaixo'
        for tt in (c['t'] - 1, c['t']):
            l = ant.get(tt)
            if l:
                cont = l.split('|')[0]
                return 'Europa' if cont == 'Europa' else 'América do Sul' if cont == 'América do Sul' else 'Outros países'
        return 'Não identificado'

    for c in contr:
        nasc = nasc_por_pid.get(int(c['pid']))
        c['idade'] = (c['data'] - nasc).days // 365 if nasc else None
        c['origem'] = origem(c)
        c['preco'] = faixa_preco(c['valor'])
        c['inscrito'] = c['j'] is not None   # aparece num elenco da Série A na API (inclui inscritos sem minutos)
        c['avaliavel'] = c['possiveis'] >= 450 and c['inscrito']
        c['uso'] = min(1.0, c['mins'] / c['possiveis']) if c['possiveis'] else 0.0
        c['nivel'] = c['nv'] / (c['rmin'] + M) if c['rmin'] else 0.0
        c['acerto'] = c['uso'] >= 0.5 and c['nivel'] >= 0
        c['venda'] = c['saida']['valor'] if c['saida'] and c['saida']['valor'] else 0.0
        c['destino'] = c['saida']['para_nome'] if c['saida'] else None

    av = [c for c in contr if c['avaliavel']]
    print(f'\navaliáveis (inscritos e 450+ minutos possíveis no clube): {len(av)} de {len(contr)}; não inscritos: {sum(not c["inscrito"] for c in contr)}')
    print('origens:', collections.Counter(c['origem'] for c in av).most_common())

    por_preco = {f: resumo([c for c in av if c['preco'] == f]) for f in [x[0] for x in FAIXAS_PRECO] + ['Não divulgado']}
    por_origem = {o: resumo([c for c in av if c['origem'] == o]) for o in
                  ['Série A', 'Série B e abaixo', 'Base de outro clube', 'América do Sul', 'Europa', 'Outros países', 'Sem clube', 'Não identificado']}
    por_idade = {i: resumo([c for c in av if faixa_idade(c['idade']) == i]) for i in ['Até 22', '23 a 26', '27 a 29', '30 ou mais']}
    pagas = [c for c in av if c['valor'] and c['valor'] > 0]
    pagas_m = [c for c in pagas if c['mercado']]
    def faixa_agio(c):
        r = c['valor'] / c['mercado']
        return 'Abaixo do valor de mercado' if r < 0.8 else 'Perto do valor (0,8 a 1,25x)' if r <= 1.25 else 'Acima do valor (mais de 1,25x)'
    por_agio = {k: resumo([c for c in pagas_m if faixa_agio(c) == k]) for k in
                ['Abaixo do valor de mercado', 'Perto do valor (0,8 a 1,25x)', 'Acima do valor (mais de 1,25x)']}
    for nome, tab in (('preço', por_preco), ('origem', por_origem), ('idade', por_idade), ('ágio', por_agio)):
        print(f'\npor {nome}:')
        for k, r in tab.items():
            if r['n']:
                print(f"  {k:32s} n={r['n']:4d} titular={r['titular']:.2f} acerto={r['acerto']:.2f} {r['acerto_ic']} pouco usado={r['pouco_usado']:.2f} nível={r['nivel']:+.3f}")

    # correlação de Spearman entre preço e entrega nas compras pagas
    def rank(v):
        v = np.asarray(v, float); o = np.argsort(v); r = np.empty(len(v)); r[o] = np.arange(len(v)); return r
    lv = np.log([c['valor'] for c in pagas])
    sp_uso = float(np.corrcoef(rank(lv), rank([c['uso'] for c in pagas]))[0, 1])
    sp_niv = float(np.corrcoef(rank(lv), rank([c['nivel'] for c in pagas]))[0, 1])
    print(f'\nSpearman preço x uso {sp_uso:.2f}, preço x nível {sp_niv:.2f} (n={len(pagas)})')

    # regressão logística do acerto, validação deixando uma temporada de fora
    origens = ['Série B e abaixo', 'Base de outro clube', 'América do Sul', 'Europa', 'Outros países', 'Sem clube', 'Não identificado']
    def feats(c, modo):
        v = c['valor'] / 1e6 if c['valor'] else 0.0
        f = [math.log1p(v), 1.0 if c['valor'] is None else 0.0]
        if modo == 'preco':
            return f
        i = (c['idade'] if c['idade'] is not None else 26) - 26
        return f + [i, i * i / 10] + [1.0 if c['origem'] == o else 0.0 for o in origens]
    validacao = {}
    ys = np.array([1.0 if c['acerto'] else 0.0 for c in av])
    for modo in ('base', 'preco', 'completo'):
        ps = np.zeros(len(av))
        for t in range(INICIO, FIM + 1):
            tr_i = [k for k, c in enumerate(av) if c['t'] != t]; te_i = [k for k, c in enumerate(av) if c['t'] == t]
            if modo == 'base':
                ps[te_i] = ys[tr_i].mean(); continue
            X = np.array([feats(av[k], modo) for k in range(len(av))])
            w = logistica(X[tr_i], ys[tr_i])
            ps[te_i] = prever(w, X[te_i])
        ps = np.clip(ps, 1e-6, 1 - 1e-6)
        ll = float(-(ys * np.log(ps) + (1 - ys) * np.log(1 - ps)).mean())
        validacao[modo] = dict(log_loss=round(ll, 4), auc=round(auc(ps, ys), 3) if modo != 'base' else 0.5)
        print('validação', modo, validacao[modo])
    X = np.array([feats(c, 'completo') for c in av]); w = logistica(X, ys)
    nomes_f = ['log(1 + preço em mi)', 'preço não divulgado', 'idade - 26', '(idade - 26)²/10'] + ['origem: ' + o for o in origens]
    coefs = {n: round(float(x), 3) for n, x in zip(nomes_f, w[1:])}
    print('coeficientes:', coefs)

    # clubes
    clubes = []
    for tid in sorted({c['tid'] for c in contr}):
        cs = [c for c in contr if c['tid'] == tid]; ca = [c for c in cs if c['avaliavel']]
        pg = [c for c in cs if c['valor'] and c['valor'] > 0]
        gasto = sum(c['valor'] for c in pg) / 1e6
        var_pg = sum(c['var'] for c in pg)
        vendas = sum(c['venda'] for c in cs) / 1e6
        clubes.append(dict(time=cs[0]['time'], contratacoes=len(cs), nao_inscritos=sum(not c['inscrito'] for c in cs), pagas=len(pg), gasto_mi=round(gasto, 1),
                           acerto=round(np.mean([c['acerto'] for c in ca]), 3) if ca else None,
                           acerto_pagas=round(np.mean([c['acerto'] for c in pg if c['avaliavel']]), 3) if [c for c in pg if c['avaliavel']] else None,
                           jogos_acima=round(sum(c['var'] for c in cs), 1), jogos_acima_pagas=round(var_pg, 1),
                           custo_por_jogo=round(gasto / var_pg, 2) if var_pg > 5 else None,
                           vendas_mi=round(vendas, 1), temporadas=len({c['t'] for c in cs})))
    clubes.sort(key=lambda x: -x['gasto_mi'])
    print('\nclubes (gasto, acerto pagas, jogos acima da reposição das pagas, custo por jogo, vendas):')
    for x in clubes[:25]:
        print(f"  {x['time']:20s} {x['gasto_mi']:7.1f} {x['acerto_pagas']} {x['jogos_acima_pagas']:7.1f} {x['custo_por_jogo']} {x['vendas_mi']:6.1f} ({x['temporadas']} temp.)")

    def item(c):
        return dict(nome=c['nome'], time=c['time'], temporada=c['t'], data=c['data'].isoformat(), de=c['de'], origem=c['origem'],
                    idade=c['idade'], posicao=c['pos'], valor_mi=round(c['valor'] / 1e6, 2) if c['valor'] is not None else None,
                    mercado_mi=round(c['mercado'] / 1e6, 2) if c['mercado'] else None, minutos=int(c['mins']),
                    possiveis=int(c['possiveis']), uso=round(c['uso'], 3), nivel=round(c['nivel'], 3),
                    jogos_acima=round(c['var'], 1), gols=int(c['g']), assist=int(c['a']), acerto=bool(c['acerto']),
                    avaliavel=bool(c['avaliavel']), inscrito=bool(c['inscrito']), venda_mi=round(c['venda'] / 1e6, 2) if c['venda'] else None,
                    destino=c['destino'], temporadas=c['temps'])
    lista = [item(c) for c in sorted(contr, key=lambda c: (-(c['valor'] or 0), c['nome']))
             if (c['valor'] and c['valor'] > 0) or c['var'] > 10 or c['mins'] >= 900]
    melhores = sorted([c for c in pagas], key=lambda c: -c['var'])[:12]
    # caras que não viraram titulares: 4 mi ou mais e menos de 40% dos minutos possíveis
    piores = sorted([c for c in pagas if c['valor'] >= 4e6 and c['uso'] < 0.4], key=lambda c: -c['valor'])[:12]
    gratis = sorted([c for c in av if c['valor'] == 0], key=lambda c: -c['var'])[:12]
    for nome, l in (('melhores pagas', melhores), ('caras sem minutos', piores), ('melhores sem custo', gratis)):
        print(f'\n{nome}:')
        for c in l:
            print(f"  {c['nome']:24s} {c['time']:14s} {c['t']} {((c['valor'] or 0) / 1e6):5.1f} mi uso={c['uso']:.2f} nível={c['nivel']:+.2f} acima={c['var']:6.1f}")

    total_pago = sum(c['valor'] for c in pagas) / 1e6
    out = dict(
        gerado=datetime.date.today().isoformat(), periodo=[INICIO, FIM], corte_transfermarkt=CORTE.isoformat(),
        resumo=dict(contratacoes=len(contr), avaliaveis=len(av), nao_inscritos=sum(not c['inscrito'] for c in contr), pagas=len([c for c in contr if c['valor'] and c['valor'] > 0]),
                    gasto_mi=round(sum(c['valor'] for c in contr if c['valor']) / 1e6, 1), acerto=round(float(np.mean(ys)), 3),
                    titular=round(float(np.mean([c['uso'] >= 0.5 for c in av])), 3),
                    acerto_pagas=round(float(np.mean([c['acerto'] for c in pagas])), 3),
                    acerto_sem_custo=por_preco['Sem custo'].get('acerto'), clubes=len(clubes),
                    spearman_preco_uso=round(sp_uso, 3), spearman_preco_nivel=round(sp_niv, 3)),
        por_preco=por_preco, por_origem=por_origem, por_idade=por_idade, por_agio=por_agio,
        validacao=validacao, coeficientes=coefs, clubes=clubes,
        melhores=[item(c) for c in melhores], piores=[item(c) for c in piores], gratis=[item(c) for c in gratis],
        contratacoes=lista)
    json.dump(out, open(saida, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'\n-> {saida} {os.path.getsize(saida) // 1024} KB')


if __name__ == '__main__':
    main()
