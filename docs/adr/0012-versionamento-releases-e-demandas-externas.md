# 0012 — Versionamento em 0.x, corte de releases e entrada de demandas externas

**Status:** Aceita (10/12, decisão do Mateus)
**Data:** 2026-12-10
**Driver ★:** determinismo e proveniência limpa (o driver ★ de pixel art não muda; este ADR governa o contrato com projetos consumidores)

## Contexto

Com a `v0.1.0` cortada em 10/12 (ADR-0011), o `sara-draw` passa a ser consumido por vários
projetos externos, cada um fixando uma tag fechada da biblioteca (`@vX.Y.Z`). O uso real nesses
projetos vai gerar pedidos de ajuste, correções de bug/lint e recursos novos.

Sem um critério rígido para subir versão e sinalizar impacto, uma atualização motivada por um
consumidor pode alterar silenciosamente os pixels gerados por outro projeto, quebrar seu CI via
`sara-draw lint`, ou mudar uma assinatura pública. Além disso, necessidades surgidas em projetos
externos precisam entrar com proveniência limpa (ADR-0004) e dentro do mesmo ciclo de qualidade
(ADR-0007).

## Alternativas consideradas

| Opção | Ganha | Perde | Por que não |
|---|---|---|---|
| SemVer pragmático (patch aceita mudança de pixel em bugfix localizado) | patch sai rápido para pequenos defeitos visuais | consumidor que atualiza `0.1.x` achando ser seguro pode ter sprites alterados ou CI quebrado | viola a expectativa de atualização segura entre patches |
| Notas só na tag anotada e na GitHub Release, sem `CHANGELOG.md` | um arquivo a menos para manter | quem consulta o repositório não vê o histórico acumulado nem o que já está em `[Unreleased]` | dificulta revisar impacto antes de subir a tag |
| Adicionar fitness function de versão em `tests/architecture/` agora | confere sincronia automática entre `pyproject.toml`, `README.md` e `CHANGELOG.md` | mais regra para manter antes de o fluxo rodar na prática | decidido deixar sem teste novo agora; revisitar se houver dessincronia |
| **SemVer estrito em `0.x` + `CHANGELOG.md` em inglês com marcadores + checklist + contrato de demanda externa** | consumidor sabe exatamente quando pode atualizar sem risco de pixel ou lint; entrada externa fica isolada de termos privados | até correção visual ou endurecimento do `lint` pede *minor* | — |

## Decisão

### 1. Política de versionamento (`0.x` por tags git anotadas `vX.Y.Z`)

Enquanto o pacote estiver na série `0.x`:

- **Patch (`v0.Y.Z`, `Z > 0`):** apenas alterações seguras para quem consome atualizar sem revisar
  artes nem pipelines:
  - correção de crash ou exceção inesperada;
  - erro de CLI ou de I/O que não altere os pixels renderizados;
  - remoção de falso positivo no `sara-draw lint` (menos falsos alarmes; nunca pode fazer um
    caso que antes passava passar a reprovar);
  - melhoria interna ou refatoração com saída pixel-a-pixel idêntica e sem quebra de API.
- **Minor (`v0.Y.0`, `Y > 1`):** qualquer mudança que possa afetar arte, validação ou contrato
  de uso de projetos consumidores:
  - qualquer mudança que possa alterar pixels de cenas existentes (inclusive correção de defeito
    visual ou redução no placar da bancada `tests/bench/score.json`);
  - qualquer endurecimento no `sara-draw lint` ou em `pixel/defects.py` que possa passar a
    reprovar (`exit 1`) uma entrada que antes passava;
  - recurso novo na biblioteca Python ou na CLI;
  - mudança ou quebra na API pública ou nas opções de CLI.
  - Na dúvida se uma alteração mexe em pixel ou endurece o `lint`, ela vai em *minor*.
- **`v1.0.0`:** reservado para decisão futura explícita do Mateus quando a API pública e as
  saídas estiverem estabilizadas.
- **Imutabilidade de tags:** tags publicadas (`vX.Y.Z`) nunca são movidas, reescritas nem
  apagadas. Projetos consumidores pinam uma tag fechada (`@vX.Y.Z`); usar `main` fica explícito
  como acompanhamento contínuo sem garantia de estabilidade.

### 2. Registro e sinalização de impacto (`CHANGELOG.md` e tag anotada)

- O repositório mantém `CHANGELOG.md` na raiz, em inglês (mesmo idioma do `README.md`), voltado
  a quem consome a biblioteca.
- Toda mudança visível ao consumidor entra imediatamente em `## [Unreleased]` com pelo menos um
  marcador explícito de impacto quando aplicável:
  - `[pixels]` — pode alterar pixels renderizados de cenas existentes; o consumidor deve revisar
    visualmente ou comparar diffs ao atualizar;
  - `[lint]` — altera o comportamento do `sara-draw lint` (endurecimento exige *minor*; remoção
    de falso positivo pode sair em *patch*);
  - `[api]` — adiciona, altera ou remove API pública Python ou flags/comandos da CLI.
- Mudanças puramente internas sem efeito em API, pixels ou `lint` não precisam de marcador de
  impacto (ou ficam fora do changelog se não interessarem ao consumidor, como notas de processo).
- Ao cortar uma release, o texto da seção `[X.Y.Z] - YYYY-MM-DD` (incluindo os marcadores) é
  reproduzido na mensagem da tag anotada e na GitHub Release correspondente.

### 3. Checklist curto de corte de release

1. **Classificar o salto** (*patch* vs *minor*) conferindo todas as entradas acumuladas em
   `[Unreleased]` pelos critérios acima (na dúvida sobre pixels ou endurecimento de `lint`, *minor*).
2. **Atualizar a versão** em `pyproject.toml` (`[project].version`) e no bloco de `sara-draw` em
   `uv.lock`, mantendo o formato do `uv 0.11.9` fixado no CI (`.github/workflows/check.yml`), e
   conferir com `uv lock --check`.
3. **Atualizar a galeria, se aplicável:** quando a rasterização ou o placar da bancada mudar,
   regerar `docs/gallery/compare.png` (`uv run sara-draw render docs/gallery/compare.py --scale 4`)
   e atualizar a tabela em `README.md` (`uv run python docs/gallery/scores.py`).
4. **Atualizar documentos de versão:** atualizar a tag de instalação `@vX.Y.Z` no `README.md` e
   fechar `## [Unreleased]` em `CHANGELOG.md` sob `## [X.Y.Z] - YYYY-MM-DD`, preservando os
   marcadores `[pixels]`, `[lint]` e `[api]`.
5. **Rodar o portão completo:** `make check` deve aprovar sem ressalvas (`uv lock --check`,
   trilhos, formatação, lint, supressões, tipos, suíte inteira incluindo `test_gallery.py` e
   `uv audit`).
6. **Conferir instalação local:** rodar `uv sync` e validar que `uv run sara-draw --version`
   imprime `sara-draw X.Y.Z`.
7. **Cortar e publicar só com o sim explícito do Mateus:** commit `chore: versão X.Y.Z`, tag
   anotada `git tag -a vX.Y.Z -m "..."`, push do branch e da tag, e publicação da GitHub Release.

### 4. Contrato de entrada de demandas de projetos consumidores

- **Reprodutor mínimo genérico e proveniência limpa (ADR-0004):** toda demanda vinda de projeto
  consumidor entra traduzida em caso mínimo e genérico (geometria abstrata, cores arbitrárias,
  nomenclatura em inglês). É proibido trazer nome de projeto, personagem, asset, paleta,
  constante ou caminho privado para código, testes, exemplos, `CHANGELOG.md` ou mensagens de
  commit. Os hooks locais `pre-commit` e `commit-msg` continuam obrigatórios (nunca `--no-verify`).
- **Ciclo padrão de mudança (ADR-0007):**
  - Se a demanda exigir nova fronteira entre camadas, dependência nova ou mudança de convenção,
    o ADR vem antes do código.
  - A mudança segue TDD: teste de reprodução visto falhar na asserção (vermelho) → correção ou
    recurso mínimo (verde) → refatoração → erro deliberado antes do commit.
  - Se tocar rasterização ou detectores, mede e mantém a catraca de `tests/bench/score.json`.
  - Registra a mudança em `CHANGELOG.md` (`[Unreleased]`) com os marcadores `[pixels]`, `[lint]`
    e `[api]` adequados, e roda `make check`.
  - Passa pela revisão em contexto separado antes do push (`/code-review` se tocar `pixel/` ou
    fronteira de ADR, seguido de `/code-audit`, ADR-0007).

## Consequências

**Ganha:**
- Projetos consumidores podem pinar `@vX.Y.Z` com previsibilidade: um salto de *patch* não altera
  pixels nem endurece o `lint` de surpresa.
- Todo salto de *minor* deixa explícito no `CHANGELOG.md` e na tag se houve impacto em `[pixels]`,
  `[lint]` ou `[api]`.
- Demandas externas alimentam a biblioteca sem acoplar o `sara-draw` a projetos específicos nem
  vazar contexto privado.

**Perde:**
- Mesmo um bugfix visual localizado que altere poucos pixels em cenas existentes exige um salto
  de *minor* (`v0.Y.0`).

**Aceito conscientemente:**
- Não há fitness function em `tests/architecture/` validando a coerência entre `pyproject.toml`,
  `README.md` e `CHANGELOG.md` por enquanto; o checklist da seção 3 e o `make check` (`uv lock --check`,
  `test_gallery.py`) cobrem o corte atual. Revisitar se ocorrer dessincronia em releases futuras.

## Governança

| O que verifica | Mecanismo | Onde roda | Falha quando |
|---|---|---|---|
| lock em dia com a versão do `pyproject.toml` | `uv lock --check` | `make check`, hook Stop, CI | `pyproject.toml` muda de versão sem atualizar `uv.lock` |
| galeria e tabela do `README.md` em dia | `tests/test_gallery.py` | `make check`, `pytest`, CI | rasterização ou `score.json` muda sem regerar imagem/tabela |
| nenhum termo privado de consumidor ou origem | hooks locais `pre-commit` e `commit-msg` | cada commit | termo privado no diff, nome de arquivo ou mensagem |
| ciclo TDD, marcadores no `CHANGELOG.md` e revisão | `/code-audit` (e `/code-review` se `pixel/` ou ADR) | revisão antes do push | demanda externa sem teste, mudança não sinalizada ou sem auditoria |

Regra derivada no `AGENTS.md`: seção "Versionamento, releases e demandas externas (ADR-0012)".
