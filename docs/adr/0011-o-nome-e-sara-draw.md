# 0011 — O pacote, o import e o comando passam a se chamar sara-draw

**Status:** Aceita (09/12, decisão do Mateus)
**Data:** 2026-12-09
**Driver ★:** fidelidade às regras da pixel art (não muda); este ADR é de convenção

## Contexto

O repositório se chama `sara-draw` desde 02/11 (`mateuscamp/sara-draw`), mas a distribuição,
o import e o comando continuaram `ai-draw` / `ai_draw`: quem instala pelo nome do repositório
procura `sara-draw` e acha `ai-draw`. A memória de 02/11 já dizia que renomear o pacote exigia
decisão do Mateus e ADR. Nada foi publicado em índice nem com tag: a versão é `0.0.0`, e a
primeira versão cortada (0.1.0) vem depois desta troca.

## Alternativas consideradas

| Opção | Ganha | Perde | Por que não |
|---|---|---|---|
| Manter `ai-draw` no pacote e `sara-draw` no repositório | zero mudança | dois nomes para a mesma coisa, explicados no README para sempre | o Mateus escolheu um nome só |
| Renomear o repositório para `ai-draw` | o código não muda | o nome do projeto, que é `sara-draw` | o Mateus escolheu `sara-draw` |
| Só a distribuição (`pip install sara-draw`), import `ai_draw` | pouca mudança | o import e o comando ficam com o nome velho | ainda são dois nomes |
| **Tudo `sara-draw`: distribuição, import `sara_draw`, comando `sara-draw`** | um nome só, antes da primeira versão | todo arquivo que importa o pacote muda | — |

## Decisão

**A distribuição é `sara-draw`, o pacote é `src/sara_draw` (import `sara_draw`) e o comando é
`sara-draw`.** Muda junto tudo que carrega o nome: imports, `[project]` e `[project.scripts]` no
`pyproject.toml`, o `uv.lock`, o perfil do Hypothesis do `tests/conftest.py` (`"sara-draw"`), as
regras de arquitetura (`PACKAGE`), os exemplos, a galeria, o README, o `AGENTS.md` e o PLANO.

Não há apelido `ai-draw` para o comando nem módulo `ai_draw` de compatibilidade: sem versão
publicada, não há usuário a quem o apelido sirva, e ele seria um segundo nome a manter.

**Exceção ao `AGENTS.md`, decidida aqui:** a linha `"examples/**"` de
`[tool.ruff.lint.per-file-ignores]` tem um comentário que diz `ai-draw`; só o comentário muda, e
a regra fica igual. Nenhuma outra linha de `[tool.*]` nem o `scripts/portao.sh` mudam.

**O que não muda:** os ADRs 0001 a 0010 e as mensagens de commit são registro do que foi
decidido com o nome da época, e ficam como estão. Onde eles dizem `ai_draw`, leia `sara_draw`.

## Consequências

- Quem instalou do GitHub antes desta troca reinstala; o comando `ai-draw` deixa de existir.
- O `.venv` de cada worktree pede `uv sync` depois da troca, para o comando novo existir.
- A troca é mecânica e vai em commits só dela, sem mudança de comportamento: a suíte inteira e o
  placar da bancada saem iguais. O teste da CLI que lê o nome do programa muda o texto esperado
  de `ai-draw` para `sara-draw`, e isso é a decisão deste ADR, não uma asserção afrouxada.
- Fitness function: as regras de arquitetura passam a procurar `sara_draw`; um import de
  `ai_draw` que sobrar não acha pacote e reprova a suíte.
