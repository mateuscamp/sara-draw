# SPDX-License-Identifier: GPL-3.0-only
"""A stroke read across: the runs of cells in each row or column, and the chains they make.

The width detectors of ``sara_draw.pixel.defects`` read a stroke here (ADR-0010). A run lies
across the stroke when it is no longer than ``longest``, which the detectors set one cell over
the stroke's width, so that a wobble or a bump is still read. Followed from one line to the next,
the runs across make a chain whose lengths are the stroke's width along the way.

    >>> bar = frozenset({(0, 0), (1, 0), (0, 1), (1, 1), (0, 2), (1, 2)})
    >>> chains(across_runs(bar, by_rows=True, longest=3))
    [[(0, (0, 1)), (1, (0, 1)), (2, (0, 1))]]
"""

from __future__ import annotations

Cell = tuple[int, int]
Cells = frozenset[Cell]
Run = tuple[int, int]
"""A maximal run of cells in one row or column: first and last position, inclusive."""
Placed = tuple[int, Run]
"""A run and the row (or column) it lies on."""


def runs_of(positions: list[int]) -> list[Run]:
    """The maximal runs of consecutive ``positions``, in order.

    >>> runs_of([3, 0, 1, 5, 6])
    [(0, 1), (3, 3), (5, 6)]
    """
    found: list[Run] = []
    for position in sorted(positions):
        if found and position == found[-1][1] + 1:
            found[-1] = (found[-1][0], position)
        else:
            found.append((position, position))
    return found


def across_runs(cells: Cells, *, by_rows: bool, longest: int) -> dict[int, list[Run]]:
    """Per row (or column), the runs no longer than ``longest``: the ones across a stroke.

    >>> tee = frozenset({(0, 0), (1, 0), (2, 0), (3, 0), (1, 1), (2, 1)})
    >>> sorted(across_runs(tee, by_rows=True, longest=3).items())
    [(0, []), (1, [(1, 2)])]
    """
    per_line: dict[int, list[int]] = {}
    for x, y in cells:
        line, position = (y, x) if by_rows else (x, y)
        per_line.setdefault(line, []).append(position)
    return {
        line: [run for run in runs_of(positions) if run[1] - run[0] < longest]
        for line, positions in per_line.items()
    }


def _touch(first: Run, second: Run) -> bool:
    return second[0] <= first[1] + 1 and first[0] <= second[1] + 1


def _parent(run: Run, previous: list[Run], current: list[Run]) -> Run | None:
    """The run of the line before that ``run`` continues: one each way, or the chain splits."""
    parents = [candidate for candidate in previous if _touch(candidate, run)]
    if len(parents) != 1:
        return None
    children = [candidate for candidate in current if _touch(parents[0], candidate)]
    return parents[0] if len(children) == 1 else None


def chains(across: dict[int, list[Run]]) -> list[list[Placed]]:
    """The across runs, followed from line to line while they continue one another.

    >>> chains({0: [(0, 1)], 1: [(1, 2)], 3: [(1, 2)]})
    [[(0, (0, 1)), (1, (1, 2))], [(3, (1, 2))]]
    """
    found: list[list[Placed]] = []
    tails: dict[Run, list[Placed]] = {}
    for line in sorted(across):
        tails = _grow_chains(line, across, tails, found)
    return found


def _grow_chains(
    line: int,
    across: dict[int, list[Run]],
    tails: dict[Run, list[Placed]],
    found: list[list[Placed]],
) -> dict[Run, list[Placed]]:
    """Add one line's runs to the chains they continue, or start new ones; return the tails."""
    current, previous = across[line], across.get(line - 1, [])
    next_tails: dict[Run, list[Placed]] = {}
    for run in current:
        parent = _parent(run, previous, current)
        chain = tails.get(parent) if parent is not None else None
        if chain is None:
            chain = list[Placed]()
            found.append(chain)
        chain.append((line, run))
        next_tails[run] = chain
    return next_tails


def run_lengths(cells: Cells, *, by_rows: bool) -> dict[Cell, int]:
    """For each cell, the length of its run in its row (or column).

    >>> lengths = run_lengths(frozenset({(0, 0), (1, 0), (1, 1)}), by_rows=True)
    >>> lengths[(0, 0)], lengths[(1, 1)]
    (2, 1)
    """
    lengths: dict[Cell, int] = {}
    for line, found in across_runs(cells, by_rows=by_rows, longest=len(cells) + 1).items():
        for first, last in found:
            for position in range(first, last + 1):
                cell = (position, line) if by_rows else (line, position)
                lengths[cell] = last - first + 1
    return lengths
