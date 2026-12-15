"""Extrai do PDF da Sports Value as séries históricas (2019-2025) de 20 clubes.

Fonte: "Finanças TOP 20 clubes brasileiros em 2025" (Sports Value, maio de 2026).
https://www.sportsvalue.com.br/wp-content/uploads/2026/05/Financas-clubes-2025-Publicado-em-maio-de-2026-1.pdf

Páginas usadas (todas em R$ milhões):
  25  receita total, 2019-2025
  75  custos com futebol, 2019-2025
  88  superávit/déficit, 2018-2025
  98  dívida total, 2019-2025 (passivo total menos ativo circulante e realizável)

Saída: analises/saf/financas_sportsvalue.csv, uma linha por clube e ano.

Uso: python analises/saf/extrair.py [caminho_do_pdf]
"""
import csv
import os
import re
import sys

import fitz

AQUI = os.path.dirname(os.path.abspath(__file__))
PDF_PADRAO = os.path.join(os.environ.get('FUT_DADOS', os.path.join(AQUI, '..', '..', 'dados')),
                          'raw', 'sportsvalue', 'sportsvalue_financas_2025.pdf')
SAIDA = os.path.join(AQUI, 'financas_sportsvalue.csv')

# nome no PDF -> nome usado no Transfermarkt (time_tm da base)
NOMES = {
    'Flamengo': 'CR Flamengo', 'Palmeiras': 'SE Palmeiras', 'Botafogo SAF': 'Botafogo FR', 'São Paulo': 'São Paulo FC',
    'Fluminense': 'Fluminense FC', 'Corinthians': 'SC Corinthians', 'Grêmio': 'Grêmio FBPA', 'Santos': 'Santos FC',
    'Cruzeiro SAF': 'Cruzeiro EC', 'Atlético-MG SAF': 'Atlético Mineiro', 'Internacional': 'SC Internacional',
    'Red Bull Bragantino Ltda': 'RB Bragantino', 'Vasco da Gama SAF': 'CR Vasco da Gama', 'Bahia SAF': 'EC Bahia',
    'Athletico-PR': 'Athletico Paranaense', 'Fortaleza SAF': 'Fortaleza EC', 'Ceará': 'Ceará SC', 'Vitória': 'EC Vitória',
    'Sport': 'Sport Recife', 'Mirassol': 'Mirassol FC',
}
# página -> (métrica, anos na ordem das colunas)
TABELAS = {
    25: ('receita', list(range(2025, 2018, -1))),
    75: ('custos_futebol', list(range(2025, 2018, -1))),
    88: ('resultado', list(range(2025, 2017, -1))),
    98: ('divida', list(range(2025, 2018, -1))),
}


def numero(s):
    s = s.strip()
    if s == 'ND':
        return None
    return float(s.replace('.', '').replace(',', '.'))


def ler_tabela(texto, anos):
    """Linhas no formato: posição, nome, valores ano a ano (mais colunas no fim, ignoradas)."""
    linhas = [x.strip() for x in texto.split('\n') if x.strip()]
    saida, i = {}, 0
    while i < len(linhas) - 1:
        nome = linhas[i + 1].replace('*', '').strip()
        if re.fullmatch(r'\d{1,2}', linhas[i]) and nome in NOMES:
            valores = [numero(v) for v in linhas[i + 2:i + 2 + len(anos)]]
            saida[NOMES[nome]] = dict(zip(anos, valores))
            i += 2 + len(anos)
        else:
            i += 1
    return saida


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else PDF_PADRAO
    doc = fitz.open(pdf)
    dados = {}
    for pagina, (metrica, anos) in TABELAS.items():
        tabela = ler_tabela(doc[pagina - 1].get_text(), anos)
        assert len(tabela) == 20, f'página {pagina}: {len(tabela)} clubes lidos, esperado 20'
        for clube, serie in tabela.items():
            for ano, valor in serie.items():
                dados.setdefault((clube, ano), {})[metrica] = valor

    campos = ['clube', 'ano', 'receita', 'custos_futebol', 'resultado', 'divida']
    with open(SAIDA, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for (clube, ano), m in sorted(dados.items()):
            if ano < 2019:
                continue
            w.writerow({'clube': clube, 'ano': ano, **{k: m.get(k) for k in campos[2:]}})

    # conferências contra valores lidos à mão no PDF
    assert dados[('Botafogo FR', 2025)]['custos_futebol'] == 1124.1
    assert dados[('CR Flamengo', 2019)]['receita'] == 950.4
    assert dados[('Atlético Mineiro', 2025)]['resultado'] == -882.1
    assert dados[('EC Bahia', 2024)]['divida'] == 821.0
    assert dados[('Mirassol FC', 2023)]['custos_futebol'] is None
    print(f'{len(dados)} linhas (clube x ano) -> {SAIDA}')


if __name__ == '__main__':
    main()
