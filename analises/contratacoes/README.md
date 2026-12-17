# Retorno das contratações da Série A (2022-2026)

Quanto cada reforço custou e quanto entregou no clube na temporada de chegada e na seguinte.

Página: https://1921riuler.github.io/retorno-contratacoes/

## Dados

- **Transferências:** `transfers.csv.gz`, `players.csv.gz` e `clubs.csv.gz` do [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) (licença CC0), guardados em `fut_data/dados/externo`. O retrato usado é de 05/09/2026.
- **Minutos e notas:** vêm da base (`core.fct_jogador_temporada`, com as notas de 2026 recalculadas jogo a jogo) e de `core.fct_partidas`.
- **Nome completo e data de nascimento:** vêm do cache `players_71_*` do fut_data.

## Regras

1. **Clube de destino.** Cada clube do Transfermarkt é ligado a um time da API por votação: em que time da Série A os jogadores contratados jogaram na temporada de chegada. A votação precisa de 3 votos ou mais e de 60% dos votos.
   - O nome do clube precisa ter alguma palavra em comum com o do time, para descartar clubes de uma mesma rede (por exemplo, RWDM → Botafogo).
   - Times sub-20 e B ficam de fora.
2. **Contratação.** É toda chegada a um clube que estava na Série A na temporada de chegada. Chegadas de janeiro a setembro contam na temporada do ano; de outubro a dezembro, na seguinte.
3. **O que fica de fora:**
   - voltas de empréstimo;
   - promoções da base;
   - trocas de registro do mesmo clube (por exemplo, Botafogo associação → SAF).
4. **Empréstimo que vira compra.** Quando o fim do empréstimo e a compra acontecem em até 60 dias, os dois registros viram uma contratação só, e os valores somam.
5. **Ligação com o jogador.** O jogador é ligado pela data de nascimento (±1 dia) e por um nome em comum. Na falta disso, vale o único jogador do elenco do clube com aquele nascimento.
   - Quem não aparece em nenhum elenco da Série A na API (que lista até os inscritos sem minutos) é marcado como "não inscrito". Esse jogador entra no gasto do clube, mas não nas taxas.

## Métricas

- **Uso:** minutos jogados na Série A divididos pelos minutos possíveis, ou seja, os jogos do clube desde a chegada até a saída ou o fim da temporada seguinte, vezes 90.
- **Nível:** nota menos a média da posição na Série A da temporada, encolhida pelos minutos (M = 625).
- **Entrega:** soma de (nota − nota de reposição) × minutos/90. A nota de reposição é o percentil 25 da posição entre quem jogou 900 minutos ou mais.
- **Acerto:** uso ≥ 50% e nível ≥ 0. Taxas só para quem é inscrito e tem 450 minutos possíveis ou mais.

## Resultados (dezembro de 2026)

As 967 contratações vêm de 29 clubes. O gasto com compras soma cerca de € 1,4 bilhão, e 928 contratações são avaliáveis.

- Cerca de 1 em cada 7 reforços vira titular com nota acima da média da posição.
- **Preço:** a taxa de acerto vai de 15% (sem custo) a 38% (€ 7 mi ou mais), mas fica parecida entre € 0 e € 3 mi. A correlação de Spearman entre preço e uso é de 0,14, e entre preço e nível, de 0,12.
- **Idade:** só 7% dos jovens de até 22 anos acertam, contra 23% dos que têm 30 ou mais.
- **Origem:** quem chega da América do Sul acerta menos (12%) que quem vem da Série A (18%) e da Europa (20%).
- **Validação:** com validação deixando uma temporada de fora, o AUC é 0,55 só com o preço e 0,64 com preço, idade e origem.

## Como rodar

```bash
python analises/contratacoes/analise.py saida.json   # ~10 s
```
