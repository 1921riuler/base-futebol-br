{% docs __overview__ %}
# Base de futebol brasileiro

Camada analítica em **dbt + DuckDB** sobre dados de futebol: Série A e Série B (2015-2026) e mais
28 ligas (2024-2026, entre elas as cinco grandes da Europa) da API-Football, e jogos, árbitros e cartões da Série A (2020-2026) do
Transfermarkt.

## Como navegar

- **Projeto**, à esquerda: os modelos por pasta (staging, intermediate, marts).
- **Banco**: as tabelas por schema (`referencia`, `staging`, `intermediate`, `core`, `analise`).
- **Grafo de linhagem**: o botão azul no canto inferior direito mostra de onde vem cada tabela.

## Camadas

| Camada | O que faz |
|---|---|
| Seeds (`referencia`) | Ligas e o de-para de nomes de times entre Transfermarkt e API-Football |
| Staging | Uma view por arquivo de origem: tipos, nomes em português, limpeza de duplicatas e idades impossíveis |
| Intermediate | Cada jogo visto pelos dois lados (mandante e visitante) |
| Core | Dimensões de jogadores, times e ligas; fatos de jogador por temporada, partidas e desfalques |
| Análise | Classificação recalculada, mando de campo, perfil de árbitros, percentis de jogadores |

## Qualidade de dados

71 checagens a cada execução: chaves únicas e compostas, integridade entre tabelas, valores aceitos,
faixas válidas e um **teste cruzado entre fontes**. A classificação recalculada jogo a jogo com
dados do Transfermarkt precisa bater, em pontos e saldo, com a classificação oficial da API-Football
(hoje confere 2024, 2025 e 2026).

## Sobre os dados desta página

Esta documentação é gerada no GitHub Actions sobre uma **amostra sintética** (jogadores e árbitros
inventados, com as mesmas colunas da origem). Os dados reais da API-Football não podem ser
redistribuídos pelos termos de uso, então ficam fora do repositório. Estrutura, SQL, testes e
linhagem são os mesmos da base real.

Código: [github.com/1921riuler/base-futebol-br](https://github.com/1921riuler/base-futebol-br)
{% enddocs %}
