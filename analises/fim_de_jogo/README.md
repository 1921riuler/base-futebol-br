# Pontos no fim do jogo

O que acontece depois dos 75 minutos na Série A, de 2020 a 2026. A análise mostra quem ganha e quem perde pontos no fim, quantos pontos cada time deixou escapar quando vencia, e testa se "saber fechar jogo" é habilidade ou sorte.

Página: https://1921riuler.github.io/fim-de-jogo/

## Dados

Os gols vêm do Sofascore, com minuto e acréscimo, nos arquivos `dados/raw/sofascore/sofascore_<ano>.json`, os mesmos do painel de arbitragem. O tempo de acréscimo do segundo tempo vem de `sofascore_acrescimos_<ano>.json`.

Em 2.659 dos 2.660 jogos, a soma dos gols bate com o placar final. O jogo que não bate (Fortaleza x Atlético-MG, 2021) não tem a lista de gols e ficou de fora.

## Medidas

- **Pontos aos 75':** os pontos que o time teria se o jogo acabasse aos 75 minutos.
- **Pontos esperados:** a média de pontos que times com o mesmo placar aos 75' (vencendo por 1, por 2 ou mais etc.) e o mesmo mando fizeram nas **outras** temporadas. "Acima do esperado" é a diferença entre os pontos reais e esses pontos esperados.
- **Pontos perdidos vencendo aos 75':** os pontos que escaparam nos jogos em que o time vencia aos 75'.
- **Pontos perdidos na frente:** os pontos que escaparam nos jogos em que o time esteve na frente em algum momento.
- **Viradas sofridas e feitas.**

## Habilidade ou sorte

| Correlação | 1º x 2º turno | Temporada x seguinte |
|---|---|---|
| Pontos acima do esperado depois dos 75' | 0,04 (IC90 −0,09 a 0,17) | 0,06 (−0,08 a 0,20) |
| Pontos até os 75' | 0,43 (0,31 a 0,53) | 0,45 (0,32 a 0,57) |

Para medir o papel do acaso, cada jogo foi sorteado a partir do placar aos 75'. Esse sorteio espalha os times em ±4,6 pontos por temporada; o espalhamento real é de ±5,4. Cerca de 73% da variação no fim dos jogos é, portanto, o que a sorte sozinha produziria.

O restante é pequeno e reflete em parte a força dos elencos, porque a medida não desconta a qualidade do time. Por isso Palmeiras e Flamengo lideram o acumulado de 2020 a 2026.

## Como rodar

```bash
python analises/fim_de_jogo/analise.py saida.json   # lê FUT_DADOS ou ./dados; leva cerca de 1 minuto
```
