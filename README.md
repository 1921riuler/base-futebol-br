# Base de futebol brasileiro (dbt + DuckDB)

Camada analítica sobre os dados coletados no projeto fut_data: Série A e Série B (2015-2026) e
mais 28 ligas (2024-2026, entre elas as cinco grandes da Europa) da API-Football, e jogos, árbitros e cartões da Série A (2020-2026) do
Transfermarkt. O dbt organiza os arquivos em camadas testadas e documentadas, e o DuckDB lê os CSVs
direto do disco, sem servidor de banco.

**Documentação (modelos, testes e linhagem):** https://1921riuler.github.io/base-futebol-br/

## Camadas

| Camada | Schema | O que faz |
|---|---|---|
| Seeds | `referencia` | Tabelas mantidas à mão: `ligas` (país e continente) e `de_para_times_tm` (nome no Transfermarkt → ID da API) |
| Staging | `staging` | Uma view por arquivo de origem: tipos, nomes em português, limpeza (duplicatas, idades impossíveis) |
| Intermediate | `intermediate` | `int_partidas_por_time`: cada jogo visto pelos dois lados |
| Core | `core` | Dimensões (`dim_jogadores`, `dim_times`, `dim_ligas`) e fatos (`fct_jogador_temporada`, `fct_partidas`, `fct_ausencias`) |
| Análise | `analise` | Métricas prontas: `classificacao_calculada`, `mando_de_campo`, `arbitros_temporada`, `percentis_jogadores` |

## Qualidade de dados

Os testes rodam a cada `dbt build`: chaves únicas e não nulas, chaves compostas, integridade entre
tabelas, valores aceitos, faixas (rating de 0 a 10, taxas de 0 a 1, idade de 14 a 45) e um
**teste cruzado entre fontes**: a classificação recalculada jogo a jogo com dados do Transfermarkt
precisa bater, em pontos e saldo, com a classificação oficial da API-Football
(`tests/classificacao_bate_com_api.sql`).

Problemas encontrados na origem e tratados no staging:

- `ausencias_bruto.csv` tem cerca de 2,5 mil linhas repetidas por inteiro (removidas).
- `jogadores.csv` tem cerca de 250 idades impossíveis (o ano no lugar da idade, ou "jogadores" de 7 a 13 anos); viram nulo.
- A API dá a idade **atual** em qualquer temporada; `idade_na_temporada` corrige isso.
- 82 linhas de jogador vêm sem time da API (aviso, não erro).

## Como rodar

```bash
python -m venv .venv
.venv/Scripts/pip install "dbt-duckdb==1.9.*"     # no Linux/Mac: .venv/bin/pip

# Aponte para a pasta com os CSVs do fut_data (padrão: ./dados)
export FUT_DADOS="/caminho/para/fut_data/dados"   # PowerShell: $env:FUT_DADOS = "..."
export DBT_PROFILES_DIR=.

dbt build                 # seeds + modelos + testes
dbt docs generate && dbt docs serve   # documentação com o grafo de linhagem
python scripts/exportar.py            # tabelas de análise em exports/ (Parquet e CSV)
```

## Uso dos dados

O dado bruto da API-Football não pode ser redistribuído pelos termos de uso. Por isso os CSVs de
origem não estão no repositório, e `scripts/exportar.py` só exporta as tabelas do schema `analise`,
que são métricas calculadas por este projeto.

## Padrão dos sites

Os sites de análise seguem o [padrão descrito aqui](PADRAO_SITES.md): estrutura da página, visual, publicações (carrossel de imagens dentro da página) e fluxo de publicação.
