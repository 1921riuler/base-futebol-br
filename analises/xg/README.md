# xG próprio (2020-2026)

Um modelo de gols esperados treinado nos chutes da Série A, e o que ele diz sobre times e jogadores: quem teve sorte, quem finaliza bem e quem vai regredir.

Página: https://1921riuler.github.io/xg-proprio/

## Dados

- **Chutes:** `fut_data/dados/raw/chutes/sofascore_chutes_todos.json`, do endpoint `shotmap` do Sofascore, coletado no navegador por `fut_data/coleta/sofascore_shotmap.js`.
  - 2.660 jogos, 70.668 chutes (gols contra ficam fora) e 6.367 gols.
  - Cada chute tem minuto, jogador, parte do corpo, situação de jogo, posição no campo e o xG do Sofascore (ausente em 2020 e 2021).
- Os chutes um a um **não são publicados**. A página só traz agregados e medidas derivadas.

## Método

- **Geometria:** distância à linha de fundo e ao centro do gol, em metros (campo de 105 × 68 m), e o ângulo de visão do gol de 7,32 m.
- **Modelo:** regressão logística com ridge (1e-3), ajustada por Newton, em quatro níveis: distância, + ângulo, + parte do corpo e situação, + interações (cabeça e falta com a distância).
- **Validação:** deixa uma temporada de fora e treina nas outras seis. Pênaltis valem a taxa de conversão das temporadas de treino.
- **Times:** pontos esperados pela distribuição de Poisson do xG de cada jogo.
- **Jogadores:** gols menos xG sem pênaltis, com encolhimento empírico de Bayes para estimar a habilidade (mínimo de 30 chutes para a persistência).

## Resultados

- Log-loss 0,240 e AUC 0,807, contra 0,303 e 0,500 da taxa média de gol.
- Contra o xG do Sofascore, em 51.415 chutes de 2022 a 2026: AUC 0,804 × 0,831. O do Sofascore soma 5,8% a mais que os gols reais.
- **Times:** finalização (gols − xG) de um ano para o outro tem correlação de −0,10. O xG criado e o cedido têm 0,49.
- **Jogadores:** 252 pares de temporadas seguidas, correlação de 0,05. O desvio-padrão da habilidade é de 1,4 gol a cada 100 chutes, contra 3,8 só de sorte.
- **1º turno:** o saldo de xG prevê o saldo de gols do 2º turno (r 0,61) um pouco melhor que o saldo de gols (0,57), com faixas que se sobrepõem.

## Como rodar

```bash
python analises/xg/analise.py saida.json   # ~10 s
```

Para atualizar os chutes, rode `sofascore_shotmap.js` numa aba do Sofascore e baixe o JSON.
