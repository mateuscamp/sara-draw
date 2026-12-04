# 0008 — O `stray_cells` conta o custo da ordem dos degraus

**Status:** Aceita (07/11, decisão do Mateus)
**Data:** 2026-11-07
**Driver ★:** fidelidade às regras da pixel art

## Contexto

O `AGENTS.md` diz que todo detector é 0 em pixel art limpa, e a docstring de
`ai_draw.pixel.defects` diz o mesmo. É isso que deixa a bancada valer como catraca: um número
acima de 0 é defeito, e o placar só desce.

O `stray_cells` (06/11) conta as células com o centro a mais de 1,5 px do caminho. É a única
medida que vê uma linha limpa no lugar errado. Ele nasceu com 1,0 px; o Mateus subiu para 1,5
em 07/11, porque a 1,0 ele contava os círculos limpos da bancada (48 células).

A 1,5 o problema continua, só que mais longe. Pôr os degraus em ordem tira o círculo do caminho,
mais quanto maior o raio e conforme onde cai o centro. Medição de 07/11, raios de 10 a 130 com
quatro centros por raio, com as células iguais às do `main`:
- raio 20: 0,49 px; raio 100: 1,375 com o centro num canto de pixel e 1,72 a um quarto de pixel;
- o primeiro a passar de 1,5 é o raio 69, a um quarto de pixel (1,52); com o centro num canto, o
  raio 79;
- até o raio 100, 54 de 364 círculos têm alguma célula acima de 1,5; o raio 120 chega a 2,37;
- o círculo de raio 105 com centro inteiro conta 8, com L, `wobble` e degrau brusco em 0.

A bancada só não vê porque seus círculos são raios múltiplos de 10 com o centro num canto, e
esses ficam abaixo de 1,5 até o 100 (1,375 no 100); ela mede o `stray_cells` só nos raios 16 e 100.
Um caso novo na bancada, ou um círculo de usuário, quebra a regra sem que haja defeito para
corrigir: o pixel está onde a regra da ordem pede.

## Alternativas consideradas

| Opção | Ganha | Perde | Por que não |
|---|---|---|---|
| Subir o limiar de novo, a 2,5 px | a regra "0 em arte limpa" volta a valer na faixa medida | o detector fica cego para S fora do lugar por até 2,5 px; e o raio 130 já passa de 2 | a mesma conta volta no próximo raio |
| Limiar que cresce com o raio ou com a curvatura | 0 em todo círculo limpo | o detector passa a saber o que é círculo; quem lê o número já não sabe o que ele mede | mistura medir com desculpar |
| Mudar a ordenação para não tirar o círculo do lugar | resolve na raiz | é outra decisão, sobre a troca entre degrau em ordem e lugar exato, com o seu próprio custo | não cabe neste ADR; fica pendente no `PLANO.md` |
| **Assumir que o `stray_cells` conta o custo da ordem** | o número diz a verdade sobre o lugar; a catraca segue valendo, porque o placar só desce | a regra "todo detector é 0 em arte limpa" ganha uma exceção | — |

## Decisão

**O `stray_cells` deixa de ser 0 em pixel art limpa.** Ele conta o lugar, e o lugar tem um
custo conhecido: a ordem dos degraus num círculo grande. Os outros detectores seguem 0 em arte
limpa.

**A catraca não muda.** O placar continua só podendo descer, e caso novo na bancada entra com o
valor que mede. Um `stray_cells` acima de 0 num círculo limpo não é defeito a corrigir; num
círculo de raio múltiplo de 10 até 100 com o centro num canto, como os da bancada, é. Os outros
raios inteiros não servem de fronteira: com o centro num canto, os raios 79, 81, 87, 91, 93, 95,
96 e 98 já passam de 1,5, o 79 com 1,57 em 8 células.

**Texto que entrou com o aceite:**

Em `AGENTS.md` (Bancada de defeitos, linha 102), no lugar de "Todo detector é 0 em pixel art
limpa.":

> Todo detector é 0 em pixel art limpa, menos o `stray_cells`, que conta também o custo da ordem
> dos degraus: num círculo grande ele passa de 0 sem defeito (ADR-0008).

Na docstring de `src/ai_draw/pixel/defects.py` (linha 4), no lugar de "Every detector is 0 on
clean pixel art, so the bench (``tests/bench``) can hold the score of the rasterizer and only let
it go down.":

> Every detector but ``stray_cells`` is 0 on clean pixel art; that one also counts what keeping
> a wide circle's steps in order costs its place (ADR-0008). The bench (``tests/bench``) holds
> the score of the rasterizer and only lets it go down.

## Consequências

**Ganha:** o número continua medindo o que diz medir, a distância ao caminho. A bancada segue
como catraca, e o custo da ordem fica visível em vez de escondido por um limiar maior.

**Perde:** quem lê um `stray_cells` acima de 0 precisa saber se a forma é um círculo grande antes
de tratá-lo como defeito. A regra do `AGENTS.md` fica com uma exceção.

**Aceito conscientemente:** a fronteira entre custo e defeito não está no detector. Está neste
ADR e na pendência do `PLANO.md`, até que a ordenação mude ou o Mateus decida outra coisa.

## Governança

Mudar o limiar ou tirar a exceção pede ADR novo. O teste que fixa o limiar fica em
`tests/pixel/test_defects.py` (1,5 px não conta, 1,51 conta), e o placar em
`tests/bench/score.json`.
