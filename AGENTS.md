# sara-draw

Biblioteca de desenho vetorial em Python com saída suave e saída pixel art pixel-perfect.
Arquitetura: monólito modular, um pacote · Quantum: 1. ADRs em `docs/adr/`, plano em `PLANO.md`.

## Comandos

- Setup: `uv sync` — idempotente, sem rede depois da primeira vez.
- Testes: `uv run pytest` — headless, sem rede, suíte inteira < 10 s.
- Portão: `make check` (`scripts/portao.sh`). Rode antes de dizer "pronto" e mostre a saída;
  o hook Stop roda o mesmo com `--rapido`, e o CI o completo (ADR-0005).
- Ver uma cena (a partir da fase 1): `uv run sara-draw render <cena.py> --scale 10`; ao vivo
  (fase 2): `uv run sara-draw watch <cena.py>`; cores: `uv run sara-draw palette <cena.py> --near 10`.
- Exemplos em `examples/pixel/` (com `PALETTE` fechada: cor fora reprova) e `examples/smooth/`.
- `sara-draw lint <png|cena> --line '#rrggbb'`: defeitos de pixel art de qualquer imagem.
- README: a imagem e a tabela vêm de `docs/gallery/`; mudou a saída, rode
  `uv run sara-draw render docs/gallery/compare.py --scale 4` e `uv run python docs/gallery/scores.py`
  e cole a tabela (`tests/test_gallery.py` reprova o que estiver velho).
- Fitness functions: `tests/architecture/test_architecture.py`. Regra nova nasce com o teste
  que a mostra pegando uma violação plantada, visto falhar antes.

## Fronteiras (ADR-0001, ADR-0002)

- `errors/` (a família `DrawingError`) não importa nada; toda camada pode importá-la.
- `geometry/` só importa `errors/`; nada de terceiros.
- `grid/` só importa `errors/`; terceiros: só numpy.
- `pixel/` e `smooth/` importam `geometry/` e `grid/`; nunca um ao outro. Comum desce de camada.
- `io/` importa `grid/`; é o único que toca disco e o único que importa `PIL`.
- Proibido: `ImageDraw`, `Image.resize`. Ampliar é `Canvas.enlarged` (vizinho mais próximo).
- Canvas é `ndarray` uint8 (altura, largura, 4), RGBA, dono `grid/canvas.py`.
- Aritmética de array (comparar, reduzir, `np.pad`) só em `grid/arrays.py`, atrás de função
  com tipo exato: é o único arquivo do pacote dispensado do modo estrito. Nos testes, só
  `tests/support/freetype_oracle.py` (o fontTools não tem tipos).
- Pixel (x, y) amostrado em (x + 0,5, y + 0,5); intervalo semiaberto em y; y para baixo.
- Saída pixel: alfa só 0 ou 255.
- Import sempre absoluto (`from sara_draw.grid import canvas`); relativo reprova.
- Fronteira nova, dependência nova ou mudança de convenção exige ADR antes do código.

## Proveniência e licença (ADR-0003, ADR-0004)

- Todo `.py` começa com `# SPDX-License-Identifier: GPL-3.0-only`.
- Não copie asset, paleta nem constante dos projetos privados de origem; exemplos são novos.
- `notes/` é local e fica fora do git. O hook `pre-commit` reprova termo privado; nunca use `--no-verify`.

## Python (ADR-0005)

- Proibido mexer em `[tool.ruff]`, `[tool.basedpyright]`, `[tool.pytest]`, em `scripts/portao.sh`
  ou acrescentar ignore/exclude. Regra parece errada? Diga no relatório e pare: mudança é do Mateus, com ADR.
- Supressão só com regra e motivo na mesma linha: `# noqa: S603  # motivo: ...`,
  `# pyright: ignore[reportX]  # motivo: ...`; diretiva de arquivo com `# motivo:` na linha de cima.
  `cast` também é supressão: motivo na mesma linha.
- Erro de entrada: levante da família `sara_draw.errors` (`GeometryError`, `ColorError`,
  `CanvasError`, `SettingError`), com o valor recebido e o esperado. Proibido `except Exception`.
- `Any` de biblioteca (json, tomllib, numpy) para na borda.
- Dependência nova: `uv add`, com o que ela faz que a stdlib não faz e quem mantém, e ADR.

## Tipos e estilo

- basedpyright em `typeCheckingMode = "all"`, zero erro e zero aviso; Ruff com regras amplas.
- Tipos explícitos em toda função pública; sem `Any`. Arrays com `NDArray[np.uint8]` e afins.
- Funções de 4 a 20 linhas (teto 40); arquivo ≤ 400 linhas.
- Código em inglês: nomes, docstrings, comentários e mensagens de erro. Documentos
  (`PLANO.md`, ADRs, este arquivo) em português.
- Proibidos como nome inteiro: `data`, `info`, `handler`, `manager`, `helper`, `utils`,
  `process`, `base`, `common`, `item`, `obj` (`base_color` pode).
- Early return; no máximo 2 níveis de indentação.
- Exceção com o valor recebido e o formato esperado: `f"radius={r!r}, expected > 0"`.
- Determinismo: aleatório só com semente recebida; ordenação sempre com desempate.

## Comentários

- Escreva o PORQUÊ. Docstring pública: intenção + um exemplo.
- Não apague comentário de proveniência em refactor; cite ADR ou commit quando a linha existe por causa dele.

## Ciclo de mudança (TDD)

1. Vermelho: um teste, um comportamento, nomeado pelo comportamento. Rode e veja falhar NA
   ASSERÇÃO — `ImportError`, `NameError` ou fixture quebrada não contam.
2. Verde: o mínimo de código que passa, sem editar o teste. Rode a suíte inteira.
3. Refatore com a suíte verde. Depois o portão e o commit.

- O teste conduz o desenho: ele nasce do comportamento pedido, antes de existir solução.
- Spike (ADR-0007): só para uma pergunta escrita antes, fora do repositório, apagado antes do
  primeiro teste. O relatório diz o que ele ensinou; não cole o código dele. Corrigir, medir e
  desfazer para ver o vermelho é spike: declare.
- Antes do commit, erro deliberado: troque a implementação por uma versão errada plausível.
  Nenhum teste falhou? Falta teste, com o seu próprio vermelho.
- Bug: primeiro o teste de regressão visto falhando, depois o fix, no mesmo commit.
- Código sem teste: teste de caracterização antes de mudar.
- O relatório da tarefa mostra a linha de falha do vermelho e o resumo do verde.
- Mudança em `src/` é `fix:`, `feat:` ou `refactor:`. `fix:` e `feat:` trazem teste e, no corpo,
  `Comando`, `Vermelho` e `Verde`. Vale para todo commit fora do `origin/main`.
- Proibido para ficar verde: mudar asserção, `skip`/`xfail`, apagar teste ou renomeá-lo para fora
  da coleta, asserção mais fraca, mockar o sujeito sob teste, `try/except` no teste. Teste
  errado? Diga e volte ao vermelho.
- Gabarito de raster pequeno é mapa de caracteres no próprio teste (`from_rows`), não PNG.

## Bancada de defeitos (driver ★)

- `tests/bench/` mede os detectores de `pixel/defects.py` sobre a bancada fixa de
  `tests/support/bench_cases.py`; o placar fica em `tests/bench/score.json` e só pode descer
  (catraca). Todo detector é 0 em pixel art limpa, menos o `stray_cells`, que conta também o
  custo da ordem dos degraus: num círculo grande ele passa de 0 sem defeito (ADR-0008); o
  `wobble`, em algumas retas limpas de 2 px ou mais, perto da diagonal; e o `thickness_defects`,
  na elipse estreita. O
  `edge_bumps` lê a tinta: onde o traço passa a menos da própria largura de si mesmo, a união
  dos dois trechos conta, e a marca de 1 px no lado de uma haste também (ADR-0010). O teste
  também compara com o placar do commit anterior: métrica que sobe ou some reprova, mesmo com
  o `score.json` editado à mão.
- Melhoria de pixel compara contra a saída atual com o mesmo número de etapas, nunca contra o raster cru.
- Baixar o placar: rode `uv run pytest tests/bench --update-score` e mostre o antes e o depois no relatório.

## Refatoração

- Muda estrutura, não comportamento: suíte verde antes e depois, nenhuma asserção alterada.
- Nunca refatorar e mudar comportamento no mesmo commit. Commit `refactor:` não muda o que um teste espera: só nomes.
- Passos pequenos; edite o arquivo existente, nunca o regenere inteiro. Só nos arquivos que a tarefa toca.
- Mover código entre camadas é decisão arquitetural: ADR antes.

## Testes

- F.I.R.S.T. Disco só via `tmp_path`; nada de rede, relógio ou aleatório sem semente.
- Caminhos previsíveis: `src/sara_draw/<camada>/<modulo>.py` ↔ `tests/<camada>/test_<modulo>.py`.
- Propriedade (Hypothesis, ADR-0006): no arquivo de teste do módulo, com o perfil do
  `tests/conftest.py` (determinístico, sem banco). Vista falhar como qualquer teste; a que
  descreve o que já existe, com o defeito plantado. O contraexemplo encolhido vira `@example`
  no commit da correção. Explorar mais: `--hypothesis-profile=explore` (o teste de perfil
  reprova nesse modo, de propósito).

## Estrutura

```
src/sara_draw/
  errors/     DrawingError e família    (não importa nada)
  geometry/   path, transform, midline, turns  (Python puro)
  grid/       canvas, arrays, noise, rows, outline, compare, palette   (numpy)
  pixel/      scan, fill, thin, line, runs, steps, soften, stroke, rounded, cleanup, across, defects
  smooth/     coverage (fill), stroke    (referência: FreeType 32×, tests/support)
  io/         png, scene, live          (único com disco e PIL)
  cli.py
tests/<camada>/ · tests/architecture/ · tests/bench/ · tests/support/ (regras e bancada, importáveis)
docs/adr/
```

## Revisão antes do push (ADR-0007)

- Todo diff de `src/` ou `tests/`: a `/code-audit`, em modo auditoria, em contexto separado
  (subagente ou outra sessão), com o diff e os ADRs, nunca o raciocínio de quem implementou.
- Diff em `pixel/` ou numa fronteira de ADR: antes dela, a `/code-review`, no esforço da sessão,
  nunca abaixo de high, com o nível explícito. `ultra` só o Mateus dispara. A `/code-audit`
  confere cada achado.
- Achado só se corrige com o sim do Mateus.

## Versionamento, releases e demandas externas (ADR-0012)

- **SemVer estrito em `0.x`:**
  - *Patch* (`v0.Y.Z`): apenas crash/exceção, erro de CLI/IO sem alterar pixels, remoção de falso
    positivo no `lint` (nunca endurecimento) e melhoria interna pixel-a-pixel idêntica sem quebra de API.
  - *Minor* (`v0.Y.0`): qualquer mudança que possa alterar pixels de cenas existentes (mesmo
    corrigindo defeito ou baixando `score.json`), endurecimento do `lint`, recurso novo ou mudança de API.
  - Tags publicadas (`vX.Y.Z`) são imutáveis; `v1.0.0` depende de decisão explícita do Mateus.
- **Changelog e marcadores:** registre mudanças visíveis ao consumidor em `CHANGELOG.md`
  (`## [Unreleased]`) com `[pixels]`, `[lint]` e `[api]`, repetidos na tag anotada e na GitHub Release.
- **Demanda de projeto consumidor:** entre sempre traduzida em reprodutor mínimo genérico (sem nome,
  asset, paleta, constante ou caminho privado — ADR-0004), seguindo TDD, `score.json`,
  `make check` e revisão/auditoria (ADR-0007).
- **Checklist de release (cortar tag/push só com sim explícito do Mateus):**
  1. Classificar *patch* vs *minor* pelo acumulado em `[Unreleased]` (na dúvida sobre pixel ou endurecimento do `lint`, *minor*).
  2. Atualizar `version` em `pyproject.toml` e em `uv.lock` (mantendo o formato do `uv 0.11.9` do CI; conferir com `uv lock --check`).
  3. Se rasterização ou bancada mudou, regerar `docs/gallery/compare.png` e atualizar a tabela no `README.md`.
  4. Atualizar a tag `@vX.Y.Z` no `README.md` e fechar `[Unreleased]` em `[X.Y.Z] - YYYY-MM-DD` no `CHANGELOG.md`.
  5. Rodar `make check`, depois `uv sync` e conferir `uv run sara-draw --version`.
  6. Só após o sim do Mateus: commit `chore: versão X.Y.Z`, tag anotada `git tag -a vX.Y.Z -m "..."` e push/release.
