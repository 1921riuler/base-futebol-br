# Brasileirão Feminino A1 (2016-2026)

Painel da liga com campeões, classificação, tabela geral e artilheiras. Compara a liga com a Série A masculina dos mesmos anos.

Página: https://1921riuler.github.io/brasileirao-feminino/

## Dados

Os dados vêm da API-Football (liga 74). Estão no cache do fut_data, coletados por `coleta/coletar_feminino.py` em cerca de 70 requisições.

- `fixtures_74_<ano>.json`: jogos e placares de 2016 a 2026.
- `fixlote_74_<ano>_<n>.json`: escalações e eventos de cada jogo, de 2019 a 2026, em lotes de 20 jogos (`/fixtures?ids=`).
- **Para comparar:** `fixtures_71_<ano>.json`, da Série A masculina.

Limites da API nesta liga:

- não há estatística por jogadora em cada jogo, nota nem assistências;
- `/players` devolve jogadores do masculino, sem estatísticas;
- faltam escalações de 30 jogos em 2019 e de 38 em 2025, mas os gols desses jogos estão quase todos;
- a fase final de 2018 e de 2019 não está na API: o campeão desses anos vem da CBF.

## Método

- **Gols:** vêm dos eventos, sem gols contra e sem pênaltis perdidos.
- **Minutos:** a titular joga do início até sair ou ser expulsa; a reserva, da entrada até o fim. No evento `subst`, `player` é quem sai e `assist` é quem entra.
- **Equilíbrio (razão de Noll-Scully):** desvio-padrão dos pontos por jogo dividido pelo desvio que uma liga de times iguais teria. Simulado 400 vezes, com o mesmo calendário e as mesmas frequências de vitória do mandante, empate e vitória do visitante. Só entram jogos de fase de liga.
- **4 primeiros contra o resto:** aproveitamento dos quatro melhores da fase de liga nos jogos contra os outros times.

## Resultados (fase de liga, média dos anos)

- **Títulos:** o Corinthians ganhou 7 dos 11 títulos, seis seguidos entre 2020 e 2025. Em 2026 o São Paulo venceu a final contra o Corinthians.
- **Comparação com o masculino:**

| Medida | Feminino | Masculino |
|---|---|---|
| Gols por jogo | 3,0 | 2,4 |
| Goleadas (4 gols ou mais) | 15% | 3% |
| Aproveitamento dos 4 primeiros contra o resto | 82% | 65% |
| Equilíbrio (Noll-Scully) | 1,94 | 1,72 |

- **2026:** foi a temporada mais equilibrada. A liga teve 18 times, e os 4 primeiros fizeram 77% dos pontos contra o resto.
- **Artilheiras de 2019 a 2026:** Vic Albuquerque (54), Cristiane (53) e Jheniffer (45).

## Como rodar

```bash
python analises/feminino/analise.py ../brasileirao-feminino/dados.json   # ~10 s
```
