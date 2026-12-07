# 0009 — Um canvas se desenha sobre outro por source-over

**Status:** Proposta (07/12), à espera do aceite do Mateus
**Data:** 2026-12-07
**Driver ★:** fidelidade às regras da pixel art

## Contexto

O teste de uso de 06/12 achou que não há como pôr um canvas sobre outro. A cena que junta um
sprite feito por mapa de caracteres (`from_rows`, como a poção de `examples/pixel`) com uma
forma preenchida, ou um personagem sobre um cenário, precisa abrir `canvas.pixels` e escrever
numpy à mão, e o numpy é justamente o que o `AGENTS.md` tira da cena (a aritmética de array mora
em `grid/arrays.py`).

A docstring de `grid/canvas.py` diz que toda escrita SOBRESCREVE o pixel, transparente incluído,
e que misturar cores não é trabalho do canvas. Essa regra é dos pintores de uma cor (`paint`,
`span`, `rect`): é o que abre o meio de uma moldura. Para um canvas inteiro ela não serve: o
fundo transparente do sprite apagaria o cenário num retângulo.

A saída suave já mistura: `smooth.coverage.fill` pinta por `grid.arrays.blend`, source-over em
alfa não pré-multiplicado.

## Alternativas consideradas

| Opção | Ganha | Perde | Por que não |
|---|---|---|---|
| Copiar todos os pixels, transparentes incluídos | a regra "toda escrita sobrescreve" vale sem exceção | o fundo do sprite apaga o cenário | não serve para o que foi pedido |
| Copiar só os pixels de alfa diferente de 0, sem misturar | simples; na pixel art (alfa 0 ou 255) é o que se quer | a borda de um desenho suave (alfa parcial) sobrescreve o fundo e vira um furo meio transparente | erra em silêncio na saída suave |
| Recusar figura com alfa parcial | a regra de não misturar fica de pé | a saída suave não se compõe | metade da biblioteca fica de fora |
| **Source-over, a mesma conta do `blend` da saída suave** | na pixel art é a cópia dos pixels opacos, e o transparente deixa o fundo; na suave é a composição certa | o canvas passa a ter uma escrita que mistura | — |

## Decisão

**`Canvas.overlay(picture, x, y)` desenha `picture` com o canto superior esquerdo em (x, y),
cortado nas bordas, por source-over em alfa não pré-multiplicado.** Pixel de alfa 0 deixa o
fundo como está; alfa 255 o substitui; alfa parcial mistura pela mesma fórmula do `blend` da
saída suave, arredondada do mesmo jeito. A conta fica em `grid/arrays.py`.

`paint`, `span` e `rect` continuam sobrescrevendo, e a docstring do módulo diz as duas coisas.

A saída pixel não muda: sobre pixel art (alfa 0 ou 255), `overlay` não cria alfa parcial.

## Consequências

- Uma cena junta sprites e formas sem numpy.
- Se o Mateus recusar este ADR, o commit `feat:` do `overlay` sai antes do push.
