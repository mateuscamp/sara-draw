# SPDX-License-Identifier: GPL-3.0-only
"""Even out the steps of a one-pixel line: a curve's steps change length in one direction.

A line is read as runs (straight stretches of cells) separated by diagonal steps. Along a
quarter circle the runs go from long and flat to long and steep without turning back; a run
out of that order is the jaggy a pixel artist fixes by hand. Swapping two neighboring runs
between equal diagonals keeps both ends of the stretch in place and the line connected. A
block of runs of three lengths or more is a curve and is sorted at once; a straight line has
two lengths at most, and their rhythm stays. A curve that bends both ways is two curves.

    >>> jagged = [(0, 0), (1, 0), (2, 0), (3, 0), (4, 1), (5, 2), (6, 2), (7, 3)]
    >>> even_out_steps(jagged, closed=False)[5]
    (5, 1)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sara_draw.pixel.runs import Step, Stretch, slope
from sara_draw.pixel.soften import soften

if TYPE_CHECKING:
    from collections.abc import Mapping
    from collections.abc import Set as AbstractSet

Cell = tuple[int, int]
Places = list[tuple[float, float]]

_NO_CELLS: frozenset[Cell] = frozenset()


def _steps(cells: list[Cell], *, closed: bool) -> list[Step]:
    ends = [*cells[1:], cells[0]] if closed else cells[1:]
    return [(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(cells, ends, strict=False)]


def _is_diagonal(step: Step) -> bool:
    return step[0] != 0 and step[1] != 0


def _split(steps: list[Step]) -> tuple[list[list[Step]], list[Step]]:
    """Runs of side steps, and the diagonal steps between them: one more run than diagonals."""
    runs: list[list[Step]] = [[]]
    diagonals: list[Step] = []
    for step in steps:
        if _is_diagonal(step):
            diagonals.append(step)
            runs.append([])
        else:
            runs[-1].append(step)
    return runs, diagonals


def _proposal(stretch: Stretch, index: int) -> tuple[int, int] | None:
    """The swap that puts run ``index`` back in the order of its neighbors, if it is out."""
    around = stretch.neighbors(index)
    if around is None:
        return None
    slopes = [slope(stretch.runs[i]) for i in (around[0], index, around[1])]
    if None in slopes:
        return None
    a, b, c = (slope or 0.0 for slope in slopes)
    if a == c or min(a, c) <= b <= max(a, c):
        return None
    target = around[1] if (b > c) == (c > a) else around[0]
    pair = (min(index, target), max(index, target))
    across = stretch.closed and pair == (0, len(stretch.runs) - 1)  # never: see ``_seam``
    return pair if not across and stretch.swappable(*pair) else None


def _out_of_order(stretch: Stretch) -> int:
    """How many runs sit outside the range of their two neighbors."""
    count = 0
    for index in range(len(stretch.runs)):
        around = stretch.neighbors(index)
        if around is None:
            continue
        slopes = [slope(stretch.runs[i]) for i in (around[0], index, around[1])]
        if None in slopes:
            continue
        a, b, c = (slope or 0.0 for slope in slopes)
        count += a != c and not min(a, c) <= b <= max(a, c)
    return count


def _swap(stretch: Stretch, pairs: list[tuple[int, int]]) -> None:
    for first, second in pairs:
        stretch.runs[first], stretch.runs[second] = stretch.runs[second], stretch.runs[first]


def _settle(stretch: Stretch) -> None:
    """Swap runs while it puts more of them in the order of their neighbors.

    Each pass decides all its swaps before making any, and drops the swaps that share a run,
    so the result does not depend on which end the line was drawn from. A pass that does not
    lower the count of runs out of order is undone and ends the settling: some lines swap two
    runs back and forth forever, and the count can only go down so many times (audit G1).
    """
    disorder = _out_of_order(stretch)
    while disorder:
        proposals = {pair for i in range(len(stretch.runs)) if (pair := _proposal(stretch, i))}
        used = [i for pair in proposals for i in pair]
        swaps = [pair for pair in proposals if used.count(pair[0]) == used.count(pair[1]) == 1]
        _swap(stretch, swaps)
        after = _out_of_order(stretch)
        if not swaps or after >= disorder:
            _swap(stretch, swaps)  # each swap undoes itself
            return
        disorder = after


def _curve_blocks(stretch: Stretch, held: list[bool], starts: set[int]) -> list[list[int]]:
    """The runs between equal diagonals, in blocks broken at every turn, kept corner or held run.

    And at each run in ``starts``: a curve that bends both ways, sorted as one, comes out clean
    and pixels off its path (audit, 04/11).
    """
    blocks: list[list[int]] = [[]]
    for index, run in enumerate(stretch.runs):
        before = stretch.diagonal_before(index)
        after = stretch.diagonals[index] if index < len(stretch.diagonals) else None
        plain = after is not None and slope(run) is not None and stretch.fits(run, after)
        curved = plain and before == after and not held[index]
        if index in starts or not curved:
            blocks.append([])
        if curved:
            blocks[-1].append(index)
    return [block for block in blocks if block]


def _sort_curves(stretch: Stretch, held: list[bool], starts: set[int]) -> None:
    """Order the runs of each curved block from one end's slope to the other's.

    A straight line has runs of at most two lengths, in a rhythm that must stay (2, 3, 2, 3).
    A block with three or more is a curve, whose runs grow or shrink without turning back; a
    run out of that order is the jaggy (2, 2, 1, 1, 2, 1, 1). Sorting keeps the block's runs and
    so both its ends in place. A ``held`` run, on a straight side of the path, never moves.
    """
    for block in _curve_blocks(stretch, held, starts):
        slopes = [slope(stretch.runs[i]) or 0.0 for i in block]
        if len(set(slopes)) < 3:  # noqa: PLR2004  # motivo: a straight line has two run lengths
            continue
        half = len(block) // 2
        first, last = sum(slopes[:half]), sum(slopes[-half:])
        if first == last:
            continue
        rising = first < last
        runs = sorted(
            (stretch.runs[i] for i in block), key=lambda run: slope(run) or 0.0, reverse=not rising
        )
        for i, run in zip(block, runs, strict=True):
            stretch.runs[i] = run


def _held_runs(cells: list[Cell], steps: list[Step], straight: AbstractSet[Cell]) -> list[bool]:
    """Per run, whether it touches a cell of ``straight``; ``cells[i]`` starts ``steps[i]``."""
    held = [False]
    for cell, step in zip(cells, steps, strict=False):
        held[-1] = held[-1] or cell in straight
        if _is_diagonal(step):
            held.append(False)
    return held


def _block_starts(cells: list[Cell], steps: list[Step], bends: Mapping[Cell, Places]) -> set[int]:
    """The runs a block must begin at for ``bends`` to cut the line on a diagonal.

    A run with a bend goes to one side whole: left out of both, it would stick out. The cut is
    its end nearer the bend's place on the path, which a mirror and the way the line runs keep
    (audit, 07/11); halfway to 1e-9, both, and the run stays. ``cells[i]`` starts ``steps[i]``.
    """
    ends = [i for i, step in enumerate(steps) if _is_diagonal(step)]
    starts = set[int]()
    for run, last in enumerate(ends):
        first = ends[run - 1] + 1 if run else 0
        corners = (cells[first - 1], cells[first]), (cells[(last + 1) % len(cells)], cells[last])
        for x, y in (place for cell in cells[first : last + 1] for place in bends.get(cell, [])):
            u, v = 2 * x - 1, 2 * y - 1  # doubled, like a corner as the sum of its two cells
            near = [round((u - a[0] - b[0]) ** 2 + (v - a[1] - b[1]) ** 2, 9) for a, b in corners]
            starts.update({run, run + 1} if near[0] == near[1] else {run + (near[1] < near[0])})
    return starts


def _seam(steps: list[Step]) -> int:
    """The step after a run in no curve, where a closed line starts (audit, 06/11).

    Rebuilt from inside a curve, the line went away with any runs that changed places across
    its start. A line on one diagonal never comes back, so such a run always exists.
    """
    start = max(i for i, step in enumerate(steps) if _is_diagonal(step)) + 1
    runs, diagonals = _split(steps[start:] + steps[:start])
    stretch = Stretch(runs[:-1], diagonals, closed=True)
    blocks = _curve_blocks(stretch, [False] * len(diagonals), set())
    outside = min(set(range(len(diagonals))).difference(*blocks))
    return (start + sum(len(run) + 1 for run in stretch.runs[: outside + 1])) % len(steps)


def _rebuild(start: Cell, stretch: Stretch) -> list[Cell]:
    cells = [start]
    for index, run in enumerate(stretch.runs):
        steps = [*run, *stretch.diagonals[index : index + 1]]
        for dx, dy in steps:
            cells.append((cells[-1][0] + dx, cells[-1][1] + dy))
    return cells


def even_out_steps(
    cells: list[Cell],
    *,
    closed: bool,
    straight: AbstractSet[Cell] = _NO_CELLS,
    bends: Mapping[Cell, Places] | None = None,
) -> list[Cell]:
    """Put the runs of a one-pixel line back in order, each between its neighbors' lengths.

    A run that is not straight (a corner the line keeps) and the runs at an open line's ends
    never move. The cells in ``straight`` lie on a straight side of the path: a curve's order
    never reaches the runs through them, whose rhythm is the side's own (``_sort_curves``). The
    cells in ``bends`` are where the path changes the way it turns, at the places it does: each
    side of them is a curve of its own.
    """
    steps = _steps(cells, closed=closed)
    if len(cells) < 3 or not any(map(_is_diagonal, steps)):  # noqa: PLR2004  # motivo: a line needs three cells to bend
        return list(cells)
    shift = _seam(steps) if closed else 0
    ordered = steps[shift:] + steps[:shift]
    runs, diagonals = _split(ordered)
    stretch = Stretch(runs[:-1] if closed else runs, diagonals, closed=closed)
    rotated = cells[shift:] + cells[:shift]
    held = _held_runs(rotated, ordered, straight)
    _sort_curves(stretch, held, _block_starts(rotated, ordered, bends or {}))
    _settle(stretch)
    moved = soften(stretch, held)
    rebuilt = _rebuild((cells[shift][0] + moved[0], cells[shift][1] + moved[1]), stretch)
    if not closed:
        return rebuilt
    del rebuilt[-1]
    return rebuilt[-shift:] + rebuilt[:-shift] if shift else rebuilt
