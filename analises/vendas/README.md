# Quem revela e quem vende (2015-2026)

As vendas com valor pago dos clubes que passaram pelas Séries A e B: quem vende, para onde, com que idade, quanto vem da base e o que aconteceu com o valor de mercado do jogador depois.

Página: https://1921riuler.github.io/quem-revela-quem-vende/

## Dados

- **Transfermarkt:** do [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) (licença CC0), guardados em `fut_data/dados/externo`. O retrato usado é de 05/09/2026.
  - `transfers.csv.gz` (transferências);
  - `players.csv.gz` (nascimento e posição);
  - `clubs.csv.gz` (campeonato dos clubes);
  - `player_valuations.csv.gz` (histórico de valor de mercado).
- **API-Football:** elencos das Séries A e B de 2015 a 2026 (cache `players_71_*` e `players_72_*` e `core.fct_jogador_temporada`). Servem só para ligar os clubes.

## Regras

1. **Clubes.** Cada clube do Transfermarkt é ligado a um time da API por votação: em que time os jogadores que saíram ou chegaram jogaram, no ano ou no anterior (saídas) e no ano ou no seguinte (chegadas). A votação precisa de 4 votos ou mais e de 30% dos votos.
   - O nome precisa ter alguma palavra em comum com o do time, com 5 letras ou mais nos dois lados quando a comparação é parcial.
   - Os times de base (U-xx, Youth, B) vão para o clube principal de mesmo nome, com acento. Quando o nome é outro ("Inter U20"), o time de base é ligado pelas promoções sem valor ao time principal.
2. **Venda.** É toda transferência com valor maior que zero saindo desses clubes, de 2015 até o retrato. Transferências entre registros do mesmo clube ficam de fora.
3. **Destino.** Vem do campeonato do clube comprador (`clubs.csv`). Fora das ligas cobertas, vem de palavras do nome (China, Catar, Emirados, Japão etc.); o que não é reconhecido fica em "Outros".
4. **Base.** O jogador conta como da base quando passou pelo clube antes dos 18 anos ou não tem registro de chegada vinda de fora. Voltas de empréstimo não contam como chegada.
   - Quem não é da base é "revenda". O custo é a soma do que foi pago desde a última chegada; valor desconhecido deixa o custo desconhecido.
5. **Depois da venda.** É o maior valor de mercado nos três anos seguintes dividido pelo preço. Só entram as vendas ao exterior até 05/09/2023. A tabela mostra a mediana com intervalo de 90% por bootstrap, e uma regressão linear do logaritmo da razão contra idade, ano e região.

## Resultados (dezembro de 2026)

Foram 694 vendas, que somam € 3,2 bilhões. Delas, 427 foram ao exterior e renderam € 2,7 bilhões.

- **Para onde vai:** 54% do dinheiro do exterior veio das cinco grandes ligas. A Rússia e a Ucrânia vêm em segundo (€ 434 milhões).
- **Base:** 59% da receita veio de jogadores formados no próprio clube. O Botafogo (9%) e o Bragantino (0%) vivem de revenda.
- **Idade:** a idade mediana dos vendidos ao exterior subiu de cerca de 21,5 anos (2016-2018) para 23,4 (2025).
- **Depois da venda:** o jogador chegou a valer 1,5 vez o preço, e 37% chegaram ao dobro. Vender mais jovem não deixou mais dinheiro na mesa (1,3× para quem tinha até 19 anos, contra 1,8× para quem tinha 27 ou mais).
- **Destino e valorização:** os vendidos para Portugal chegaram a 2,0× (efeito de +53% na regressão, com erro-padrão de 0,19 no logaritmo), e os vendidos para o Oriente Médio, a 0,9×.

## Limites

- **Cobertura:** o dataset só tem a carreira de quem ainda joga nas ligas que ele cobre, então faltam vendas antigas.
- **Valores:** são estimativas do Transfermarkt, sem bônus nem porcentagens de revenda. Empréstimos com taxa aparecem como venda.

## Como rodar

```bash
python analises/vendas/analise.py saida.json   # ~25 s
```
