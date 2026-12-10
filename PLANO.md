# sara-draw — decisão 1: como estruturar a biblioteca vetorial com saída suave e pixel art

**Bottom line** — um pacote Python só (monólito modular) com cinco camadas de import em
sentido único (`geometry → grid → pixel | smooth → io`), a saída pixel feita primeiro e
governada por detectores de defeito no portão · inverte se a saída suave virar produto à
parte, com usuários que não querem a pixel (aí vale separar em dois pacotes).

Decisões de 31/10 (do Mateus): Python; API em inglês; numpy + Pillow; GPL-3.0; nome
`ai-draw` / `ai_draw` (desde 10/12, `sara-draw` / `sara_draw`, ADR-0011); tipos checados por
basedpyright e Ruff; desenvolvimento por TDD (contrato em `AGENTS.md`). Ainda sem repositório.
Ao fim da implementação, `/code-audit`.

## O diferencial

Lib vetorial suave já existe (cairo, skia, aggdraw). O raro é levar vetor a pixel art
**sem os defeitos que o pixel artist evita**. Medido em 31/10 na cena de referência do código Lua
anterior, ampliada 10x: o coração (forma grande e cheia) sai bem; a estrela fina se parte em pedaços
soltos; a onda de traço 2 px engorda, afina e tem degraus desiguais. O pacote existe para
consertar isso, e o README mostra o antes e o depois.

Limite honesto: abaixo de uns 20 px nenhuma regra substitui a decisão pixel a pixel. O mapa
de caracteres (`from_rows`) é ferramenta de primeira classe para o detalhe pequeno; o vetor
fica com as formas médias e grandes, e os dois se compõem na mesma tela.

## Drivers

| ★ | Característica | Origem (frase do problema) | Como se mede |
|---|---|---|---|
| ★ | Fidelidade às regras da pixel art | "a estrela se parte, a onda engorda e afina" | detectores na bancada: pixels soltos, componentes a mais, cantos em L, degrau irregular, variação de espessura, assimetria; meta 0 em cada caso da bancada |
| | Determinismo | regra de ofício: "mesmo resultado sempre" | mesma cena renderizada 2x (e em 2 processos) dá o mesmo hash de pixels |
| | Testabilidade por agente | o código é escrito e verificado por agente | `uv run pytest` headless, sem rede, suíte inteira < 10 s |
| | Legibilidade do erro visual | "o pixel artist vê o defeito, o teste tem de ver" | gabarito em mapa de caracteres: a falha imprime o desenho esperado e o obtido |
| | Instalação simples | portfólio: quem testa instala e roda | `pip install sara-draw` sem compilador, em 3.11+, só wheels de numpy e Pillow |
| | Ciclo ao vivo | origem: "arte vetorial em tempo real" (MagmaDev) | cena de 256×256 redesenhada em < 200 ms após salvar o script |
| | Proveniência limpa | o código de origem é privado, todos os direitos reservados | nenhum asset, paleta ou constante de jogo de origem no repositório (revisão a cada PR de exemplo) |

## Quantum atual

Um só: o pacote `sara_draw`, instalado como biblioteca e CLI, sem dado próprio além dos
arquivos que o usuário passa e recebe. Não há rede, serviço nem banco; nenhum driver de
modularidade pede distribuir, então a conversa é só de módulos dentro do pacote.

## Dimensões emaranhadas

- **Representação da tela** — se o tipo do canvas mudar (lista de tuplas → `ndarray`),
  pixel, smooth, grid e io mudam juntos. Por isso é decidido agora: `ndarray` uint8 H×W×4,
  dono `grid/canvas.py`.
- **Convenção de amostragem** — se o centro do pixel deixar de ser (x+0,5, y+0,5), muda o
  preencher, a linha, o prender na grade e todo gabarito de teste. Fixada no ADR-0001.
- **Pillow** — se o desenho usar `ImageDraw`, a saída pixel herda as escolhas dele (um
  projeto anterior mediu 8 px diferentes no `rounded_rectangle`). Pillow fica preso em `io/`.
- **Licença** — GPL-3.0 obriga quem distribui um programa que usa a lib a abrir o programa
  sob GPL; a escolha muda quem pode adotar o pacote, não o código (ADR-0003).

## Opções

| Opção | Ganha | Perde | Driver afetado | Viável? |
|---|---|---|---|---|
| Pacote único, camadas com fronteira testada | um `pip install`, um portão, refatorar entre camadas é barato | a saída suave carrega a pixel junto | ★ e testabilidade | sim, escolhida |
| Dois pacotes (`sara-draw-core` + `sara-draw-pixel`) | quem quer só suave instala menos | dois releases, versões casadas, contrato público entre eles cedo demais | testabilidade, instalação | não: nenhum usuário pediu só a suave |
| Desenhar com `ImageDraw` do Pillow e corrigir depois | menos código | os defeitos nascem fora do nosso controle; o L e o degrau já vêm feitos | ★ | não |
| Núcleo em Lua (porte zero) chamado do Python | reaproveita 1.400 linhas | duas linguagens, runtime extra, contra a decisão "Python" | instalação | não: decisão tomada |

## Trade-off da escolhida

A pixel art desta lib cabe em telas de 16 a 256 px: numpy dá folga de sobra para o ciclo ao
vivo (< 200 ms) sem extensão em C. O custo é a saída suave nascer acoplada ao pacote pixel e
o tamanho da instalação (numpy ~20 MB + Pillow ~5 MB) para quem só quer gerar um PNG.

## Arquitetura

```
src/sara_draw/
  geometry/    Python puro, ponto flutuante, sem pixel
    path.py          move_to, line_to, quad_to, cubic_to, close, polygon, ellipse,
                     rect, rounded_rect, join, flatten
    transform.py     afim 2D (a matrix do SVG); seno/cosseno exatos em 90°
    midline.py       a linha do meio de uma forma mais fina que uma largura dada
  grid/        a grade de pixels (numpy); porte de um kit de grade anterior, só o núcleo
    canvas.py        Canvas (ndarray H×W×4 uint8), paint, span, rect, copy, enlarged
    arrays.py        máscaras numpy: o único módulo com aritmética de array (tipagem)
    noise.py         speckle com semente obrigatória
    rows.py          from_rows / to_rows: sprite por mapa de caracteres + legenda
    outline.py       outline (1 px calculado), outlined (pelas 8 vizinhas)
    palette.py       levantar cores, pares quase iguais, famílias, fundir, quantizar
    compare.py       diff pixel a pixel, recolor
  pixel/       saída (c): o trabalho de verdade
    scan.py          scanline com amostra no centro (porte do rasterizador Lua anterior)
    thin.py          o contorno mais fino que um pixel: linha do meio, corte e furo
    fill.py          junta a amostra, a regra do contorno fino e as pontes
    line.py          linha 1 px pixel-perfect: sem L, degraus regulares, curva simétrica
    stroke.py        traço de N px por carimbo de pincel ao longo da linha de 1 px
    snap.py          prender vértices na grade
    cleanup.py       pixel solto, reconectar pontas, preservar parte fina
    across.py        o traço lido de través: corridas por linha e coluna, e as cadeias
    defects.py       os detectores: medem, nunca mudam pixel
  smooth/      saída (b): cobertura fracionária
    coverage.py      área exata por célula, nonzero/evenodd
    stroke.py        traço por offset do caminho, junta e ponta
  io/          único lugar que toca disco e Pillow
    png.py           ler e gravar PNG
    scene.py         roda a cena (draw() -> Canvas), com a pasta dela importável
    live.py          vigia a cena, redesenha, o imv recarrega
  cli.py       sara-draw render | watch | diff | palette
tests/<camada>/test_<modulo>.py · tests/architecture/ · tests/bench/
docs/adr/
```

Importação permitida (ADR-0001, teste em `tests/architecture/`):

| Camada | Importa do pacote | Terceiros |
|---|---|---|
| `errors` | nada | nenhum |
| `geometry` | errors | nenhum |
| `grid` | errors | numpy |
| `pixel` | errors, geometry, grid | numpy |
| `smooth` | errors, geometry, grid | numpy |
| `io` | errors, grid | numpy, Pillow |
| `cli.py` | todas | — |

`pixel` e `smooth` não se importam: o que for comum desce para `geometry` ou `grid`.

## A saída pixel, peça por peça

1. **Preencher** (porte direto): amostra no centro do pixel, intervalo semiaberto em y,
   regras nonzero e evenodd. Base de comparação de tudo que vem depois.
2. **Linha de 1 px pixel-perfect**: a curva achatada vira caminho 8-conexo, e todo canto em
   L perde o pixel do meio (o filtro "pixel perfect" do Aseprite). Depois, os degraus de cada
   trecho viram corridas constantes (1:1, 1:2, 1:3...) ou alternadas de forma simétrica,
   nunca 2-3-2-4.
3. **Curva simétrica**: elipse e arco por octante, espelhados; o ponto flutuante não decide
   qual lado ganha o pixel.
4. **Traço de N px**: carimbo de um pincel fixo (quadrado ou disco já rasterizado) ao longo
   da linha de 1 px, em vez de quadrilátero por segmento. A espessura deixa de oscilar porque
   o pincel é o mesmo em todo ponto.
5. **Parte fina sem quebrar**: hipótese a medir, preencher = amostra no centro ∪ linha de
   1 px do próprio contorno. A linha é sempre conexa, então a ponta da estrela não se solta.
   Se engordar demais as formas grandes, vale só onde a forma é mais fina que ~2 px.
6. **Limpeza pós-raster**: tirar pixel solto, religar ponta separada por 1 px, desfazer L
   que sobrou entre peças.
7. **Grade e cor**: contorno de 1 px calculado, paleta fechada por famílias, quantizar sem
   pontilhado e sem meio-tom (alfa só 0 ou 255).

## Fitness functions

| Driver | Checagem | Tipo | Onde roda | Falha quando |
|---|---|---|---|---|
| ★ Fidelidade | `tests/bench/`: detectores sobre a bancada (estrela, onda 2 px, coração, círculos r 2–16, retas até 1:6); placar em `tests/bench/score.json` | holística, contínua | pytest / CI | algum detector piora em relação ao placar gravado (catraca: só desce), ou o caso que a fase fechou volta a ser > 0 |
| ★ Fidelidade | gabaritos em mapa de caracteres por função de `pixel/` | atômica, contínua | pytest | o pixel obtido difere do mapa |
| Fronteiras | `tests/architecture/test_imports.py`: a tabela de importação acima, sem ciclo | atômica, contínua | pytest / CI | camada importa fora da tabela; `PIL` fora de `io/` |
| Determinismo | renderizar a bancada 2x, inclusive em subprocesso com `PYTHONHASHSEED` diferente | atômica, contínua | pytest | hashes de pixel diferentes |
| Tipos | `basedpyright` em modo `all` (o mais estrito) sobre `src/` e `tests/`; `ruff check` + `ruff format --check` | atômica, contínua | portão local e CI | 1 erro ou aviso; `# type: ignore` / `noqa` sem motivo escrito na linha |
| TDD | o relatório de cada tarefa traz a linha do vermelho (falha na asserção) antes do verde | manual, a cada tarefa | agente, conferido pelo Mateus | teste novo sem vermelho mostrado |
| Testabilidade | duração da suíte | holística, contínua | CI | > 10 s |
| Legibilidade por agente | arquivo ≤ 400 linhas, função ≤ 40, nomes genéricos proibidos | atômica, contínua | pytest | qualquer violação fora da lista de isenções com ADR |
| Instalação | `uv build` + instalar a wheel num venv limpo e rodar `sara-draw render` num exemplo | holística, acionada | CI no release | falha de instalação ou de render |
| Ciclo ao vivo | render de cena 256×256 medido na bancada | holística, acionada | à mão antes do release | > 200 ms |
| Proveniência | revisão de todo PR que adiciona exemplo, paleta ou sprite | manual, a cada PR | Mateus | algo dos projetos de origem além do núcleo genérico |
| Paridade do porte (fase 1) | cena de referência rodada no `luajit` local vs o mesmo desenho em Python | holística, acionada | à mão, fora do CI (fonte privada) | 1 pixel diferente |

## Fases

| Fase | Entrega | Pronto quando |
|---|---|---|
| 0 | Esqueleto: `uv`, ruff, basedpyright, pytest, `tests/architecture/`, AGENTS.md, ADRs | portão verde num pacote vazio; o teste de fronteira visto falhar com um import proibido de propósito |
| 1 | geometry + `pixel/fill` + `io/png` + `sara-draw render` | paridade pixel a pixel com o Lua na cena de referência |
| 2 | grid (canvas, rows, outline, compare) + `sara-draw watch` com imv | sprite de exemplo novo sai por `from_rows` |
| 3 | `pixel/defects` + bancada + placar do antes | números de hoje gravados em `score.json` |
| 4 | linha 1 px pixel-perfect, degraus regulares, curva simétrica | L e degrau irregular em 0 na bancada |
| 5 | traço de N px por pincel, parte fina, limpeza | estrela em 1 componente, onda com espessura constante |
| 6 | paleta: famílias, fusão, quantização | cor fora da paleta reprova |
| 7 | smooth (cobertura exata, traço por offset) | coração e onda a ≤ 1/255 por canal do `FreeTypePen` |
| 8 | portfólio: README com antes/depois (contra `skimage.draw` e o raster cru), galeria, exemplos novos, `sara-draw lint` | tudo gerado por `sara-draw render` |
| 9 | `/code-audit` sobre o pacote inteiro | achados confirmados resolvidos ou registrados |

A saída pixel vem antes da suave: é o driver ★, e a suave reaproveita a geometria pronta.
Cada fase julga o ganho contra a saída da fase anterior, com o mesmo número de etapas dos
dois lados, nunca contra o raster cru.

## ADRs

- `docs/adr/0001-pacote-unico-em-camadas.md` · Aceito
- `docs/adr/0002-numpy-e-pillow.md` · Aceito
- `docs/adr/0003-licenca-gpl-3.md` · Aceito
- `docs/adr/0004-porte-dos-repositorios-privados.md` · Proposto
- `docs/adr/0005-trilhos-python.md` · Aceito
- `docs/adr/0006-hypothesis.md` · Aceito
- `docs/adr/0007-contrato-de-mudanca.md` · Aceito
- `docs/adr/0008-stray-cells-conta-o-custo-da-ordem.md` · Aceita
- `docs/adr/0009-canvas-sobre-canvas.md` · Aceita
- `docs/adr/0010-saliencia-de-borda-no-traco-largo.md` · Aceita

## Inspirações (pesquisa de 31/10)

Conferidas na página de cada projeto. O que copiar exige licença compatível com GPL-3.0;
o resto é leitura.

| Para | Projeto | Licença | Uso |
|---|---|---|---|
| `pixel/line` | Alois Zingl, "A Rasterizing Algorithm for Drawing Curves" (zingl.github.io/bresenham.html) | MIT | base de reta, elipse e Bézier inteiras, com a mesma família servindo à versão AA; pode portar |
| `pixel/line` | Pixelorama, `PixelPerfectDrawer` em `src/Classes/Drawers.gd` | MIT | remoção de L em janela de 3 pixels; pode portar |
| `pixel/line` | Superpixelator (Inglis, Vogel e Kaplan, NPAR 2012/2013; porte C++ DarkDefender/superpix) | porte GPL-3.0 | o mesmo problema, resolvido para linha: rasterizar vetor com as convenções do pixel artist. Ler os papers antes da fase 4 |
| `pixel/line` | Aseprite (`intertwiners.h`, `algo_line_perfect`) | EULA, não é open source | só leitura; nada de código |
| `pixel/stroke` | embedded-graphics (Rust) | MIT/Apache-2.0 | traço grosso pixel-exato com alinhamento dentro/fora/centro |
| `pixel/defects` | Kopf e Lischinski, "Depixelizing Pixel Art" (jerith/depixel) | MIT | heurísticas de ambiguidade diagonal (curvas, ilhas, pixels esparsos) para o detector de topologia 8-conexa |
| `pixel/defects` | SpriteKiln (LucasJRamos/spritekiln) | MIT | relatório de QA em números para agente (paleta, silhueta, clipping): o modelo do relatório da bancada |
| `pixel/fill` | exactextract | Apache-2.0 | fração exata de área por célula: hipótese "pinta se a área ≥ limiar" contra a amostra no centro, a medir na fase 5 |
| `smooth/coverage` | svgrasterize.py (aslpavel) | MIT | área com sinal acumulada e `np.cumsum` por linha, estilo font-rs; o modelo direto em numpy |
| `smooth/coverage` | fontTools `FreeTypePen` | MIT | oráculo de teste: o mesmo caminho pela FreeType, comparado ao nosso |
| bancada | scikit-image `skimage.draw` | BSD-3 | o "pixel duro sem regras" contra o qual o placar mostra o ganho |
| `grid/palette` | pyxel (`pal()`), pyxelate | MIT | API de paleta fechada e remapeamento |
| booleanas | skia-pathops | BSD-3 | união/diferença de caminhos para achar a silhueta antes do contorno; fica para depois da fase 8, se pedirem |

**A lacuna**, que é o argumento do README: nenhuma lib Python recebe vetor e entrega as duas
saídas. As suaves (cairo, Skia, AGG, Blend2D) sem AA só limiarizam; as de pixel duro (pyxel,
skimage) não têm Bézier nem regras; as regras existem só como pincel de editor (Aseprite,
Pixelorama) ou em pesquisa abandonada (Superpixelator, 2016). E **não existe validador
reutilizável de regras de pixel art**: o `pixel/defects` pode ser exposto como produto
(`sara-draw lint sprite.png`), funcionando até em arte feita à mão ou por IA.

## Fontes

Porte: código Lua anterior do autor, privado; caminhos e commits ficam em `notes/`, fora do
git. Ideia: vídeo do MagmaDev (YouTube CZ1IU-SkgTE,
14/10/2026), vetor suave em tempo de execução, sem código mostrado.

## Estado

Desde 10/12 (ADR-0011) a distribuição, o import e o comando se chamam `sara-draw` /
`sara_draw`. O registro abaixo, como os ADRs 0001 a 0010, fica com o nome da época: onde ele
diz `ai-draw` ou `ai_draw`, leia `sara-draw` e `sara_draw`.

- Fase 0 (31/10): esqueleto, portão e oito fitness functions em `tests/architecture/`.
- Fase 1 (31/10): `geometry` (path, transform), `grid` (canvas, rows), `pixel` (fill, stroke,
  rounded), `io/png` e `ai-draw render`. Paridade com a cena de referência em Lua: 0 pixel
  diferente em 64×64 (conferência local, fora do git). A saída reproduz os defeitos de
  partida: pontas da estrela soltas, onda de 2 px com espessura irregular.

- Fase 2 (31/10): `from_rows`, `outline` e `outlined`, `diff` e `recolor`, `speckle` com
  semente, `ai-draw watch` (imv, `--also`, `--once`, `--no-viewer`) e o primeiro exemplo
  novo, `examples/potion.py` (mapa de caracteres + contorno calculado). O numpy 2.5 tipa
  comparação de array como `Any`; a aritmética de array ficou em `grid/arrays.py`, a única
  dispensa do modo estrito, e o próprio basedpyright reprova a aritmética fora dele.

- Fase 3 (31/10): `pixel/defects.py` com sete detectores (`orphans`, `components`,
  `l_corners`, `uneven_steps`, `thickness_defects`, `wobble`, `asymmetric_cells`) e a bancada
  em `tests/support/bench_cases.py`, com o placar em `tests/bench/score.json` (catraca: só
  desce). O `wobble` nasceu na fase: o critério do pincel (bloco w×w, nenhum (w+1)²) dava 0
  na onda, cuja largura oscila 3, 2, 3 nas laterais. Placar de partida, só o que não é zero:

  | caso | defeitos |
  |---|---|
  | estrela evenodd | 1 componente a mais (ponta solta) |
  | círculos 1 px, r 3–16 | 168 cantos em L, 80 de wobble |
  | retas 1 px, 1:1 a 1:6 | 48 cantos em L, 30 de wobble (só as inclinações 1:2, 1:4 e 1:6) |
  | losango 1 px | 84 cantos em L, 16 de espessura (bolhas nos vértices) |
  | onda 2 px | 10 de wobble |

  Preenchimentos (coração, círculos r 2–16, estrela nonzero) saem limpos e simétricos.

- Fase 4 (31/10): `pixel/line.py` e `pixel/steps.py`; o `stroke` de 1 px passou a ser a
  linha nova. Cada ponto vira o pixel que o contém (na divisa, o do lado de dentro; na ponta
  de forma simétrica, os dois), Bresenham inteiro liga os pixels (sempre do menor para o
  maior, igual nos dois sentidos), o filtro de L tira primeiro o pixel mais longe da curva
  (decidir pela ordem do caminho girava o círculo) e preserva os vértices de canto, e os
  degraus fora de ordem trocam com o vizinho, decididos todos juntos a cada passada. Placar:
  cantos em L 168/84/48 → 0, wobble 80/30 → 0, espessura do losango 16 → 0; nada subiu.
  Observado montado: círculos grandes (r ≥ 11) leem um pouco octogonais, a passagem do topo
  plano para os degraus é brusca; nenhuma métrica mede redondeza ainda.

- Fase 5 (31/10): traço de N px por pincel ao longo da linha de 1 px (`pixel/stroke.py`): coluna
  de N onde a linha corre deitada, linha de N onde corre em pé, quadrado nos trechos a 45°; em
  largura par o px extra vai para fora da curva, e o anel sai centrado e espelhado. A parte
  fina (`pixel/cleanup.py`): quando as faixas do preenchimento dão mais de uma peça, as células
  do próprio contorno de 1 px que tocam duas peças religam a folga, e só elas. Dois ajustes
  vieram da fase, cada um com teste visto falhar antes: "fino" no detector passou a ser a
  célula cujas corridas transversais são mais curtas que a largura (o escalonado de um traço
  íngreme mantém 2 px por linha e deixou de contar), e o ponto que só encosta numa divisa de
  pixel fica do lado dos vizinhos (o fundo do vale fazia calombo). Placar: estrela evenodd
  1 → 0 componente a mais, onda de 2 px 10 → 0 de wobble; nada subiu. Tempo, cena 256×256:
  traço de 2 px num círculo de raio 100 em 41 ms, preenchimento em 12 ms.

- Fase 6 (31/10): `grid/palette.py`. `Palette` fechada em famílias (`Family.of("wood",
  ["8a5a34 base", ...])`, cada cor numa família só), `foreign` (as cores fora da paleta),
  `quantize` (cor mais próxima ao olho, pelo "redmean", sem pontilhado, alfa só 0 ou 255),
  `collect`, `near_pairs` e `merge` (porte do núcleo genérico: funde quase iguais só dentro
  da família e nunca duas cores que uma peça usa juntas). Comando `ai-draw palette cena.py
  --near N`. Fitness: todo exemplo público declara `PALETTE` e não pode usar cor fora dela
  (`tests/examples`); a poção passou a declarar a dela, com os mesmos pixels.

- Fase 7 (31/10): saída suave. `smooth/coverage.py` dá a área exata de cada pixel dentro
  da forma (área com sinal acumulada por linha, o método do font-rs), com curvas achatadas a
  8 segmentos por pixel (`Path.contours(segments_per_pixel=...)`), e compõe a cor por
  cobertura (`grid/arrays.blend`). `smooth/stroke.py` desloca os dois lados do caminho,
  com ponta redonda, junta redonda do lado de fora das quinas e quina viva do lado de
  dentro. Achado ao medir: o FreeType na resolução da imagem achata curvas grosseiramente e
  erra até 28/255 no coração; o oráculo dos testes passou a ser o FreeType 32× maior, com
  média por bloco, que fica a 0,73/255 da nossa cobertura. Meta cumprida: coração (nonzero
  e evenodd), curva e contorno da onda a ≤ 1/255 do oráculo. A emenda do ADR-0002 foi
  aceita; entraram `fonttools` e `freetype-py` (só teste). Tempo, 256×256: preenchimento
  com raio 100 em 29 ms, traço de 2 px em 37 ms. Montado ao lado da saída pixel, o anel
  suave lê redondo e o pixel, octogonal.

- Fase 8 (01/11): portfólio. `README.md` em inglês, com a imagem comparativa
  (`docs/gallery/compare.png`: `skimage.draw`, raster cru, ai-draw pixel e suave) e a tabela de
  defeitos que `docs/gallery/scores.py` gera; `tests/test_gallery.py` reprova a imagem ou a
  tabela desatualizadas e roda o exemplo de código do README. `ai-draw lint` (meio alfa, pixel
  solto, cores quase iguais e, com `--line`, as verificações de linha; sai com 1 se achar
  algo). Exemplos em `examples/pixel/` (paleta fechada obrigatória; poção e moeda) e
  `examples/smooth/` (moeda suave). Entrou o `scikit-image` (só teste), o último da emenda do
  ADR-0002. Medido: o raster cru repete o placar de partida da bancada; o `skimage.draw` sai
  limpo nas retas e deixa 8 cantos em L e 40 de wobble nos círculos e a ponta da estrela solta.
  A wheel instala num Python 3.11 limpo e o `ai-draw` roda.

- Auditoria python-on-rails (01/11, ADR-0005): portão único `make check` (`scripts/portao.sh`)
  no agente, no hook Stop (`.claude/settings.json`) e no CI (`.github/workflows/check.yml`);
  apertos que já passavam (warning vira erro, `failOnWarnings`, só `ignore` com regra,
  complexidade 8, `.python-version`); supressões e `cast` com `# motivo:`; família de exceções
  `DrawingError(ValueError)` na camada nova `errors`; os desvios das fases 0 a 8 declarados no
  ADR-0005; Hypothesis adiado para depois da fase 9. O grep de supressão da skill não pegava
  diretiva de arquivo do pyright; o portão daqui pega.

- Fase 9 (01/11): `/code-audit` do pacote inteiro em `c7fc3db`, com três revisores
  independentes e cada achado reproduzido. Resolvidos, com teste de regressão visto falhar
  antes: G1 (o laço de degraus oscilava: 142 s num círculo de raio 220, agora 0,01 s), G2
  (configuração solta desligava o portão), A1 (a ponte juntava formas separadas; a revisão
  do conjunto pegou a regressão da própria correção nos anéis finos), A2 (entalhe na quina
  interna do traço suave), A3 (a catraca agora compara com o commit anterior) e A4 (códigos
  de saída do `lint`: 0 limpo, 1 defeito, 2 entrada inválida). Pendentes, sem autorização
  ainda: os achados médios e baixos do relatório da fase, e um novo, que já existia:
  círculos de 1 px a partir do raio 40 têm wobble, e a partir do 200, assimetria.
- Fase 9, médios (01/11): M1 (ponto repetido na linha), M4 (a saída pixel recusa alfa
  parcial; o ADR-0001 citava teste que não existia), M5 (NaN, inf e largura `2.0`), M6
  (recarga do `watch`), M7 (`render` sem permissão de escrita sai 2), M8 (resíduo de
  cobertura gravava cor sob alfa 0), M3 (limite documentado, como no FreeType) e M9
  (verificadores ampliados; o que a AST não vê fica declarado no ADR-0005). M2 em parte: a
  ponta de duas células das elipses estreitas perde as duas metades juntas, e os cantos em L
  da varredura caíram de 76 para 0 em 2.418 elipses; a assimetria caiu de 117 para 49. As 49
  restantes já saem assimétricas do mapeamento ponto a pixel: o Bresenham entre dois pontos
  arredonda o empate a partir da célula menor, e no espelho a célula menor é a outra ponta.
  É provavelmente a mesma causa da assimetria dos círculos grandes; fica pendente com eles,
  junto com os baixos B1–B9.
- Fase 9, baixos (02/11): B1 (ponto isolado do traço suave), B2 (PNG de 16 bits em cinza),
  B3 (cor validada em `outline` e `recolor`), B4 (`components` linear; o custo pelo tamanho do
  caminho ficou como limite no README), B5 (contorno fechado de área zero com 1 px; a área usa
  `math.fsum`, porque o `sum` do 3.11 deixava resíduo), B7 (docstring de `contour_side`), B8
  (`wobble` valida a largura) e B9 (CI em 3.11 e 3.13, actions fixadas por SHA). O B6 ficou de
  propósito: a linha aberta mantém o lado do seu sentido, com o qual o traço largo pareia o
  pixel extra. Resto do M2: a causa não era o desempate das pontas, era o empate bem no meio
  de um trecho, decidido a partir da célula menor. Agora ele vai para o lado de dentro da forma,
  que o espelho preserva. Numa varredura de 3.481 elipses, as assimétricas caíram de 184 para
  2 (`ellipse(40, 40, 1, 1.5)` e a transposta, de 1 px de raio), e dos círculos de raio 60 a 255,
  de 28 para 0. A bancada e a galeria não mudaram.
- Wobble dos círculos de 1 px (02/11): eram 190 de 236 círculos (raio 3 a 120) e 582 de 3.481
  elipses, a partir do raio 19, com degraus como 2, 2, 1, 1, 2, 1, 1. A ordem dos degraus só
  trocava um degrau com o vizinho e ignorava o que fica entre dois iguais, porque numa reta
  esse vaivém é o ritmo (2, 3, 2, 3). Uma reta digital tem no máximo dois tamanhos de degrau;
  um bloco com três ou mais, entre diagonais iguais, é curva e agora é ordenado de uma vez. Os
  lados retos de um polígono (trechos de 3 células ou mais) ficam de fora: sem isso, do
  heptágono em diante os lados perdiam o ritmo e o polígono arredondava. Ficou 0 de 236 e 0 de
  3.481, sem L, quebra ou assimetria nova; polígonos de 5 a 16 lados e quadrados girados iguais
  pixel a pixel; bancada e galeria iguais.
- Redondeza (02/11): o detector `abrupt_steps` conta o degrau com mais que o dobro do seguinte
  numa curva (o topo de 9 seguido de 3 no raio 40, que lia octogonal); o topo de uma forma
  redonda conta pela metade, e quinas e retas não contam. A suavização passa um degrau do
  maior para o menor enquanto um tiver mais que o dobro do outro; no topo, dos dois lados ao
  mesmo tempo, e lados retos ficam de fora. Bancada: círculos de raio 20 a 100 de 64 para 0,
  de raio 3 a 16 de 96 para 16 (sobram os raios 4 e 5 com centro na quina, cujo canto é um
  pixel só entre dois degraus); varredura de elipses de 2.413 para 556, as muito estreitas.
  Simetria, L e wobble iguais; polígonos iguais pixel a pixel. Mudaram o círculo e a onda da
  galeria, aprovados pelo Mateus nas imagens.
- Hypothesis (02/11, ADR-0006): no grupo `dev`, perfil determinístico e sem banco no
  `tests/conftest.py`, `.hypothesis/` no `.gitignore`. Um protótipo descartável mediu o que ele
  acrescenta sobre uma amostra com semente: o contraexemplo encolhido e o viés para as bordas.
  Entraram as quatro propriedades que passam hoje (ida e volta do PNG, `then` associativa, área
  da cobertura suave, linha aberta igual nos dois sentidos fora das divisas), cada uma vista
  falhar com o defeito plantado, e o teste que confere o perfil.
- Wobble das elipses (02/11): a propriedade de elipse com centro e raios quaisquer mostrou que
  146 das 160 elipses com wobble da amostra vinham da suavização da redondeza (f304482): o
  lado longo de uma elipse estreita passava um passo para a perna ao lado da ponta, e o topo
  lia 2, 1, 2. As varreduras em grade, com centro inteiro, não viam. A suavização agora recusa
  a troca que cria um a, b, a de corridas curtas. Amostra de 3.000: wobble de 160 para 14 (as
  14 já existiam antes da suavização, que ainda corrige outras 56); elipses da grade com degrau
  brusco de 556 para 588, o preço de não engordar o traço; círculos, bancada e galeria iguais.
- Triângulo fino (02/11): a propriedade do preenchimento achou a lasca `(1, 20), (1, 21),
  (10, 1)` em duas peças. A ponte só religava vãos de uma ou duas células do contorno; "vãos
  maiores ficam abertos" vinha da fase 5, de antes de a ponte se limitar a uma forma por vez
  (A1). Dentro de uma forma, as células do contorno nos caminhos mais curtos entre as peças
  religam o vão; todos os caminhos mais curtos, para a lasca simétrica continuar espelhada.
  Amostra de 3.000 triângulos: em pedaços de 91 para 0, pixel solto de 60 para 2; 200 lascas
  simétricas continuam espelhadas; bancada e galeria iguais.
- Lasca fina em toda a extensão (02/11, decisão do Mateus: "Sim, vira contorno"): um contorno
  mais fino que um pixel em toda a extensão não tem dentro para amostrar, e saía como um pixel
  solto ou sumia. Agora vira a linha de 1 px do seu meio (`geometry/midline.py`): os dois lados
  vão de uma ponta à outra, a linha liga os pontos a meio caminho entre eles e termina na ponta
  ou no meio de uma ponta romba. O contorno literal foi medido e descartado:
  os dois lados caem em pixels vizinhos e a lasca do contraexemplo saía dobrada, com 22 cantos
  em L. Um furo fino continua com a amostragem. Amostra de 3.000 triângulos: pixel solto de 2
  para 0; 3.000 elipses finas: vazias de 1.335 para 10 (as 10 têm pouco mais de 1 px e estão
  sobre uma divisa), nenhuma com L, peça a mais ou assimetria no sentido longo; bancada e
  galeria iguais; 8.000 triângulos do perfil `explore` passam.
- Tangente arredondada (02/11): o contraexemplo encolhido do protótipo do ADR-0006,
  `ellipse(30, 30, 1.5, 10.026991306811004)`, saía com 2 cantos em L e torto. A planificação
  deixava 3,6e-15 através da ponta de um lado só: lá a tangente deixava de correr ao longo da
  normal da divisa e a ponta pegava um pixel, enquanto a do outro lado pegava dois. A tangente
  agora é arredondada como os pontos (`_SNAP_DECIMALS`). Amostra de 3.000 elipses com centro e
  raios quaisquer: assimétricas de 3 para 0, com L de 1 para 0; bancada e galeria iguais.
- Wobble na ponta de 1 pixel (02/11, decisão do Mateus: "Sim, ajusta o detector"): as 14
  elipses que sobravam tinham a ponta de 1 pixel entre degraus de 2, com o centro do eixo
  estreito num centro de pixel (`ellipse(30.5, 30.5, 2, 6)`). A perna cobre de fato as duas
  células, e o midpoint clássico e o algoritmo do Zingl desenham essa ponta igual, pixel a
  pixel (os dois levavam 2 no detector). O `wobble` seguia a leitura através do ápice e lia 2,
  1, 2; agora a leitura termina onde a linha volta para trás, como já terminava onde ela se
  divide no topo achatado de um círculo. Amostra de 3.000 elipses: wobble de 14 para 0; a
  bancada e a tabela do README (inclusive o `skimage.draw` e o raster cru) iguais; 12.000
  elipses do perfil `explore` passam. Um 2, 1, 2 ao longo da linha continua contando.
- Revisão final de `fill` (06/11, 42.344 cenas de formas soltas contra o `main`): nenhuma regressão
  grave; distância cruzando 1,2 px piorou em 7 e melhorou em 1.038, nenhuma forma sumiu, chamadas
  sem contorno fino idênticas (de novo em 07/11, depois da ordenação por inflexão: 1.000 formas
  sem contorno fino, `fill` igual ao `main` célula a célula; o traço de 2 e 3 px muda nas curvas
  que mudam de giro, como a linha). Pegou dois defeitos, corrigidos: a leitura das paredes listava toda
  célula de toda forma (`rect` de 1000 px de 6 para 220 ms, `MemoryError` em forma muito larga), e
  uma forma ao lado de um anel estreito contava como parede dele.
- Ordenação por inflexão (06/11): `steps._sort_curves` tratava um trecho que curva para os dois
  lados como uma curva só. Agora `geometry/turns.py` acha onde o caminho inverte o giro, e o bloco
  de degraus se divide ali, cada lado com a sua ordem. O corte cai numa diagonal, para nenhum degrau
  ficar de fora, e é escolhido pelas células, para não depender do sentido: uma perna de ida e
  volta cortando cada uma de um lado dobrava a linha (L de 9 para 59). Segurar o degrau também para
  o `_soften`, a primeira tentativa, trocava distância por degrau brusco. Novo detector
  `stray_cells`, única medida que vê esse erro: a linha sai limpa, no lugar errado. Contra o `main`,
  em 400 curvas em S, células acima de 1 px de 11.994 para 118, pior caso de 13,9 para 1,73,
  `abrupt_steps` de 716 para 301, `wobble` de 33 para 27, L 0. Em 200 ondas, de 2.530 para 5, pior
  caso de 3,79 para 1,08, `abrupt_steps` de 233 para 102, `wobble` de 221 para 210, L de 7 para 10.
  Em `line`, elipses, círculos, arcos e polígonos: pixel a pixel iguais. No `fill` fino, não: 9 de
  300 arcos mudam, com `wobble` de 59 para 57. A trava do `fill` e o parâmetro `sort_curves` saíram,
  por decisão do Mateus (ver 07/11): em 400 contornos finos, `wobble` de 384 para 42, L igual, pior caso de 1,64
  para 1,51; o preço é acima de 1 px de 91 para 111, em arcos que a trava desordenava.
- Inflexão falsa e costura (07/11, achados da revisão, correção autorizada pelo Mateus). O sinal do
  giro, lido ponto a ponto, muda à toa em coordenada arredondada: um círculo de raio 40 com uma casa
  decimal vinha cheio de inflexões, cada corte com o seu `wobble`. Agora uma curva só conta se sai
  0,25 px da corda entre as suas pontas; a menor abaixo disso se junta às vizinhas, uma por vez, e o
  giro contrário só conta do lado para onde gira. Em 120 círculos de uma casa decimal, `wobble` de
  2.546 para 0, e arco fino de 99 para 57 (`main` 59). A costura: a linha fechada se refaz a partir
  da partida, e degraus que trocavam de lugar através dela levavam o resto da linha junto
  (`bean63`, 19,39 px). A partida agora cai numa corrida fora de qualquer curva: nas 500 flores, pior
  caso de 22,42 para 5,62; em 150 elipses giradas lidas de 8 partidas, as que mudam com a partida
  de 83 para 0, pior caso de 7,31 para 1,21. Círculo, elipse, arco, cúbica de um sentido e polígono
  convexo: células iguais ao `main`. O preço do limiar: cúbicas de 2,62 para 3,09 px e senos de 1,20
  para 1,70, onde a última curva da ponta é pequena demais para contar. O arredondamento em
  `turns._way` fica: sem ele, 30 de 10.020 formas mudam, porque a junção de uma onda move o corte.
- Decisões do Mateus sobre a revisão (07/11). A trava fica fora. Em 300 cúbicas finas de um sentido,
  `main` e sem trava: pior caso de 1,44 para 1,90 px, acima de 1 px de 38 para 122, `wobble` de 200
  para 29 (a trava sobre o código novo daria 1,44, 38 e 193). Em 400 contornos finos: 1,64 para
  1,51, de 91 para 111, `wobble` de 384 para 42 (com a trava, 1,64, 100 e 75). O `stray_cells` passa
  de 1,0 para 1,5 px: a 1,0 ele contava os círculos limpos, e a causa é ordenar, não o `_soften`.
  Na bancada, círculos de 48 para 0, curvas em S de 1 para 0. As curvas em S ganham teto de 3 px,
  sem mexer no `_soften`; a medida está nas pendências abaixo.
- Correções da auditoria (07/11, autorizadas pelo Mateus). Espelho: o lado do corte, na corrida
  da dobra, ia pela ordem das coordenadas das células, que o espelho inverte; agora vai para a
  ponta da corrida mais perto do lugar da inflexão no caminho, e o pixel que marca a dobra é o
  mais perto desse lugar. Sentido: a barriga é arredondada como o giro, o empate vai pelo
  comprimento da corda, e as curvas que ainda empatam saem juntas; uma sequência par de vizinhas
  empatadas fica com o corte do meio. Custo: `_shown` usa fila de prioridade sobre uma lista
  ligada, com a mesma saída em 23.250 caminhos lidos de três jeitos; `inflections` em 40.000
  pontos de 49,2 para 0,23 s. No espelho da esquerda para a direita, flores de 358 de 500 para 0,
  feijões de 99 para 0, curvas em S de 83 para 0, ondas de 71 e 67 para 0; de cima para baixo, 3
  de 100 flores para 0; lidas ao contrário, 0. Círculos, elipses, arcos e polígonos: iguais ao
  `main` lidos da partida do próprio contorno. De outra partida, as elipses que diferem do `main`
  são exatamente as que lá mudavam com a partida: 32 de 150 giradas e 28 de 150 sem rotação no
  `main`, 0 agora (na medida do orquestrador, com outro gerador, 27 de 150 giradas diferem).
- Correções da revisão final (07/11, autorizadas pelo Mateus). Empate no lado do corte: com os
  pontos em grade de 1/4 ou 1/2 pixel, a dobra cai bem no meio da sua corrida, e a ordem das
  células escolhia a ponta, que o espelho inverte. Agora o meio corta as duas pontas e a corrida
  fica onde está; comparado ao desempate pela corrida vizinha mais parecida, dá o mesmo a 3 ou 4
  células de `wobble` por grade, e é o único que cabe em `steps.py`. Duas dobras no mesmo pixel:
  o pixel guardava a última lida, que depende do sentido; agora guarda as duas, e cada uma corta.
  Costura quase repetida: o último ponto de uma curva fechada a 1e-14 do primeiro girava à toa, e
  a dobra mudava com o lugar do desenho; agora pontos a um ruído de float um do outro giram como
  um só, e uma curva que volta a um ruído do começo é laço. Em 150 flores do orquestrador, no
  espelho da esquerda para a direita: grade de 1/4 de 13 para 1, de 1/2 de 14 para 0, pixel
  inteiro de 4 para 0, sem arredondar 0; feijões em grade de 1/4 de 10 para 0, de 1/2 de 10 para
  0, inteiros de 3 para 1; 200 flores da bancada de 2 para 1 (a que fica, 1 célula, é igual no
  `main` e não tem dobra). Lidas ao contrário e de cima para baixo, 0 nessas formas. Círculos,
  elipses, arcos, polígonos, cúbicas, ondas, S e feijões sem grade: células iguais às de antes.
  O preço está nas flores cujo ruído da costura cortava por acaso: `fl3,50,0.2,0`, de dentes
  rasos demais para 0,25 px, vai de 31 para 60 células acima de 1,5 px, e a versão anterior dava
  31, 24, 49 ou 60 conforme a flor fosse deslocada; nas 500 flores, acima de 1,5 px de 994 para
  1.023, pior caso igual (4,70).
- Rodada final da revisão (07/11, autorizada pelo Mateus). O empate do lado do corte comparava
  floats exatos: com pontos em grade de 0,1, que não tem float exato, a mesma distância às duas
  pontas saía 5,200000000000012 contra 5,19999999999999, e o espelho escolhia a outra. Agora as
  distâncias são arredondadas a 9 casas, como os pontos em `line`. Em grade de 0,1, a flor do
  orquestrador assimétrica de cima para baixo vai de 1 para 0 em 150; a flor da bancada que segue
  assimétrica no espelho (1 de 200) é o empate do pixel da dobra, abaixo. O desempate pela corda
  saiu de `turns._shown`: as curvas que incham igual saem juntas. Flores sem grade, círculos,
  elipses, arcos, polígonos, cúbicas, ondas e S sem grade: células iguais. Nas grades, acima de
  1,5 px: S em 1/2 de 24 para 1 (pior caso de 5,30 para 1,58), S em 1/4 de 4 para 9, feijões em
  1/2 de 120 para 137; flores e feijões nas outras grades, a mesma contagem. Um teste distingue o
  ruído de 1e-9 do de 1e-3: uma onda de 1 px de altura e 400 de comprimento, com um ponto a cada
  oitavo de pixel, gira no máximo 3,1e-5 por ponto, e com 3 ou 4 casas perde a inflexão. A
  primeira versão, de 200 px e um ponto a cada quarto (2,5e-4 por ponto), deixava o 4 vivo.
- Trava da ordenação (06/11, decisão do Mateus; a ordenação por inflexão a tirou no mesmo dia, e
  ele confirmou a retirada em 07/11): `steps._sort_curves` trata um trecho que curva para os dois lados como uma curva só, e nas curvas finas em S a linha saía limpa e fora do lugar;
  o `main` errava menos por acidente, porque o `_end` antigo quebrava o trecho e deixava L. O
  `fill` agora redesenha sem ordenar quando uma célula passa de 1,2 px da linha do meio. 300 cúbicas
  finas: acima de 1,2 px de 51 para 25, acima de 2,2 px de 13 para 1, L de 1.948 para 1.590. O
  limite ficou em 1,2 px: com 1,0, uma célula a 1,02 px tirava o ritmo de uma lua inteira.
- Anel estreito (06/11, caminho A): o furo fino cortava paredes sem centro de pixel, e um contorno
  estreito virava dois pontos. Uma fenda tem o que sobra da forma dos dois lados; quando falta de
  um lado, o contorno é furo da forma, fica amostrado e a ponte o religa. Só vale para o que é furo: linha
  que sai da forma segue linha. O preço é a fenda com a ponta na lateral, repintada como no
  `main`. A regra do contorno fino foi para `pixel/thin.py`, e a amostragem para `pixel/scan.py`.
- Contrato de mudança (04/11, ADR-0007): a `arquitetura-ai-first` entra no projeto.
  Spike declarado e apagado antes do primeiro teste, erro deliberado antes do commit e revisão
  antes do push. Duas regras novas em `tests/architecture`: nenhum teste desligado, e o último
  commit com teste e evidência. A regra do commit nasceu lendo só a ponta; a revisão mostrou que
  um `docs:` depois do `fix:` a escondia, e ela passou a ler tudo que está fora do `origin/main`.
  Mutation testing fica de fora, com o gatilho no ADR.
- Revisão de `cd194d3..63e2054` (04/11): a primeira pelo ADR-0007, e achou três regressões, todas
  corrigidas com teste de regressão visto falhando.
  - Ponta da linha do meio: o raio até a borda corria para dentro numa ponta redonda. Saiu o
    raio; a linha termina na ponta, ou no meio de uma ponta romba. Sozinho, isso levava as
    elipses finas giradas de L para desvio: o L caía, e a linha reta saía torta até 4 px, porque
    a ordenação dos degraus tomava seus muitos segmentos por curva. Contar só L escondeu isso.
    Agora a linha a até 0,25 px da corda é desenhada como a corda. 792 elipses giradas: L de
    7.583 para 0, desvio acima de 1 px igual ao `main` (4).
  - Fenda fina (decisão do Mateus: "Célula a célula"): um único ponto decidia o contorno inteiro.
    Decidir pelo contorno criou três regressões em duas rodadas de revisão (centro sobre a borda,
    linhas finas cruzadas, linha que encosta numa forma), então a decisão passou a ser por célula.
    A tinta é o preenchimento das formas grossas e as linhas finas, menos as células que um
    contorno fino corta delas; a ponte vem antes do corte. Corte é o que as formas cobrem e o
    caminho inteiro não, e a regra virou propriedade em `tests/pixel/test_thin.py`: até aí,
    488 testes passavam em todas as versões tentadas, certas e erradas. Furo é a linha que fica
    sobre as formas o caminho todo, lida a cada décimo de pixel, e corta em algum ponto; o que o
    contorno tem fora delas fica como amostrado. Em 3.000 cenas com uma, duas e três formas,
    anéis e estrelas: linha errada fora delas de 782 para 3 (a linha sobre a forma, diferindo de
    amostragem na borda), corte pintado de 597 para 0, nada perdido dentro das formas. Custo: o
    trecho da linha que sai pode ficar solto da forma, e contornos finos sobrepostos em parte
    não se cancelam. Numa medição com `git stash`, um processo morto deixou o trabalho no stash;
    comparar com o `main` se faz em cópia exportada do commit.
  - `wobble`: isentar toda volta da linha o deixou cego a dente de serra. Só a volta isolada, a
    ponta de uma curva, fica isenta.
- Erros fora da família `ai_draw.errors` (04/12, escolha do Mateus entre as pendências). O traço
  liso levantava `math domain error` num ponto no meio de um trecho reto: as duas normais saem
  2e-16 além de paralelas e `1 - cos²` fica abaixo de 0. Numa linha que cruza a si mesma, uma
  corrida anda para trás entre diagonais que seguem em frente, e o `_soften` pedia a ela um passo
  que ela não tem (`list.remove`). Antes, o `steps.py` (400 de 400 linhas) foi dividido: a
  suavização em `pixel/soften.py`, a classe das corridas em `pixel/runs.py`. Em 3.758 formas,
  linha e `fill` iguais aos de antes, menos as 2 que quebravam; em 20.000 polilinhas que se
  cruzam, nenhum erro (2 antes).

## Próximo passo

Fase 9 fechada: todos os achados da `/code-audit` resolvidos ou mantidos com motivo.

Do protótipo do ADR-0006 não sobra nada pendente: as elipses e os triângulos que o Hypothesis
achou estão resolvidos, cada um com o contraexemplo como `@example`. Fica a elipse de 1 px de
raio, `ellipse(40, 40, 1, 1.5)`, assimétrica em 2 células: abaixo de 20 pixels vale a escolha
pixel a pixel (README, "Limits").

Teste de uso de 06/12 (instalar do GitHub num ambiente limpo, o trecho "Use" do README, a CLI
com entrada boa e ruim, uma cena nova e 4.500 formas sorteadas em `fill` e `stroke`, pixel e
suave, 18.000 chamadas): nenhuma exceção fora da família e nenhuma chamada acima de 5 s.
Corrigidos: `Transform.rotate(inf)` (`math domain error`), `Canvas(5 / 2, 4)` (`TypeError`),
`enlarged(2.5)` (cortava para 2 calado) e a mensagem de `lint --line` com cor ilegível. A
auditoria desse diff pediu três testes (tamanho e fator não finitos, altura inteira, corrida mista
em `swappable`) e a correção dos números abaixo. Ficam:
- decisão do Mateus: a versão é `0.0.0` e não há tag, então não dá para fixar uma versão na
  instalação; o pacote e o comando são `ai-draw` e o repositório é `sara-draw`; o repositório
  está sem descrição no GitHub (resolvido em 09/12 e 10/12: descrição em inglês e, pelo
  ADR-0011, pacote, import e comando `sara-draw`; a 0.1.0 saiu em 10/12, com a tag `v0.1.0` e
  a release no GitHub);
- resolvido em 07/12: o `lint` de um PNG ampliado contava cada pixel da arte como um bloco (o
  anel do README a 8x: espessura de 9.216). `--scale N` lê um pixel por bloco, por
  `Canvas.reduced`, que recusa a figura que não é uma ampliação (bloco de duas cores, tamanho
  que não é múltiplo) em vez de amostrar;
- resolvido em 06/12 (decisão do Mateus: não contar): o `lint` contava L sem olhar a largura, e o
  traço limpo de 2 px ou mais reprovava. O anel do README dava 48 L no tamanho desenhado, com
  `--width 2`; anéis de raio 8, 12 e 20 davam 32, 48 e 68 com 2 px e 32, 48 e 88 com 3 e 4 px, e
  0 com 1 px (auditoria, achado A1). Agora o L só entra na lista com largura 1; `wobble`,
  espessura e peças continuam. Contar o L na linha do meio de um traço largo não foi feito;
- o preço dessa decisão (auditoria do diff, 06/12; Mateus: publicar com o limite escrito): em
  traço largo reto o L era o único contador que acusava a saliência de 1 px de altura com 2 px
  ou mais de comprimento, e ela agora sai com 0. Numa barra reta de 30 px, saliência em cima ou
  embaixo, em todas as posições: com 2 px de largura, a de 2 px passa calada em 58 de 58; com 3
  px, as de 2 e 3 (58 de 58 e 56 de 56); com 4 px, as de 2, 3 e 4 (58, 56 e 54). A de 1 px só
  escapa nas 4 pontas (4 de 60), e a mais comprida que a largura é sempre acusada (0 de 54 a 56).
  O `wobble` só vê a, b, a e a espessura só vê bloco de `width + 1`. Está nos "Limits"; um
  contador de degrau de borda para traço largo seria `feat:` em `pixel/defects.py`, com bancada;
- preexistente (revisão de 06/12): linha de 2 px conferida sem `--width` dá 48 L e 144 de
  espessura, e nada diz que a largura declarada está errada;
- resolvido em 09/12 (ADR-0010): o contador de degrau de borda é `edge_bumps`, e o `lint` o
  mostra com `--width 2` ou mais. Conta a largura que sobe e volta depois de 2 a N linhas, num
  trecho que corre deitado ou em pé: a saliência de 1 px e o degrau que uma borda dá antes da
  outra. Na barra de 30 px, a saliência de 2 px até a largura é acusada em todas as posições
  menos as 4 das pontas. Em 11.132 traços limpos de 2 a 5 px, 0. A leitura de través saiu de
  `defects.py` (hoje 361 linhas) para `across.py` (115). Limites escritos no ADR e no README:
  perto da diagonal não lê (na reta 1:2 só o degrau adiantado, em 6 a 10 de 15 posições; de 1:3
  a 1:6, de 57% a 91% por reta), a saliência de 2 px de altura com N de comprimento é lida como
  ramo, a das duas bordas ao mesmo tempo com N de comprimento passa calada, e a da ponta do
  traço não conta. A largura tem de ser inteiro de 2 em diante: com 1 o detector devolvia 0
  para tudo (auditoria de 09/12). Inteiro numpy vale, como no `wobble` e na espessura, e o
  `lint` recusa largura que não é inteiro de 1 em diante, `True` também, antes de chamar os
  detectores (revisão e auditoria da rodada final de 09/12);
- resolvido em 09/12, decisão do Mateus: o caso novo de traço largo na bancada é de traços
  limpos de 3 px, `ring_and_slanted_lines_3px`, e mede 0 em tudo. Sem a condição das vizinhas
  ele vai a 12. Um caso limpo não vê o detector ficar cego: isso fica com os testes de unidade;
- visto em 09/12, documentado e não mudado: o `edge_bumps` lê a tinta. Onde o contorno passa a
  menos da largura do traço de si mesmo (triângulo fino, grampo, gancho na ponta, laço), a
  união dos dois trechos conta: 14 de 3.200 traços sorteados, 20 ao todo, nenhum em traço que
  corre sozinho. E a marca de 1 px no lado de uma haste, de 2 a N de altura (a bandeira do "1",
  a serifa), conta 1;
- visto em 09/12 e não corrigido: o `wobble` conta em reta limpa de 2 px, 720 em 197 de 1.680
  retas de todas as inclinações (com 3, 4 e 5 px: 252, 200 e 74). A reta de 2 células a 45 graus
  lê 2, 3, 2 e conta 2; a de 3 células lê 2, 3, 3, 2 e não conta. Perto da diagonal as duas
  leituras são curtas, o mesmo que o `edge_bumps` evita pedindo vizinhas de través. E a
  espessura conta alto em elipse estreita: 1.956 em 32 de 220 elipses com 3 px;
- aberto, preexistente (revisão de 09/12, R3): `wobble` e `thickness_defects` só recusam
  largura abaixo de 1, sem olhar o tipo. Numa barra de 6 por 2 (`c`, 12 células),
  `thickness_defects(c, True)` dá 12, uma por célula, e `thickness_defects(c, 2.5)` levanta
  `TypeError`, fora da família `DrawingError`. `wobble(c, 2.5)` dava 0 e, desde a conversão
  da largura de 10/12, também levanta `TypeError`. Pela CLI não acontece (`--width` é inteiro),
  e o `lint` recusa antes. Corrigir é um `fix:` com a mesma checagem do `edge_bumps`;
- resolvido em 10/12 (auditorias de 09/12 e 10/12, A5, A8 e N1): largura numpy pequena dava a
  volta em `width + 1` (`np.uint8(255)` contava 0) e a espessura devolvia `np.int64`. Agora
  `edge_bumps`, `thickness_defects` e `wobble` leem a largura como `int` do Python, e o `lint`
  confere a largura mesmo sem `line=`;
- abertos, por decisão do Mateus de parar nas bordas patológicas (auditoria de 10/12): N2,
  nenhum teste pega a conversão da largura na chamada de `_covered_by_blocks` da espessura
  (pegar pede um bloco de tinta de 128² ou mais, lento demais para a suíte); N3, a conversão
  mudou `thickness_defects(c, np.bool_(True))` neste ramo de 12 para `TypeError`, e o mesmo no
  `wobble` (o `lint` recusa `np.bool_` antes, com `SettingError`); N4, nenhum teste fixa que
  largura `float` na espessura e no `wobble` segue em `TypeError` (o mutante `int(width)`
  aceitaria 2.5 como 2 e passa a suíte); N6, `np.array(2)` é aceito pela espessura e recusado
  pelo `edge_bumps` (o `lint` recusa antes);
- abertos, por decisão do Mateus de parar nas bordas patológicas (auditoria de 09/12, A6 e A7):
  `lint(width=-10**5000)` levanta `ValueError` ao montar a mensagem de recusa, porque o `repr`
  passa do limite padrão de 4300 dígitos do Python; `lint(line=..., width=10**30)` levanta
  `OverflowError` na espessura. Os dois saem da família `DrawingError`. Pela CLI o primeiro
  esbarra antes no `int` do argparse ("invalid int value"); o segundo chega, com traceback;
- resolvido em 07/12: tamanho grande demais para a memória (`Canvas(2**40, 2**40)`,
  `Canvas(1e300, 1)`, `Canvas(10**7, 10**7)`) é `CanvasError`, e fator grande demais em
  `enlarged` é `SettingError`, com o erro do numpy encadeado (auditoria, P1);
- canvas sobre canvas: `Canvas.overlay`, por source-over (07/12). O ADR-0009 foi aceito pelo
  Mateus em 08/12;
- resolvido em 09/12, em quatro auditorias seguidas: a posição do `overlay`. Fração, NaN e
  infinito são `SettingError`, e 2.0 vale 2. Inteiro e `Fraction` inteira enormes são cortados
  como qualquer posição fora do canvas. Texto, `None`, `Decimal`, `np.bool_` e array numpy 0-d
  são recusados; o `bool` do Python segue aceito (decisão do Mateus). Número longo demais para
  imprimir sai `SettingError` com o tipo no lugar do valor. Ficam abertos, por decisão do
  Mateus de parar nas bordas patológicas: o teste dessa mensagem supõe o limite padrão de 4300
  dígitos do Python e reprova com `PYTHONINTMAXSTRDIGITS=0`; `Canvas`, `enlarged` e `reduced`
  com inteiro além de 1e308 ainda dão `OverflowError`, e um número gigante nas mensagens
  `size=` e `factor=` pode sair da família;
- tipo errado (texto no lugar de número, `None` no lugar de cor, `paint(1.5, 1)`) ainda levanta
  `TypeError` ou `IndexError`: o verificador de tipos pega antes. `ellipse` e `rect` aceitam raio
  e lado zero ou negativo de propósito: o negativo inverte o sentido do contorno, que é como o
  `nonzero` abre um furo, e o zero é a forma chata que já tem teste. Resolvido em 07/12: `near`
  negativo é `SettingError`, e o `palette` não lista nada antes do erro;
- resolvido em 07/12: `ai-draw watch` de uma cena que não é arquivo sai com 2 e diz o caminho, e
  `ai-draw --version` diz a versão instalada (rodando do código-fonte sem instalar, diz
  `ai-draw (not installed)`; antes da correção da revisão de 07/12, todo comando caía ali em
  `PackageNotFoundError`). Teste de uso refeito em 07/12 num ambiente limpo
  (instalado da árvore, sem rede): uma cena nova com `overlay`, `render`, `lint --scale` bom e
  ruim, `palette`, `watch --once` e `watch` de arquivo ausente, e `Canvas(10**7, 10**7)`, com as
  saídas e os códigos esperados.

Pendente da ordenação por inflexão (06/11):
- o `_soften` tira a linha mais de 1 px do lugar em 42 de 400 curvas em S, até 1,73, igual sem
  ordenar (0,6 sem ele na pior curva): é a mesma troca de degrau brusco por lugar das lentes abaixo;
- teto de 3 px nas curvas em S (decisão do Mateus, 07/11): o `explore` achou 2,375 px em (50, 26,
  0,4375, 0,3671875, 1/8), hoje um `@example`; sem o `_soften`, a mesma curva dá 1,43 px e 2 degraus
  bruscos. Em 6.000 S sorteadas, 2 passam de 2 px (`main`: 5.412); o pior achado é 2,49 px;
- 1,5 px não zera o `stray_cells` de todo círculo limpo: a distância cresce com o raio e depende
  de onde cai o centro. No raio 100, 1,375 com o centro num canto de pixel e 1,72 a um quarto de
  pixel; o primeiro a passar de 1,5 é o raio 69, a um quarto, com 1,52, e com o centro num canto
  o raio 79. Até o raio 100, 54 de 364 círculos (4 centros por raio) têm célula acima de 1,5; o
  raio 120 chega a 2,37. Os da bancada, raios múltiplos de 10 com o centro num canto, dão 0. As
  células são as mesmas do `main`;
- no espelho, 67 de 300 cúbicas sorteadas e 172 de 300 polígonos convexos saem diferentes, de 12
  a 14 células em média e até 78, igual no `main`. Não é empate: deslocar a cúbica 1e-6 não muda;
- L a mais em pontas estreitas, onde as duas pernas ficam a menos de um pixel: ondas de 7 para 10 e
  senos de 23 para 27, em 4 de 400 curvas. O `main` escapava por acidente, com a perna 1 px fora;
- `wobble` na ponta da linha aberta: 22 dos 27 das curvas em S ficam a até 2 células do fim, porque
  o degrau cortado pela ponta não entra na ordem. Na bancada, `s_curves_1px` tem 1, nascido assim;
- coordenada presa a meio pixel ou a pixel inteiro ainda sai da medida de 0,25 px: círculos em
  grade de meio pixel com `wobble` 73 (`main` 0), inteiros com 5.257 (`main` 4.145). Subir o limiar
  para 0,5 resolve os dois e leva senos a 2,34 px e flores acima de 3 px de 13 para 16;
- `wobble` de flores e beans continua acima do `main` (923 contra 532, 202 contra 80): vem de
  inflexão real, não da falsa. Perto dela o trecho é quase reto, cada metade tem menos de três
  comprimentos de degrau e fica sem ordenar; com limiar 1,0 ainda seriam 814;
- S espelhado perfeito (`lean == back`) empata ao tirar um L, e o empate segue o sentido da linha;
- a célula da dobra corta toda perna que passa por ela: num contorno que se cruza, a outra perna é
  cortada sem dobra e fica com degraus fora de ordem. A pertinência é o que mantém a ida e volta de
  uma linha só, então a correção teria de separar as duas coisas;
- o `_settle` roda depois da ordenação sem conhecer as dobras e pode levar um degrau através do
  corte, uma corrida por passada: os dois lados não são estritamente independentes;
- em linha aberta, `_block_starts` lê a última célula como vizinha da primeira corrida. Não tem
  efeito, porque essa corrida nunca entra em bloco: 200.000 linhas e 10.020 formas iguais;
- no empate exato, a corrida da dobra fica fora dos dois blocos. No caso `AT_THE_BEND` o `_settle`
  a recoloca em ordem; a regra foi escolhida por caber nas 400 linhas de `steps.py`, e dá o mesmo
  que o desempate pela corrida vizinha a 3 ou 4 células de `wobble` por grade;
- o pixel que marca a dobra, quando o lugar fica à mesma distância de dois, ainda sai pela ordem
  das coordenadas (`line._bends`, `min(near)`). Aqui foram 3 casos: a flor 44 de 150 em grade de
  1/4, um feijão de 150 em pixel inteiro e a flor da bancada b175 de 200 em grade de 0,1; a
  auditoria não o reproduziu em 1.650 flores em grade, apesar de 11.712 empates. Dar o lugar a
  todos os pixels mais próximos zerou os 2 primeiros sem mudar mais nenhuma linha do corpus;
- flores de dentes mais rasos que 0,25 px são lidas como uma curva só e ordenadas inteiras. Contra
  o `main`, em 200 flores rasas, pior em 3 e melhor em 150 (acima de 1,5 px de 24.393 para 710, na
  medida da auditoria); `flower(3, 50, 0.2, c, 0)` com centro 63,3 ou 81,3 vai de 42 para 60
  células acima de 1,5 px, e o pior caso de 2,78 para 3,26;
- o limiar de ruído de `turns._together` é absoluto (5e-10): não se reproduziu problema com
  coordenadas até 1e7;
- folga da suíte: de 9,0 a 9,6 s no portão, contra o limite de 10 s; na cópia da auditoria, base
  6,2 s e a árvore desta tarefa 8,7 s;
- linha aberta com os pontos em grade quase nunca sai espelhada, nem igual lida ao contrário:
  ondas e S arredondados a 1/4 de pixel, 199 de 200 e 400 de 400, como no `main`;
- simetria da linha aberta no espelho (revisão e auditoria de 03/12, decisão do Mateus: publicar e
  anotar). Em 3.000 S sorteados, 27 saem diferentes do espelho (29 antes da ordenação por
  inflexão): 16 de 811 com ponto sobre a borda de um pixel e 11 de 2.189 sem. Em todos a linha
  já sai assimétrica antes de `even_out_steps`, por três regras de `line.py` que a ordenação não
  tocou: sobre a borda, o lado do sentido da linha (B6, mantido de propósito); fora dela, o
  desempate de `_drop_l_corners` pelas coordenadas da célula (9 de 11) e o empate no meio de
  `_between`, decidido a partir da célula menor (2 de 11). A ordenação muda só quais curvas
  mostram isso: o S inteiro num bloco às vezes apagava a diferença, e o corte na inflexão às
  vezes a deixa passar ((48, 41, 0,275, 0,05) deslocado 1,75 e (40, 26, 0,275, 0,175) deslocado
  0,5 eram simétricos antes). Corrigir na raiz é rever o B6 e os dois desempates, com ADR;
- o empate de `_block_starts` arredonda a distância a 9 casas, e um empate exato cuja distância
  cai na meia unidade da 9ª casa ainda se separa no espelho: só com coordenadas de 5 casas ou
  mais, num caso construído pela auditoria (76 de 200); não visto nos corpora medidos. Comparar com
  tolerância (`math.isclose`) resolve, e daria nome à constante: o `9` de lá mede o quadrado da
  distância dobrada, não a distância do `_SNAP_DECIMALS` de `line`, e a suíte não fixa a
  precisão (arredondar a 2, 3, 4, 6 ou 8 casas passa);
- na auditoria de 07/11 (3ª rodada), o empate do pixel da dobra deu 4 de 750 flores em pixel
  inteiro, e há outra fonte de assimetria, igual no `main`: com o gerador da auditoria (feito pela
  descrição da revisão; a ordem das chamadas não ficou registrada), a flor 50 da semente 310 em
  grade de 0,1 (391 pontos) já sai assimétrica antes de `even_out_steps`;
- limite de linhas: `line.py` com 398 de 400, `test_line.py` com 397 e `test_thin.py` com 399.
  A regra do empate e o lugar do teste de grade de 0,1 já foram escolhidos por caber; a próxima
  correção nesses arquivos pede dividi-los antes, num `refactor:` próprio, como o `steps.py` em
  04/12 (`runs.py` e `soften.py`).

Pendente da revisão de 04/11:
- a linha do meio sai da forma em 13 de 656 cúbicas finas, até 2,4 px, igual no `main`;
- `_ring` não cancela contorno que passa duas vezes pelo menor ponto;
- a regra do commit: `refactor:` passa trocando `is True` por `is False` ou `in` por `not in`;
  `tests/conftest.py` conta como teste; `fix:` que apaga teste passa; renomear para fora de
  `src/` passa; `cycle_violations` devolve vazio fora de um repositório git;
- `disabled_tests` não vê `skipUnless`, `expectedFailure`, `SkipTest` nem arquivo renomeado, e
  acusa `reader.skip(3)`;
- o CI confere só o último commit; ampliar isso é mudança no workflow, decisão do Mateus;
- limpeza: `item` em `commit_rules.py`, `_git` duplicado, `refactor` morto em `SOURCE_KINDS`;
- o mesmo mecanismo em curvas rasas: 18 lentes de cerca de 787 com célula a mais de 1 px da
  forma; uma trava de 1 px resolve, mas sobe os degraus bruscos nas ondas de 670 para 940;
- pontos menores que um pixel: 179 de 1.500 têm mais células que no `main`, sem L;
- ponta reta subdividida: 37 de 600 retângulos ganharam um degrau, com L de 73 para 16;
- `wobble` sobe de 0 para 1 em 19 de 3.000 senos: a isenção da ponta deixou o trio seguinte contar;
- `_end` em ponta reta de lados densos termina no canto: degrau novo em 16 a 19 de 600 arcos e
  ondas, e a docstring fica falsa nesse caso;
- a regra do `refactor:`: reprova `old1` para `new2`, vírgula final e comentário com símbolo, e
  não lê doctest em `src/`; merge lê `files=()`, e em `pull_request` a regra não faz nada; nomes
  de arquivo com espaço ou acento saem errados; as violações saem em dobro;
- `test_thin.py` repete os números de `_SQUARE`, e duas propriedades têm dente fraco: uma filtra com
  `thin_parts`, outra aceita 0 peças; `_WALL_REACH` não tem teste próprio (1, 3 e 40 passam);
  `scan.py` não tem `test_scan.py`;
- `_shape_around` lê a forma inteira, então o furo grosso de um anel conta como parede de uma
  fenda ao longo dele (6 de 81 cenas feitas para isso); forma fina larguíssima (4.000.000 px) dá
  `MemoryError`, e 1.000 vértices em curva pesam em `_along`; o teste de custo usa relógio;
- anel estreito perto de 45° ou 135° abre o furo (8 de 1.155); fendas cruzadas num disco ficam
  abertas, como manda a regra, com mais L: decisão do Mateus;
- a fixture `exported_git_dir` roda `git init` antes de limpar o ambiente;
- forma fina dobrada além de meia volta: corrigido em 06/12 em `geometry/midline.py`. As pontas
  eram os dois vértices mais distantes um do outro, o que num U ou num arco acima de 180° não são
  as pontas; os lados pareciam afastados e a forma era amostrada (vazia, ou emendada com o próprio
  contorno). Agora, quando essa divisão reprova, as pontas são procuradas onde o contorno mais dá
  meia-volta dentro de 1 px, e só valem se os lados ficarem a menos de 1 px. A revisão de 07/12
  achou a ponta curta em contorno cortado fino: com a virada contada inteira dentro de 1 px, todo
  vértice a menos de 1 px de uma ponta reta empatava, e a ponta caía num lado, até 1 px antes do
  fim (em 200 arcos longos cortados a cada 0,2 px, 189 de 400 pontas sem o pixel do fim; com a
  correção, 96). Agora a virada pesa menos quanto mais longe do vértice, até zero a 1 px, e
  viradas iguais dentro de 1e-9 rad são empate: sem isso o arredondamento escolhia, e a mesma
  forma movida por pixels inteiros saía com a linha a partir de outro canto. A auditoria de 07/12
  achou o empate dado ao primeiro índice: os cantos de duas pontas rombas entre lados retos viram
  igual, e a linha saía entre outros cantos conforme o vértice em que o contorno começa e o
  sentido dele (num U de fundo redondo com 145 vértices, 4 preenchimentos em 290 combinações; no
  `main` de antes, 1). O empate agora fica com o vértice mais longe do meio do contorno, que numa
  ponta romba é o canto de fora, e depois com o mais à esquerda e o mais acima, com distância e
  lugar comparados em 6 casas: o mesmo U dá 1 preenchimento nas 290, e o U que é a própria imagem
  no espelho fica com a linha simétrica. No caminho apareceu o ponto repetido: onde os dois lados
  têm vértice na mesma fração do comprimento, o arredondamento separava as frações ou não, e a
  linha saía com dois pontos a 7e-15 px ou com um, conforme o lugar da forma; frações a menos de
  1e-9 agora são uma. Medido em 07/12 numa amostra só (semente 612, 600 formas por classe, faixas de
  0,2 a 0,9 px, canvas de 64), contra o `main` de antes, com o contorno cortado a cada 0,8 px e,
  entre parênteses, a cada 0,2 px: arcos de 180° a 350° com L de 583 para 36 (564 para 36), no
  máximo 2 L (antes até 56), com trecho dobrado (bloco de 2×2) de 454 para 0 (418 para 0) e
  pontas sem o pixel do fim de 823 para 270 em 1.200 (821 para 270); S de 594 para 24 com L
  (588 para 24) e de 507 para 0 dobrados (486 para 0); espiral de mais de uma volta de 600 para
  49 com L (597 para 49), de 512 para 0 dobrados (496 para 0) e pontas de 825 para 115 (827 para
  262); U de cantos retos (lados de 8 a 40 px, sem corte) vazio de 82 para 1 e dobrado de 68
  para 23. Elipses e retângulos finos, triângulos e polígonos sorteados: pixel a pixel
  iguais. Arcos de 30° a 180°, que seguem a regra antiga das pontas: 5 de 600 mudam no corte de
  0,8 px, pelo ponto repetido, com L de 67 para 64 (no de 0,2 px nenhum muda, 95 com L), e as
  pontas sem o pixel do fim ficam em 276 de 1.200 (243). O desempate pelo lugar não muda um pixel
  desta amostra, cujo gerador começa todo contorno no canto de fora. Fica: a ponta sem pixel em cerca de um quinto das pontas,
  igual à dos arcos curtos; o U com faixa de 0,7 px ou mais (168 dos 600), cuja diagonal no canto
  passa de 1 px, segue amostrado, e é dele todo vazio e todo dobrado que sobrou; a fenda fina
  dobrada dentro de uma forma grossa segue amostrada, porque `_has_both_walls` lê a direção da
  fenda pela corda entre as pontas da linha; e dobra com raio abaixo de cerca de 0,7 px vira
  tanto quanto uma ponta dentro de 1 px. Os dois primeiros estão nos "Limits" do README. Da
  auditoria de 07/12 ficam abertos, sem correção: a linha do meio de uma espiral de 6,6 voltas ou
  mais com faixa de 0,68 px ou mais sai até 1,2 px fora da faixa (9 de 40), porque `_middles`
  casa os lados pela fração do comprimento; o `thin` a recusa e o preenchimento fica o do `main`,
  mas o "however far it bends" do README não vale ali; numa curva com cauda reta longa, pixels a
  mais de 2 px da faixa em 4 de 120 (nenhum no `main`), pelo `pixel/line`, com as formas com L
  de 118 para 6. Depois do desempate pelo lugar, em 40 formas de cada classe desta amostra, com 7
  inícios de contorno e os dois sentidos, nenhuma muda o preenchimento; a auditoria do delta, com
  outro gerador, achou faixas em S que ainda mudam com o início (3 de 20, as mesmas de antes do
  desempate; 4 de 20 no `main`; uma delas com 3 preenchimentos em 140 combinações de início e
  sentido). Resolvido em 07/12: as pontas da forma que dobra pouco eram o vértice mais longe do
  primeiro e o mais longe desse; a busca agora parte do vértice mais longe do meio do contorno,
  com o mesmo desempate pelo lugar. S de dois arcos com raios e voltas livres, 40 com 7 inícios e
  os dois sentidos: de 5 para 0; na amostra de 600 por classe, só 2 arcos longos mudam. O
  gerador desta medida não é o da de antes (578 de 600 arcos e 305 de 2.000 U), que era de um
  spike apagado: os números de antes foram refeitos com o gerador novo. A auditoria desse fix
  (07/12), com outro gerador, corrige três frases do commit edc3c53: no `main`, 152 de 200
  faixas retas giradas já dependiam do início (não "as outras 10 classes já davam 0"); mudam
  71 de 1.200 preenchimentos (68 retas, 3 arcos), todos para um que o `main` já dava em algum
  início (não "só 2 arcos longos"); e partir do vértice mais perto do meio muda 62 de 1.200 (não
  "não mudam linha nenhuma"). O título também passava do ponto: o contorno que fecha repetindo
  o primeiro ponto ainda mudava com o início, porque o ponto repetido puxava o meio. Resolvido
  na revisão de 07/12: as pontas são buscadas sem ponto repetido (contorno fechado no primeiro
  ponto, 200 formas por classe com 7 inícios e os dois sentidos: de 2 arcos longos e 1 S livre
  que mudavam para 0, as outras 9 classes em 0 antes e depois); a regra do vértice mais
  externo, o sentido da linha e o arredondamento das distâncias ganharam teste;
- custo: forma fina muito maior que o canvas (4 s), 1.600 contornos finos diagonais (2,7 s); a
  estrela de 4.000 vértices caiu de 3,7 s para 0,7 s em 06/12 (o teste do vão para no primeiro
  vértice longe), mas uma faixa fina de 4.000 vértices ainda leva 2 s, porque o vão de uma forma
  fina é conferido vértice a vértice contra o outro lado; 9 mutantes sobreviventes da
  auditoria, reavaliar;
- decisão do Mateus: partícula sem comprimento, como `rect(3.2, 3.2, 0.05, 0.05)`, pinta 1 pixel;
- triângulos que o `explore` ainda reprova, iguais no `main`: `(9.375, 1), (10.5, 1), (10.5, 9)` e
  `(3.375, 1), (4.5, 1), (4.5, 9)`, com pixel solto, e `(11.5, 14), (1, 21), (13.75, 1)`, em 2 peças.
  Fora do escopo da ordenação por inflexão e ainda sem autorização (07/11): os dois triângulos finos.
