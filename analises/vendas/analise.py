"""Quem revela e quem vende: as vendas dos clubes brasileiros (Séries A e B) de 2015 a 2026.

1. Clubes: cada clube do Transfermarkt é ligado a um time da API por votação (em que time das Séries A e B os jogadores
   que saíram ou chegaram jogaram perto da data), com conferência pelo nome. Times sub-20, sub-23 e B vão para o clube
   principal de mesmo nome.
2. Vendas: transferências com valor pago (> 0) saindo desses clubes. Destino pelo campeonato do clube comprador
   (clubs.csv) e, fora das ligas cobertas pelo dataset, por palavras do nome (China, Catar, Emirados etc.).
3. Revelado pelo clube: o jogador não tinha chegado ao clube vindo de outro clube depois dos 18 anos. Quem chegou
   depois disso é "comprado e revendido", e a diferença entre venda e compra é o lucro de revenda.
4. Depois da venda: maior valor de mercado do jogador nos três anos seguintes (player_valuations), dividido pelo preço
   da venda. Só para vendas até setembro de 2023, para ter os três anos completos. Responde se vender cedo deixa
   dinheiro na mesa e quais destinos compram barato.

Uso: python analises/vendas/analise.py [saida.json]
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
EXT = os.path.join(FUT, 'externo')
INICIO, FIM = 2015, 2026
CORTE = datetime.date(2026, 9, 5)          # retrato do transfermarkt-datasets
LIMITE_POS = datetime.date(2023, 9, 5)     # vendas com 3 anos de valor de mercado depois
RNG = np.random.default_rng(12)
ALIAS = {22722: 132}

PAIS = {'GB1': 'Inglaterra', 'ES1': 'Espanha', 'IT1': 'Itália', 'L1': 'Alemanha', 'FR1': 'França', 'PO1': 'Portugal',
        'NL1': 'Holanda', 'BE1': 'Bélgica', 'TR1': 'Turquia', 'RU1': 'Rússia', 'UKR1': 'Ucrânia', 'GR1': 'Grécia',
        'SC1': 'Escócia', 'DK1': 'Dinamarca', 'SE1': 'Suécia', 'NO1': 'Noruega', 'PL1': 'Polônia', 'A1': 'Áustria',
        'C1': 'Suíça', 'RO1': 'Romênia', 'SER1': 'Sérvia', 'TS1': 'Tchéquia', 'RSK1': 'Croácia', 'SA1': 'Arábia Saudita',
        'MLS1': 'MLS', 'MEX1': 'México', 'ARG1': 'Argentina', 'COL1': 'Colômbia', 'JAP1': 'Japão', 'KR1': 'Coreia do Sul',
        'AUS1': 'Austrália', 'BRA1': 'Brasil'}
CINCO = {'Inglaterra', 'Espanha', 'Itália', 'Alemanha', 'França'}
# clubes fora das ligas cobertas pelo dataset, reconhecidos pelo nome
PALAVRAS = [('China', r'\b(shanghai|beijing|guangzhou|shandong|shenzhen|wuhan|tianjin|hebei|jiangsu|dalian|changchun|'
                      r'chongqing|henan|zhejiang|hangzhou|qingdao|chengdu|meizhou|cangzhou|nantong|shijiazhuang)\b'),
            ('Catar', r'\b(al sadd|al duhail|al gharafa|al rayyan|al arabi|qatar sc|al ahli doha|al wakrah|umm salal|'
                      r'al sailiya|al shamal|al markhiya|al khor|lusail|al shahania|muaither)\b'),
            ('Emirados', r'\b(al ain|al jazira|al wahda|shabab al ahli|al nasr dubai|al wasl|sharjah|baniyas|ajman|'
                         r'kalba|khor fakkan|al dhafra|ittihad kalba|emirates|al bataeh|hatta)\b'),
            ('Japão', r'\b(kashima|kawasaki|urawa|gamba|cerezo|nagoya|yokohama|kashiwa|vissel|sanfrecce|sagan|'
                      r'consadole|shimizu|jubilo|tokyo|fukuoka|kyoto|shonan|tokushima|oita|albirex)\b'),
            ('Coreia do Sul', r'\b(jeonbuk|ulsan|pohang|suwon|daegu|jeju|incheon|gangwon|seongnam|daejeon|gwangju|fc seoul)\b'),
            ('Portugal', r'\b(sc braga|vitoria sc|gil vicente|famalicao|boavista|maritimo|estoril|portimonense|'
                         r'santa clara|pacos ferreira|moreirense|tondela|arouca|casa pia|rio ave|chaves|farense|vizela)\b'),
            ('Ucrânia', r'\b(shakhtar|dynamo kyiv|zorya|metalist|dnipro|vorskla|oleksandriya)\b'),
            ('Rússia', r'\b(zenit|cska|spartak|lokomotiv|krasnodar|rubin|rostov|dynamo moscow|akhmat|sochi)\b'),
            ('Arábia Saudita', r'\b(al hilal|al nassr|al ittihad|al ahli|al shabab|al ettifaq|al fateh|al taawoun|al fayha|'
                               r'al raed|al khaleej|al wehda|al riyadh|al okhdood|damac|abha|al hazem|al feiha|al qadsiah|al kholood)\b'),
            ('MLS', r'\b(fc dallas|la galaxy|lafc|orlando|atlanta|seattle|portland|new england|nycfc|new york|'
                    r'inter miami|minnesota|colorado|houston|toronto|vancouver|montreal|cincinnati|columbus|charlotte|'
                    r'nashville|austin|philadelphia|real salt lake|salt lake|san jose|chicago fire|dc united|st louis|'
                    r'sporting kc|san diego)\b')]
REGIAO = {'Inglaterra': 'Cinco grandes ligas', 'Espanha': 'Cinco grandes ligas', 'Itália': 'Cinco grandes ligas',
          'Alemanha': 'Cinco grandes ligas', 'França': 'Cinco grandes ligas', 'Portugal': 'Portugal',
          'Rússia': 'Rússia e Ucrânia', 'Ucrânia': 'Rússia e Ucrânia', 'Arábia Saudita': 'Oriente Médio',
          'Catar': 'Oriente Médio', 'Emirados': 'Oriente Médio', 'China': 'Ásia', 'Japão': 'Ásia',
          'Coreia do Sul': 'Ásia', 'MLS': 'EUA e México', 'México': 'EUA e México', 'Argentina': 'América do Sul',
          'Colômbia': 'América do Sul', 'Brasil': 'Brasil'}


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


JOVEM = re.compile(r'\b(u\d\d|sub \d\d|yth|youth|b|ii|reserves|res)\b')
GENERICOS = {'fc', 'ec', 'sc', 'cr', 'se', 'ac', 'de', 'da', 'do', 'clube', 'esporte', 'futebol', 'club', 'sport', 'atletico'}


JOVEM_BASE = re.compile(r'\b(u\d\d|yth|youth|b)\b')


def base_nome(s):
    """Nome sem a marca de time de base, mantendo acentos (Guarani de Campinas e Guaraní do Paraguai são outros)."""
    return ' '.join(JOVEM_BASE.sub(' ', str(s or '').lower()).split())


def jogadores_api():
    out = {}
    for liga in (71, 72):
        for f in glob.glob(os.path.join(FUT, 'raw', f'players_{liga}_*_p*.json')):
            for r in json.load(open(f, encoding='utf-8')).get('response', []):
                p = r['player']
                nasc = (p.get('birth') or {}).get('date')
                if nasc:
                    out[p['id']] = (toks(p.get('firstname')) | toks(p.get('lastname')) | toks(p.get('name')), nasc)
    return out


def ligar(con, api):
    por_nasc = collections.defaultdict(list)
    for j, (tk, nasc) in api.items():
        por_nasc[nasc].append((j, tk))
    lig = {}
    for pid, nome, pn, sn, nasc in con.sql(f"""select player_id, name, first_name, last_name, cast(date_of_birth as date)
                                               from read_csv_auto('{EXT}/players.csv.gz') where date_of_birth is not null""").fetchall():
        cands = [c for k in (-1, 0, 1) for c in por_nasc.get((nasc + datetime.timedelta(days=k)).isoformat(), [])]
        if not cands:
            continue
        tk = toks(nome) | toks(pn) | toks(sn)
        melhor = max(cands, key=lambda c: len(tk & c[1]))
        k = len(tk & melhor[1])
        if k >= 1 and sum(1 for c in cands if len(tk & c[1]) == k) == 1:
            lig[pid] = melhor[0]
    return lig


def boot_mediana(v, n=2000):
    v = np.asarray(v, float)
    if len(v) < 3:
        return None, None
    b = np.median(RNG.choice(v, (n, len(v))), axis=1)
    return float(np.percentile(b, 5)), float(np.percentile(b, 95))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, 'dados.json')
    con = duckdb.connect(BANCO, read_only=True)
    nomes = dict(con.sql('select time_id, nome_exibicao from referencia.nomes_exibicao').fetchall())

    api = jogadores_api()
    lig = ligar(con, api)
    print(f'jogadores da API (Séries A e B) com nascimento: {len(api)}; ligados ao Transfermarkt: {len(lig)}')
    jogou = collections.defaultdict(set)   # (jogador, temporada) -> times nas Séries A e B
    for j, tid, t in con.sql("""select jogador_id, time_id, temporada from core.fct_jogador_temporada
                                where liga_id in (71, 72) and minutos > 0""").fetchall():
        jogou[(j, t)].add(ALIAS.get(tid, tid))

    tr = con.sql(f"""select player_id::bigint, cast(transfer_date as date), from_club_id, to_club_id, from_club_name, to_club_name,
                            try_cast(transfer_fee as double), try_cast(market_value_in_eur as double), player_name
                     from read_csv_auto('{EXT}/transfers.csv.gz', all_varchar = true) where transfer_date is not null""").fetchall()
    tr = [dict(zip(['pid', 'data', 'de', 'para', 'de_nome', 'para_nome', 'valor', 'mercado', 'nome'], x)) for x in tr]
    nome_tm = {}
    for x in tr:
        for k in ('de_nome', 'para_nome', 'nome'):
            x[k] = consertar(x[k])
        nome_tm[x['de']] = x['de_nome']; nome_tm[x['para']] = x['para_nome']

    # --- clubes: votação pelos jogadores que saíram (jogaram no ano ou no anterior) e chegaram (no ano ou no seguinte)
    votos = collections.defaultdict(collections.Counter)
    for x in tr:
        j = lig.get(x['pid'])
        if j is None or not (INICIO - 1 <= x['data'].year <= FIM):
            continue
        y = x['data'].year
        for tid in jogou.get((j, y), set()) | jogou.get((j, y - 1), set()):
            votos[x['de']][tid] += 1
        for tid in jogou.get((j, y), set()) | jogou.get((j, y + 1), set()):
            votos[x['para']][tid] += 1
    nomes_api = collections.defaultdict(set)
    for tid, n1, n2 in con.sql("select time_id, time, time_tm from core.dim_times").fetchall():
        nomes_api[ALIAS.get(tid, tid)] |= toks(consertar(n1)) | toks(consertar(n2)) | toks(nomes.get(tid))
    clube = {}
    if os.environ.get('DEBUG_CLUBES'):
        for c in os.environ['DEBUG_CLUBES'].split(','):
            print('  debug', c, nome_tm.get(c), votos[c].most_common(4))
    for c, cnt in votos.items():
        if JOVEM.search(norm(nome_tm.get(c))):
            continue
        tid, n = cnt.most_common(1)[0]
        if n < 4 or n / sum(cnt.values()) < 0.3:
            continue
        tk = toks(nome_tm.get(c)) - GENERICOS
        comum = (tk & nomes_api[tid]) | {t for t in tk for u in nomes_api[tid] if len(t) >= 5 and len(u) >= 5 and (t in u or u in t)}
        if comum:
            clube[c] = tid
    # mais de um registro do Transfermarkt para o mesmo time (ex.: Botafogo associação e SAF) fica junto pelo time
    senior_nome = {}
    for c, tid in clube.items():
        senior_nome.setdefault(base_nome(nome_tm[c]), tid)
    jovens = 0
    for c, n in nome_tm.items():
        if c not in clube and JOVEM_BASE.search(str(n).lower()) and base_nome(n) in senior_nome:
            clube[c] = senior_nome[base_nome(n)]; jovens += 1
    # times de base com outro nome (ex.: "Inter U20" e "Inter B" -> Internacional): pelas promoções para o principal
    promo = collections.defaultdict(collections.Counter)
    for x in tr:
        if x['de'] not in clube and x['para'] in clube and JOVEM_BASE.search(str(x['de_nome']).lower()) and not x['valor']:
            promo[x['de']][clube[x['para']]] += 1
    for c, cnt in promo.items():
        tid, n = cnt.most_common(1)[0]
        tk = toks(base_nome(nome_tm[c])) - GENERICOS
        if n >= 3 and n / sum(cnt.values()) >= 0.6 and any(len(t) >= 4 and any(u.startswith(t) for u in nomes_api[tid]) for t in tk):
            clube[c] = tid; jovens += 1
    juvenil = {c for c in clube if JOVEM_BASE.search(str(nome_tm.get(c)).lower())}
    print(f'clubes do Transfermarkt ligados a times das Séries A e B: {len(clube)} ({jovens} times de base ou B)')
    nome_api_time = dict(con.sql('select time_id, time from core.dim_times').fetchall())
    por_tid = collections.defaultdict(list)
    for c, tid in clube.items():
        por_tid[nomes.get(tid) or nome_api_time.get(tid, tid)].append(nome_tm[c])
    print('  ', '; '.join(f'{k}: {", ".join(sorted(v))}' for k, v in sorted(por_tid.items(), key=lambda kv: str(kv[0]))))
    pais_comp = {str(a): b for a, b in con.sql(f"select club_id, domestic_competition_id from read_csv_auto('{EXT}/clubs.csv.gz')").fetchall()}

    def destino(c, nome):
        if c in clube:
            return 'Brasil'
        cod = pais_comp.get(str(c))
        if cod in PAIS:
            return PAIS[cod]
        n = norm(nome)
        if re.search(r'\b(sp|rj|mg|rs|pr|sc|ba|pe|ce|go|df|es|mt|ms|pa|am|al|se|pb|rn|pi|ma|to)\b$', n.strip()):
            return 'Brasil'
        for pais, rx in PALAVRAS:
            if re.search(rx, n):
                return pais
        return 'Outros'

    # --- histórico limpo por jogador
    por_jog = collections.defaultdict(list)
    for x in tr:
        por_jog[x['pid']].append(x)
    nasc = {pid: d for pid, d in con.sql(f"""select player_id::bigint, cast(date_of_birth as date)
                                             from read_csv_auto('{EXT}/players.csv.gz') where date_of_birth is not null""").fetchall()}
    pos_tm = dict(con.sql(f"select player_id::bigint, position from read_csv_auto('{EXT}/players.csv.gz')").fetchall())
    vals = collections.defaultdict(list)
    for pid, d, v in con.sql(f"""select player_id::bigint, cast(date as date), market_value_in_eur::double
                                 from read_csv_auto('{EXT}/player_valuations.csv.gz')""").fetchall():
        vals[pid].append((d, v))

    vendas = []
    for pid, hist in por_jog.items():
        hist.sort(key=lambda x: x['data'])
        for i, x in enumerate(hist):
            tid = clube.get(x['de'])
            if tid is None or not x['valor'] or x['valor'] <= 0 or not (INICIO <= x['data'].year <= FIM) or x['data'] > CORTE:
                continue
            if clube.get(x['para']) == tid:
                continue   # entre registros do mesmo clube
            n = nasc.get(pid)
            idade = (x['data'] - n).days / 365.25 if n else None
            # revelado: passou pela base do clube antes dos 18 anos, ou não há registro de chegada vinda de fora
            # chegadas vindas de fora, sem contar voltas de empréstimo (antes, o jogador saiu do clube para aquele clube)
            chegadas = [h for k, h in enumerate(hist[:i]) if clube.get(h['para']) == tid and clube.get(h['de']) != tid
                        and not any(clube.get(g['de']) == tid and g['para'] == h['de'] for g in hist[:k])]
            idade_em = lambda h: (h['data'] - n).days / 365.25 if n else None
            base_cedo = any(idade_em(h) is not None and idade_em(h) < 18 for h in chegadas)
            revelado = base_cedo or not chegadas
            custo = None
            if not revelado:
                # custo: o que foi pago nas chegadas desde a última vinda de fora (empréstimo + compra somam);
                # valor desconhecido em alguma delas deixa o custo desconhecido
                ult = chegadas[-1]
                pagas = [h['valor'] for h in chegadas if h['data'] >= ult['data']]
                pagas += [h['valor'] for h in hist[:i] if h['data'] > ult['data'] and clube.get(h['para']) == tid
                          and h not in chegadas]
                custo = None if any(v is None for v in pagas) else sum(pagas)
            dest = destino(x['para'], x['para_nome'])
            pico = None
            if x['data'] <= LIMITE_POS:
                fim = x['data'] + datetime.timedelta(days=3 * 365)
                vs = [v for d, v in vals.get(pid, []) if x['data'] < d <= fim and v]
                pico = max(vs) if vs else None
            vendas.append(dict(pid=pid, nome=x['nome'], tid=tid, time=nomes.get(tid, x['de_nome']), data=x['data'], ano=x['data'].year,
                               para=x['para_nome'], destino=dest, regiao=REGIAO.get(dest, 'Europa (outras)' if dest in PAIS.values() else 'Outros'),
                               valor=x['valor'], mercado=x['mercado'], idade=idade, revelado=revelado, custo=custo,
                               pico3=pico, posicao=pos_tm.get(pid)))
    print('vendas:', len(vendas), 'para fora do Brasil:', sum(v['destino'] != 'Brasil' for v in vendas))
    for a in range(INICIO, FIM + 1):
        vs = [v for v in vendas if v['ano'] == a]
        print(a, len(vs), round(sum(v['valor'] for v in vs) / 1e6), 'mi', 'clubes', len({v['tid'] for v in vs}))
    print('destinos:', collections.Counter(v['destino'] for v in vendas).most_common(25))
    analisar(vendas, saida)
    return con, vendas, saida


FAIXAS_IDADE = [('Até 19', 0, 20), ('20 e 21', 20, 22), ('22 e 23', 22, 24), ('24 a 26', 24, 27), ('27 ou mais', 27, 99)]


def faixa_idade(i):
    if i is None:
        return None
    for nome, lo, hi in FAIXAS_IDADE:
        if lo <= i < hi:
            return nome


def analisar(vendas, saida):
    ext = [v for v in vendas if v['destino'] != 'Brasil']
    total = sum(v['valor'] for v in vendas) / 1e6
    total_ext = sum(v['valor'] for v in ext) / 1e6

    # clubes vendedores
    clubes = []
    for tid in {v['tid'] for v in vendas}:
        vs = [v for v in vendas if v['tid'] == tid]; ve = [v for v in vs if v['destino'] != 'Brasil']
        rev = [v for v in vs if not v['revelado']]
        cria = [v for v in vs if v['revelado']]
        maior = max(vs, key=lambda v: v['valor'])
        clubes.append(dict(time=vs[0]['time'], vendas=len(vs), receita_mi=round(sum(v['valor'] for v in vs) / 1e6, 1),
                           exterior=len(ve), receita_exterior_mi=round(sum(v['valor'] for v in ve) / 1e6, 1),
                           receita_crias_mi=round(sum(v['valor'] for v in cria) / 1e6, 1), crias=len(cria),
                           revendas=len(rev), lucro_revenda_mi=round(sum(v['valor'] - v['custo'] for v in rev if v['custo'] is not None) / 1e6, 1),
                           idade_media_exterior=round(float(np.mean([v['idade'] for v in ve if v['idade']])), 1) if [v for v in ve if v['idade']] else None,
                           cinco_grandes=sum(1 for v in ve if v['destino'] in CINCO),
                           maior=dict(nome=maior['nome'], valor_mi=round(maior['valor'] / 1e6, 1), para=maior['para'], ano=maior['ano'])))
    clubes.sort(key=lambda c: -c['receita_mi'])
    print(f'\nvendas: {len(vendas)} (€ {total:.0f} mi); ao exterior: {len(ext)} (€ {total_ext:.0f} mi)')
    for c in clubes[:20]:
        print(f"  {c['time']:16s} {c['vendas']:3d} € {c['receita_mi']:6.1f} mi  exterior {c['exterior']:3d} € {c['receita_exterior_mi']:6.1f}  crias € {c['receita_crias_mi']:6.1f} ({c['crias']})  revenda lucro {c['lucro_revenda_mi']:6.1f} ({c['revendas']})  idade {c['idade_media_exterior']}  maior {c['maior']['nome']} {c['maior']['valor_mi']}")

    # por ano: receita e idade das vendas ao exterior, destino por região
    regioes = ['Cinco grandes ligas', 'Portugal', 'Europa (outras)', 'Rússia e Ucrânia', 'Oriente Médio', 'Ásia', 'EUA e México', 'América do Sul', 'Outros']
    anos = []
    for a in range(INICIO, FIM + 1):
        ve = [v for v in ext if v['ano'] == a]
        idades = [v['idade'] for v in ve if v['idade']]
        anos.append(dict(ano=a, vendas=len([v for v in vendas if v['ano'] == a]), exterior=len(ve),
                         receita_mi=round(sum(v['valor'] for v in vendas if v['ano'] == a) / 1e6, 1),
                         receita_exterior_mi=round(sum(v['valor'] for v in ve) / 1e6, 1),
                         idade_mediana=round(float(np.median(idades)), 1) if idades else None,
                         ate_21=round(float(np.mean([i < 22 for i in idades])), 3) if idades else None,
                         regioes={r: round(sum(v['valor'] for v in ve if v['regiao'] == r) / 1e6, 1) for r in regioes}))
    print('\nano  vendas ext  receita ext  idade mediana  % até 21')
    for x in anos:
        print(f"  {x['ano']} {x['vendas']:4d} {x['exterior']:4d} {x['receita_exterior_mi']:7.1f} {x['idade_mediana']} {x['ate_21']}")

    # fluxos para o diagrama: 10 maiores vendedores -> regiões (vendas ao exterior)
    top = [c['time'] for c in sorted(clubes, key=lambda c: -c['receita_exterior_mi'])[:10]]
    fluxos = collections.defaultdict(lambda: [0.0, 0])
    for v in ext:
        o = v['time'] if v['time'] in top else 'Outros clubes'
        fluxos[(o, v['regiao'])][0] += v['valor'] / 1e6; fluxos[(o, v['regiao'])][1] += 1
    fluxos = [dict(de=o, para=r, valor_mi=round(x[0], 1), n=x[1]) for (o, r), x in fluxos.items()]
    por_regiao = {r: dict(n=sum(1 for v in ext if v['regiao'] == r), receita_mi=round(sum(v['valor'] for v in ext if v['regiao'] == r) / 1e6, 1),
                          idade_mediana=round(float(np.median([v['idade'] for v in ext if v['regiao'] == r and v['idade']])), 1)
                          if [v for v in ext if v['regiao'] == r and v['idade']] else None) for r in regioes}
    por_pais = collections.Counter()
    for v in ext:
        por_pais[v['destino']] += v['valor'] / 1e6
    print('\nregiões:', {r: (x['n'], x['receita_mi']) for r, x in por_regiao.items()})

    # depois da venda: pico de valor em 3 anos / preço (vendas ao exterior até set/2023)
    pos = [v for v in ext if v['pico3'] and v['data'] <= LIMITE_POS]
    def resumo_pos(g):
        if len(g) < 5:
            return dict(n=len(g))
        r = [math.log(v['pico3'] / v['valor']) for v in g]
        lo, hi = boot_mediana(r)
        dobrou = [1.0 if v['pico3'] >= 2 * v['valor'] else 0.0 for v in g]
        return dict(n=len(g), razao_mediana=round(math.exp(float(np.median(r))), 2), ic=[round(math.exp(lo), 2), round(math.exp(hi), 2)],
                    dobrou=round(float(np.mean(dobrou)), 3), preco_mediano_mi=round(float(np.median([v['valor'] for v in g])) / 1e6, 2))
    pos_idade = {f[0]: resumo_pos([v for v in pos if faixa_idade(v['idade']) == f[0]]) for f in FAIXAS_IDADE}
    pos_regiao = {r: resumo_pos([v for v in pos if v['regiao'] == r]) for r in regioes}
    pos_cria = {'Revelados pelo clube': resumo_pos([v for v in pos if v['revelado']]),
                'Comprados e revendidos': resumo_pos([v for v in pos if not v['revelado']])}
    print(f'\ndepois da venda (n={len(pos)}): pico de valor em 3 anos / preço')
    for nome, tab in (('idade', pos_idade), ('região', pos_regiao), ('origem', pos_cria)):
        for k, x in tab.items():
            if x.get('razao_mediana'):
                print(f"  {nome:7s} {k:24s} n={x['n']:3d} razão={x['razao_mediana']:.2f} {x['ic']} dobrou={x['dobrou']:.2f} preço={x['preco_mediano_mi']}")
    # regressão: log(pico/preço) ~ idade + região + ano (mínimos quadrados)
    regs = [r for r in regioes if pos_regiao[r].get('n', 0) >= 10 and r != 'Cinco grandes ligas']
    X = np.array([[1.0, v['idade'] - 22, v['ano'] - 2019] + [1.0 if v['regiao'] == r else 0.0 for r in regs] for v in pos if v['idade']])
    y = np.array([math.log(v['pico3'] / v['valor']) for v in pos if v['idade']])
    w = np.linalg.lstsq(X, y, rcond=None)[0]
    res = y - X @ w
    cov = np.linalg.inv(X.T @ X) * (res @ res) / (len(y) - X.shape[1])
    ep = np.sqrt(np.diag(cov))
    nomes_c = ['constante', 'idade (por ano a mais)', 'ano da venda'] + ['destino: ' + r for r in regs]
    coefs = {n: dict(efeito=round(float(math.exp(b) - 1), 3), ep=round(float(e), 3)) for n, b, e in zip(nomes_c, w, ep)}
    print('regressão (efeito % no pico/preço):', {k: v['efeito'] for k, v in coefs.items()})

    def item(v):
        return dict(nome=v['nome'], time=v['time'], ano=v['ano'], data=v['data'].isoformat(), para=v['para'], destino=v['destino'],
                    regiao=v['regiao'], idade=round(v['idade'], 1) if v['idade'] else None, valor_mi=round(v['valor'] / 1e6, 2),
                    mercado_mi=round(v['mercado'] / 1e6, 2) if v['mercado'] else None, revelado=v['revelado'],
                    custo_mi=round(v['custo'] / 1e6, 2) if v['custo'] is not None else None,
                    pico3_mi=round(v['pico3'] / 1e6, 2) if v['pico3'] else None, posicao=v['posicao'])
    maiores = sorted(vendas, key=lambda v: -v['valor'])[:15]
    barato = sorted([v for v in pos if v['valor'] >= 1e6], key=lambda v: -(v['pico3'] - v['valor']))[:12]
    revendas = sorted([v for v in vendas if not v['revelado'] and v['custo'] is not None], key=lambda v: -(v['valor'] - v['custo']))[:12]
    for nome, l in (('maiores', maiores), ('vendidos barato (pico - preço)', barato), ('melhores revendas', revendas)):
        print(f'\n{nome}:')
        for v in l:
            print(f"  {v['nome']:22s} {v['time']:14s} {v['ano']} -> {v['para']:18s} {v['valor'] / 1e6:6.1f} mi idade {v['idade'] and round(v['idade'], 1)} pico3 {v['pico3'] and v['pico3'] / 1e6} custo {v['custo'] and v['custo'] / 1e6}")

    out = dict(gerado=datetime.date.today().isoformat(), periodo=[INICIO, FIM], corte_transfermarkt=CORTE.isoformat(),
               limite_pos=LIMITE_POS.isoformat(),
               resumo=dict(vendas=len(vendas), receita_mi=round(total, 1), exterior=len(ext), receita_exterior_mi=round(total_ext, 1),
                           clubes=len(clubes), cinco_grandes=round(sum(v['valor'] for v in ext if v['destino'] in CINCO) / 1e6 / total_ext, 3),
                           crias_receita=round(sum(v['valor'] for v in vendas if v['revelado']) / 1e6 / total, 3),
                           idade_mediana_exterior=round(float(np.median([v['idade'] for v in ext if v['idade']])), 1),
                           pos_n=len(pos), pos_razao=round(math.exp(float(np.median([math.log(v['pico3'] / v['valor']) for v in pos]))), 2),
                           pos_dobrou=round(float(np.mean([v['pico3'] >= 2 * v['valor'] for v in pos])), 3)),
               clubes=clubes, anos=anos, regioes=regioes, por_regiao=por_regiao,
               por_pais={k: round(x, 1) for k, x in por_pais.most_common()}, fluxos=fluxos, top_vendedores=top,
               pos_idade=pos_idade, pos_regiao=pos_regiao, pos_cria=pos_cria, regressao=coefs,
               maiores=[item(v) for v in maiores], barato=[item(v) for v in barato], revendas=[item(v) for v in revendas],
               lista=[item(v) for v in sorted(vendas, key=lambda v: -v['valor'])])
    json.dump(out, open(saida, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'\n-> {saida} {os.path.getsize(saida) // 1024} KB')


if __name__ == '__main__':
    main()
