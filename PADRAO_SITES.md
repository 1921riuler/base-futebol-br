# Padrão dos sites de análise

Todo projeto novo (ou revisado) segue este padrão. Os sites são estáticos, publicados no GitHub Pages da organização `1921riuler`, e a página de cada um lê um `dados.json` gerado pela análise.

## 1. Estrutura de um projeto

| Peça | Onde | Conteúdo |
|---|---|---|
| Análise | `base-futebol-br/analises/<x>/` | `analise.py`, `README.md`; `dados.json` fica no `.gitignore` |
| Site | `C:\Users\riule\<slug>` (repo `1921riuler/<slug>`) | `index.html`, `dados.json`, `README.md`, `.nojekyll`, `publicacoes/` |
| Cartão na página inicial | `1921riuler.github.io/index.html` | um card por projeto |
| Publicação (imagens + legenda) | `analises/posts/` | cartões PNG, `LEGENDAS.md`, `publicar.py` |
| Memória | arquivos `project_*.md` | resumo do projeto e como atualizar |

Ordem para criar o repositório: `git init -b main` → `git add` → `git commit` → `gh repo create 1921riuler/<slug> --public --source . --remote origin --push` → `git ls-remote origin` → ativar o Pages (`gh api -X POST repos/1921riuler/<slug>/pages -f "source[branch]=main" -f "source[path]=/"`).

## 2. Anatomia da página (nesta ordem)

1. **Cabeçalho**: `@1921riuler`, data de atualização, manchete que já dá a conclusão (não o tema), subtítulo curto.
2. **Números-chave** (`.kpis`): 3 a 4 números grandes, cada um com uma frase de contexto.
3. **Publicação**: o carrossel de cartões e a legenda, logo abaixo dos números (ver seção 4). O leitor vê o resultado antes de qualquer detalhe.
4. **Seções de análise**: uma por pergunta, cada uma com título que é a conclusão, gráfico e uma frase que diz como ler.
5. **Limites** e **Método**: o que não entra, onde está o código.
6. **Rodapé**: fontes dos dados e link para "Outros projetos".
7. Script do GoatCounter antes de `</body>`.

Regras de leitura: manchetes dizem o achado; o gráfico mostra uma coisa só; toda estimativa vem com faixa de incerteza quando existe; o clube em foco (Cruzeiro) pode aparecer em destaque.

## 3. Visual

- Cores: fundo `#0b1210`, superfície `#141d1a`, linha `#26332e`, texto `#eaf1ee`, apagado `#9bada6`, destaque `#43c493`, quente `#ff8f6b`, alerta `#f2c14e`.
- Fontes: Barlow Condensed (títulos) e Inter (texto).
- Dados: `fetch('dados.json',{cache:'no-cache'})`. Função `num()` trata −0. Nunca nomear uma global JS de `top`.
- Contador: GoatCounter (`1921riuler.goatcounter.com`).

## 4. Publicações (imagens)

As imagens são **parte da página**, como uma publicação de rede social, e não um download.

- Formato: 1080×1350 px (4:5), 2 a 5 quadros por projeto. Cada quadro tem a manchete, **um** gráfico fácil de ler, uma frase de leitura e rodapé (`@1921riuler`, endereço do site, fonte).
- Geração: `analises/posts/` (`estilo.py` + `bola_parada.py`, `todos.py`, `lote_a.py`, `lote_b.py`, `lote_c.py`), lendo o `dados.json` de cada site. Saída em `C:\Users\riule\posts\<slug>\`.
- Legenda: `C:\Users\riule\posts\LEGENDAS.md`, uma seção `## <slug>` por projeto; hashtags no fim.
- Inserção no site: `python analises/posts/publicar.py`. Copia os PNGs para `<site>/publicacoes/` e escreve o bloco `<!--publicacao-->…<!--/publicacao-->` logo após `</header>`. Pode rodar de novo sem duplicar.
- Experiência: carrossel que desliza (toque ou setas, teclado também), contador `1/3`, bolinhas, toque na imagem amplia, legenda ao lado (embaixo no celular). Sem botão de baixar.
- Ao mudar os dados de um projeto: regerar os cartões, ajustar a legenda e rodar `publicar.py`.

## 5. Dados e direitos

- Nunca expor chaves de API; credenciais só em `.env`.
- Dados brutos da API-Football e do Sofascore (nível de chute) não são redistribuídos: o site publica só métricas derivadas e agregados.
- Todo número na página precisa poder ser refeito pelo script da análise.

## 6. Fluxo de publicação

1. Rodar a análise e gerar `dados.json`.
2. Montar o site no padrão acima e conferir no navegador (console sem erros).
3. Gerar cartões e legenda; rodar `publicar.py`.
4. Adicionar o card na página inicial.
5. Commit e push (repo do site, repo da base, página inicial); conferir se a página responde.
6. Registrar na memória o que não é óbvio no código.
