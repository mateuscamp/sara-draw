# 0010 — A saliência de borda do traço largo é um inchaço que volta

**Status:** Aceita (09/12, decisão do Mateus). Revisada depois do aceite em 09/12: no commit
`23f8c92` (seção "Correção de 09/12", texto aceito pelo Mateus no mesmo dia), no `e2b1a29`
(limites e decisões depois da revisão e da auditoria), no `744c969` (a exceção do `AGENTS.md`,
o que a bancada pega, a espessura com 2 px) e no `2bb0064` (SHAs depois do rebase). Em 10/12, o
commit que traz esta lista retitulou o parágrafo do zero em pixel art limpa.
**Data:** 2026-12-09
**Driver ★:** fidelidade às regras da pixel art

## Contexto

Desde 06/12 o `ai-draw lint` só conta canto em L na linha de 1 px: o L é regra dela, e o traço
limpo de 2 px ou mais também tem L (48 no anel do README). O preço ficou escrito no `PLANO.md` e
nos "Limits" do README: com `--width 2` ou mais sobram `wobble`, espessura e peças a mais, e
nenhum dos três vê a saliência de 1 px de altura na borda quando ela tem de 2 px até a largura
do traço. Numa barra reta de 30 px ela passa calada em todas as posições (58 de 58 com 2 px de
comprimento, 56 de 56 com 3, 54 de 54 com 4).

O motivo está em como os dois leem a largura. O `wobble` conta `a, b, a`: a largura que muda e
volta na linha seguinte. A espessura conta o bloco de `N + 1` de lado. Um inchaço que dura de 2
a N linhas fica entre os dois.

**Pergunta do spike** (ADR-0007; escrita antes de medir, código fora do repositório): em traços
limpos de 2 a 5 px feitos por `pixel.stroke`, quanto conta cada definição candidata de degrau
ruim na borda, e cada uma acusa a saliência plantada numa barra, em todas as posições?

**O que ele ensinou:**

- as quatro candidatas fecham a lacuna da barra, menos nas 4 posições das pontas, onde a
  saliência não volta: vira o formato da ponta;
- ler o inchaço nas cadeias do `wobble` sem mais nada acusa traço limpo: 425 de 1.680 retas de
  2 px, de todas as inclinações. Perto da diagonal as duas leituras (por linha e por coluna) são
  curtas, e o ritmo da escada aparece como largura que vai e volta. A reta de 3 células a 45
  graus lê 2, 3, 3, 2;
- pedir que o trecho corra ao longo da leitura resolve: 0 em 11.132 traços (2.783 formas, 4
  larguras: círculos de raio 2 a 60 em três centros, elipses, retas de toda inclinação, as
  curvas da bancada, flores, quadrados girados de 5 em 5 graus, polígonos regulares,
  zigue-zagues e ondas);
- a saliência procurada pela forma (corrida exposta sobre base mais comprida) acusa a ponta do
  losango, o topo da elipse estreita e a crista da onda apertada: ali a coluna passa de N porque
  duas pernas do traço se juntam, sem tinta sobrando. Com a exigência de espessura igual dos dois
  lados ela dá 0 nas mesmas 11.132, mas não vê o degrau adiantado (abaixo);
- em retas inclinadas limpas (1:2, 1:3, 1:4 e 1:6, deitadas e em pé, 2 a 4 px), uma corrida de 2
  a N células plantada rente à borda passa calada hoje em todas as 1.596 posições. A definição
  proposta acusa de 57% a 91% delas por reta, de 1:3 em diante (tabela nas Consequências);
- em 800 formas sorteadas (300 cúbicas, 200 polígonos convexos, 200 elipses, 100 curvas
  fechadas; 3.200 traços), 14 traços contam, 20 ao todo. Nos 20 o contorno passa a menos da
  largura do traço de si mesmo: triângulo fino, curva que volta em grampo ou em gancho na ponta,
  laço que se cruza. Os traços dos dois trechos se fundem, e a largura da união vai e volta. Onde
  o traço corre sozinho, nenhum conta (ver a Correção, no fim). Em 1.068 polígonos regulares e em
  7.945 triângulos de vértices inteiros com a menor altura de 12 px ou mais, nenhum. Sem esse
  filtro, 47 de 966 triângulos de vértices inteiros contam com 3 px; o que foi olhado é fino, com
  dois lados a menos da largura um do outro.

Fora do escopo, visto de passagem: o `wobble` de hoje conta em reta limpa de 2 px (720 em 197
das 1.680), pela mesma leitura perto da diagonal. Fica como pendência no `PLANO.md`.

## Alternativas consideradas

| Opção | Ganha | Perde | Por que não |
|---|---|---|---|
| Voltar a contar L com largura 2 ou mais | nenhum código novo | o traço limpo reprova: 48 no anel do README | foi desfeito em 06/12 por isso |
| Estender o `wobble` para `a, b, …, b, a` | um detector só; o placar não muda de forma | o `wobble` passa a ter duas regras, uma com a condição de trecho e outra sem; quem lê o número já não sabe qual contou | mistura duas medidas num nome |
| Saliência pela forma: corrida de até N exposta, base passando das duas pontas, espessura igual dos lados | regra local, fácil de desenhar | não vê o degrau que uma borda dá antes da outra (0 de 15 a 47 por reta), e vê menos saliências nas retas inclinadas (44 de 64 contra 58 de 64 na 1:6 de 2 px) | pega só metade do defeito |
| Ordem dos degraus de cada borda, como na linha de 1 px | é a regra mais completa | pede traçar as duas bordas e parear os degraus; em reta, 2, 3, 2, 3 é ritmo e não defeito, então precisaria saber o que é reta e o que é curva | muito maior, e a bancada ainda não tem o que ela mediria |
| **Inchaço que volta em 2 a N linhas, lido só onde o traço corre ao longo da leitura** | fecha a lacuna entre o `wobble` (1) e a espessura (N + 1); 0 no corpus limpo; pega saliência e degrau adiantado | não lê trecho perto da diagonal, nem saliência de 2 px de altura | — |

## Decisão

**O defeito.** Num trecho que corre deitado, um traço de N px tem N células em cada coluna: a
borda de cima e a de baixo dão o degrau na mesma coluna. Largura maior por 2 a N colunas, voltando
depois ao que era, quer dizer que uma borda saiu e voltou (a saliência) ou deu o degrau antes da
outra (as duas fora de passo). Em pé, o mesmo por linhas. É o pixel sobrando do traço largo, como
o L é o da linha de 1 px: tirando-o, o traço segue com os seus N.

**A regra.** `edge_bumps(cells, width)`, em `ai_draw.pixel.defects`. Lê o traço de través como o
`wobble`: corridas de linha e de coluna de até `width + 1` células, seguidas de uma linha à
seguinte enquanto continuam uma à outra. Conta 1 cada vez que a largura faz `a, b, …, b, a` com
`b > a` e de 2 a `width` corridas de largura `b`, desde que as duas corridas de largura `a` que
ladeiam o inchaço corram ao longo da leitura: toda célula delas tem, na outra direção, corrida
maior que `width + 1`.

Cada parte tem a sua razão:

- `b > a`: o afinamento de qualquer comprimento já é da espessura;
- de 2 a `width`: com 1 é o `wobble`, e de `width + 1` em diante as mesmas células formam o bloco
  que a espessura conta (medido na barra: com `width + 1` de comprimento, nenhuma posição escapa);
- mesma largura antes e depois: a que muda e fica é o traço virando, como no `wobble`;
- as corridas vizinhas ao longo da leitura: é o que separa o trecho deitado ou em pé do trecho
  perto da diagonal, onde a leitura não é de través.

Gabaritos, com largura 2 (medidos no spike):

```
....##....     #######...     #####.....     ....##....
##########     ##########     ##########     ....##....
##########     .....#####     .....#####     ##########
                                             ##########
saliência: 1   adiantado: 1   limpo: 0       toco de 2 px: 0
```

**Quando é 0 em pixel art limpa.** O artista não engrossa um traço por um trecho mais curto que
a própria largura: ou as duas bordas andam juntas, ou a largura muda e fica. O que o detector
conta é sempre tinta que pode sair sem o traço perder largura. A versão aceita deixava a regra
do `AGENTS.md` ("todo detector é 0 em pixel art limpa, menos o `stray_cells`") sem exceção nova.
Depois da Correção de 09/12 ela tem uma: o commit `e2b1a29` acrescentou ali que o `edge_bumps`
lê a tinta, e que a união de dois trechos próximos e a marca de 1 px no lado de uma haste
contam mesmo em arte limpa.

**No `lint`.** Com `--width 2` ou mais entra a linha `edge bumps`, no lugar que o `L corners`
ocupa com largura 1. Com largura 1 a regra não tem o que contar (de 2 a 1 corridas), e a linha
não aparece. A ajuda do `--width` e o parágrafo dos "Limits" do README mudam junto.

**Na bancada.** A métrica `edge_bumps` entra em `wave_stroke_2px` (mede 0) e num caso novo de
traços limpos de 3 px, `ring_and_slanted_lines_3px` (mede 0): um anel e quatro retas perto da
diagonal, que contam se o inchaço deixa de pedir vizinha ao longo (sem a condição, 12). Se ele
pedir só uma das duas, o caso segue em 0: quem pega isso são os testes de unidade. A versão
aceita previa um polígono que medisse acima de 0; a troca é decisão do Mateus (ver a Correção,
no fim).

**Onde mora.** `defects.py` tem 365 linhas e o detector pede perto de 50: não cabe nas 400. Antes
dele, um `refactor:` leva a leitura de través (`Run`, as corridas por linha, as cadeias e o
comprimento da corrida de cada célula, cerca de 70 linhas) para `src/ai_draw/pixel/across.py`,
com `tests/pixel/test_across.py`. As cadeias passam a guardar a linha de cada corrida, que o
detector novo precisa para achar as células vizinhas. Todo detector público continua em
`defects.py`, e nenhum import de fora muda. A fronteira da camada é a mesma: `across.py` é de
`pixel/` e só importa `errors/`.

**Texto que entrou com o aceite**, em `AGENTS.md` (Estrutura), no lugar da linha de `pixel/`:

> `pixel/      scan, fill, thin, line, runs, steps, soften, stroke, rounded, cleanup, across, defects`

## Consequências

**Ganha:** a saliência de 2 px até a largura, que hoje passa em 58 de 58, 56 de 56 e 54 de 54
posições da barra, passa a ser acusada em todas menos as 4 das pontas. O degrau que uma borda dá
antes da outra, que nenhum detector via, passa a contar. O traço largo da biblioteca, onde corre
sozinho, dá 0 em tudo o que foi medido.

**Perde:**

- trecho perto da diagonal não é lido. Corrida de 2 a N células plantada rente à borda de uma
  reta limpa, em todas as posições (o mesmo deitada e em pé; hoje nenhuma é acusada):

  | Reta | Largura | Saliência acusada | Degrau adiantado acusado |
  |---|---|---|---|
  | 1:2 | 2, 3, 4 px | 0 de 1 (cada) | 10, 8 e 6 de 15 |
  | 1:3 | 2, 3, 4 px | 12, 12 e 8 de 16 | 14 de 16, 24 de 30, 18 de 30 |
  | 1:4 | 2, 3, 4 px | 26 de 32, 38 de 47, 38 de 47 | 14 de 16, 27 de 31, 37 de 45 |
  | 1:6 | 2, 3, 4 px | 58 de 64, 94 de 110, 120 de 139 | 15 de 16, 28 de 32, 41 de 47 |

  Entre 1:1 e 1:2 não foi medido; pela regra, não conta nada ali;
- a saliência de 2 px de altura é lida como um ramo curto do traço. Com exatamente N de
  comprimento ela passa calada em todas as posições da barra fora das pontas (27, 26 e 25 com
  2, 3 e 4 px); com outro comprimento os detectores de hoje já a acusam;
- a saliência nas duas bordas ao mesmo tempo, com N de comprimento, passa calada nos três
  detectores: de través o traço fica com N + 2, que já não é lido como de través, e a cadeia se
  parte. Vale em todas as posições da barra de 30 px, com 2 a 5 px (auditoria de 09/12). Com
  comprimento menor que N, a espessura acusa (com 2 px também: comprimento 1 dá espessura 2);
- nas 4 pontas da barra a saliência segue sem ser vista, como hoje;
- as larguras antes e depois têm de ser iguais: um inchaço entre N e N − 1 não conta aqui (o
  lado fino é da espessura);
- onde dois trechos do contorno ficam a menos da largura um do outro, o detector conta a união
  dos dois traços (14 de 3.200 traços sorteados). O número não separa isso da saliência num
  traço só.

**Aceito conscientemente:** o detector mede a largura, e não a ordem dos degraus de cada borda.
A ordem completa fica para quando houver na bancada um defeito que só ela veja.

## Governança

| O que verifica | Mecanismo | Onde roda | Falha quando |
|---|---|---|---|
| os limites 2 e N | testes em `tests/pixel/test_defects.py`, com gabarito em mapa de caracteres: 2 e N contam, 1 e N + 1 não | `make check`, hook, CI | a faixa muda |
| trecho perto da diagonal | teste com a escada limpa de 2 px que lê 2, 3, 3, 2 | idem | a condição das vizinhas sai |
| o traço largo da biblioteca | `edge_bumps` em `tests/bench/score.json` | idem | o número sobe ou some |
| o `lint` | testes em `tests/test_lint.py`: a linha aparece com largura 2 ou mais, e o anel limpo dá 0 | idem | a linha some ou aparece com largura 1 |

Mudar a faixa, a condição das vizinhas ou tirar o detector do `lint` pede ADR novo.

## Correção de 09/12, depois do aceite

A versão aceita dizia que o traço largo da biblioteca tinha o defeito em 14 de 3.200 traços
sorteados, dava como exemplo um lado de polígono em que "a borda direita dá o degrau 2 linhas
antes da esquerda", e previa na bancada um caso novo de 3 px tirado desses. A leitura do exemplo
estava errada, e isso apareceu ao escolher o caso: o polígono era um triângulo fino, com dois
lados a menos da largura um do outro.

Segundo spike (ADR-0007; pergunta escrita antes: cada inchaço contado vem de um traço só ou de
dois trechos do contorno?), olhando de que células da linha de 1 px veio cada carimbo. Os 14
traços e os 20 inchaços se repetiram. Nos 20 o contorno passa perto de si mesmo: lados de
triângulo fino (convexos 68, 111 e 186), grampo ou cúspide (cúbicas 100 e 297, a curva fechada
37), gancho de 3 células na ponta (cúbica 178) e laço que volta ao ponto de partida (cúbica 284).
Nenhum é de um traço que corre sozinho.

O Contexto, as Consequências e o parágrafo da bancada, acima, já dizem isso. A definição, a
regra, o `lint` e a divisão do módulo não dependiam do erro.

Fica para o Mateus: o caso novo da bancada. As três saídas são nenhum caso novo (só a métrica em
`wave_stroke_2px`), um caso de traços largos limpos que mede 0, ou um grampo que hoje mede acima
de 0 e registra a união dos dois trechos.

Decidido pelo Mateus em 09/12: o texto corrigido fica aceito, e o caso novo é o de traços largos
limpos que mede 0 (`ring_and_slanted_lines_3px`, commit `d1d8a37`).

## Depois da revisão e da auditoria de 09/12

O que a revisão e a auditoria do detector acrescentaram, sem mudar a regra:

- `edge_bumps` recusa largura que não seja inteiro de 2 em diante (commit `d1c7aa9`). Com 1 ele
  devolvia 0 para qualquer desenho, o que se lia como linha limpa. O `lint` segue aceitando
  linha de 1 px, e só chama o detector com 2 ou mais;
- o limite da saliência nas duas bordas ao mesmo tempo entrou nas Consequências;
- a marca de 1 px no lado de uma haste, de 2 a N de altura, conta 1: a bandeira do "1", a
  serifa. É a regra aplicada, e o README diz isso nos limites do `lint`;
- os testes passam a esperar contagem acima de 1 (commit `ecdfc93`).
