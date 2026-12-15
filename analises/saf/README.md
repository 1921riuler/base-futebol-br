# Finanças x desempenho (SAFs e associativos)

Quanto o gasto com futebol explica os pontos na Série A, quem rende acima ou abaixo do que gasta e se as SAFs são mais eficientes que os clubes associativos.

Página: https://1921riuler.github.io/custo-do-ponto/

## Dados

- **Finanças:** `financas_sportsvalue.csv`, extraído do relatório público *Finanças TOP 20 clubes brasileiros em 2025* (Sports Value, maio de 2026). Traz receita, custos com futebol, superávit/déficit e dívida de 2019 a 2025 para 20 clubes, em R$ milhões e valores nominais.
- **Natureza jurídica:** `clubes.csv` informa se o clube é SAF, associativo ou empresa, a primeira temporada sob a SAF e o controlador. Foi montado à mão a partir do noticiário.
- **Pontos:** `analise.classificacao_calculada` da base (Transfermarkt), para as temporadas de 2020 a 2026.

## Modelo

`pontos = a + b · log2(custo relativo)`

O custo relativo é o custo com futebol do clube dividido pela mediana dos clubes da mesma Série A que têm dados. A razão elimina a inflação e o crescimento do mercado de um ano para o outro.

O ajuste usa 96 temporadas de clube entre 2020 e 2025 e dá **pontos ≈ 55 + 7 · log2(custo relativo)**. Ou seja, dobrar o gasto em relação aos rivais vale cerca de 7 pontos, e o gasto explica 28% da variação dos pontos.

O resíduo (pontos reais menos esperados) é a eficiência do clube na temporada.

## Validação, sem olhar o futuro

| Teste | Modelo | Comparação |
|---|---|---|
| Uma temporada escondida por vez (2020-2025) | erro médio de 7,9 pontos | 9,6 chutando a média |
| Custo com receita no lugar do custo com futebol | 8,2 pontos | o custo com futebol prevê melhor |
| 2026 previsto só com o custo de 2025 | 8,5 pontos | 9,5 chutando a média |
| 2026, pontos e custo de 2025 juntos | 7,4 pontos | repetir os pontos de 2025 erra 5,4 |

Repetir a pontuação do ano anterior errou entre 8,9 e 12,3 pontos de 2021 a 2025. Por isso 2026 foi uma temporada atipicamente estável, e não uma prova de que o custo não ajuda.

## SAF x associativo

- **Eficiência:** as SAFs fizeram, em média, 1,6 ponto a mais do que o gasto previa. O intervalo de 90%, com reamostragem por clube, vai de −4,6 a +6,9, ou seja, não há diferença detectável. Sem o Fortaleza, que é uma SAF sem investidor externo, a diferença cai para 0,5.
- **Finanças de 2023 a 2025:** as SAFs gastaram 94% da receita com futebol e tiveram margem de −30%. Os associativos gastaram 74% e tiveram margem de +3%. As SAFs, portanto, compram desempenho com o dinheiro do investidor, mas não tiram mais pontos de cada real gasto.

## Limitações

- **Clubes fora da Série A não entram no modelo.** Cada temporada cobre de 15 a 19 dos 20 clubes da elite, os que estão no relatório.
- **A série de uma SAF pode misturar entidades.** Nos anos de transição, o número pode ser só da SAF, sem o clube associativo.
- **Resultados com itens não recorrentes:**
  - o Atlético-MG teve R$ 572 mi de baixa contábil em 2025;
  - o Vasco teve deságios da recuperação judicial em 2025.
- **O ano de entrada na SAF é uma escolha.** Para Bahia e Vasco, a venda foi concluída no meio da primeira temporada.
- **Custo não é só folha.** A métrica da Sports Value inclui folha, direitos de imagem, amortização de atletas e outras despesas do futebol.

## Como rodar

```bash
python analises/saf/extrair.py              # requer pymupdf; o CSV já está versionado
python analises/saf/modelo.py saida.json    # requer o futebol.duckdb gerado pelo dbt build
```
