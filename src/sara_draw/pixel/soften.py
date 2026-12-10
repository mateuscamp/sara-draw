# SPDX-License-Identifier: GPL-3.0-only
"""Pass steps between neighboring runs while one is over twice the other (``abrupt_steps``).

The last stage of ``sara_draw.pixel.steps.even_out_steps``, after the runs are in order.

    >>> from sara_draw.pixel.runs import Stretch
    >>> flat = Stretch([[], [(1, 0)] * 5, [], []], [(1, 1)] * 3, closed=False)
    >>> soften(flat, [False] * 4)
    (0, 0)
    >>> [len(run) + 1 for run in flat.runs]
    [1, 4, 3, 1]
"""

from __future__ import annotations

import itertools
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sara_draw.pixel.runs import Step, Stretch

__all__ = ["soften"]

# The shortest run that may be over twice its neighbor; 2 against 1 is how a curve leaves a row.
_ABRUPT_FROM = 3


def _cells_along(run: list[Step], axis: int) -> int | None:
    """The cells ``run`` lays along ``axis`` (0 a row, 1 a column); None if it runs across."""
    if any(step[1 - axis] for step in run):
        return None
    return len(run) + 1


def _reach(stretch: Stretch, index: int, axis: int) -> float | None:
    """A run's length as the eye reads it: half of it on top of a round shape.

    The top is the run whose diagonals turn back across ``axis``: both sides share it. A run
    that goes against the diagonal after it, where a line crosses itself, has no length to trade:
    the step it would give is not among its own (audit, 03/12).
    """
    run = stretch.runs[index]
    length = _cells_along(run, axis)
    before = stretch.diagonal_before(index)
    after = stretch.diagonals[index] if index < len(stretch.diagonals) else None
    if length is None or before is None or after is None or not stretch.fits(run, after):
        return None
    if before == after:
        return length
    turns_back = before[axis] == after[axis] and before[1 - axis] != after[1 - axis]
    return length / 2 if turns_back else None


def _gentler(stretch: Stretch, index: int, held: list[bool]) -> list[tuple[int, int, Step]]:
    """The step that run ``index`` and the next should trade, if one is over twice the other.

    It goes from the longer to the shorter, along the axis both lie on: (giver, taker, step).
    """
    after = (index + 1) % len(stretch.runs) if stretch.closed else index + 1
    if after >= len(stretch.runs) or index >= len(stretch.diagonals) or held[index] or held[after]:
        return []
    diagonal = stretch.diagonals[index]
    for axis in (0, 1):
        first, second = _reach(stretch, index, axis), _reach(stretch, after, axis)
        if first is None or second is None:
            continue
        longer, shorter = max(first, second), min(first, second)
        if longer > 2 * shorter and longer >= _ABRUPT_FROM:
            step = (diagonal[0], 0) if axis == 0 else (0, diagonal[1])
            giver, taker = (index, after) if first > second else (after, index)
            return [(giver, taker, step)]
    return []


def _unmixed(stretch: Stretch, trades: list[tuple[int, int, Step]]) -> list[tuple[int, int, Step]]:
    """The trades that leave every run going one way.

    Between two tops, a one-cell run is wanted by both, across and down: it would become a
    corner. Every trade it takes part in is dropped, and the corner of the shape stays as it is.
    """
    ways: dict[int, set[Step]] = {}
    for giver, taker, step in trades:
        ways.setdefault(taker, set(stretch.runs[taker])).add(step)
        _ = ways.setdefault(giver, set(stretch.runs[giver]))
    mixed = {index for index, steps in ways.items() if len(steps) > 1}
    return [trade for trade in trades if not mixed & {trade[0], trade[1]}]


def _swings(runs: list[list[Step]], *, closed: bool) -> set[int]:
    """The runs in an a, b, a of short runs on one axis: the stroke that swells and thins.

    Read across the line, a 1 between two 2s (or a 2 between two 1s) is the wobble the detector
    counts. A run across the axis lays one cell on each line of it, so it reads as 1.
    """
    count, found = len(runs), set[int]()
    middles = range(count) if closed else range(1, count - 1)
    for middle, axis in itertools.product(middles, (0, 1)):
        trio = [(middle + offset) % count for offset in (-1, 0, 1)]
        first, second, third = (_cells_along(runs[i], axis) or 1 for i in trio)
        if first == third != second and max(first, second) <= 2:  # noqa: PLR2004  # motivo: the one-pixel line's swing
            found.update(trio)
    return found


def _no_new_swing(
    stretch: Stretch, trades: list[tuple[int, int, Step]]
) -> list[tuple[int, int, Step]]:
    """The trades, unless together they make a swing that was not there (``_swings``).

    The side of a narrow shape is long next to a tip of one cell: passing a cell to the runs
    beside the tip makes 2, 1, 2 across it, a wobble worse than the step it smooths.
    """
    after = [list(run) for run in stretch.runs]
    for giver, taker, step in trades:
        after[giver].remove(step)
        after[taker].append(step)
    new = _swings(after, closed=stretch.closed) - _swings(stretch.runs, closed=stretch.closed)
    return [trade for trade in trades if not new & {trade[0], trade[1]}]


def soften(stretch: Stretch, held: list[bool]) -> Step:
    """Pass a step from a run to its neighbor while one is over twice the other.

    The flat top of a large circle reads as an octagon when the next run is a third of it
    (``abrupt_steps``); a pixel artist shortens the top and lengthens the runs after it. Every
    pass decides its trades before making any, so both sides of a top give at once and a
    mirrored shape stays mirrored. A trade always goes from longer to shorter, so it ends.

    Returns how far the first cell moves: a closed line is rebuilt from the start of its first
    run, and a trade across that seam carries the start with it.
    """
    start = (0, 0)
    while trades := _no_new_swing(
        stretch,
        _unmixed(
            stretch, [t for i in range(len(stretch.runs)) for t in _gentler(stretch, i, held)]
        ),
    ):
        for giver, taker, step in trades:
            stretch.runs[giver].remove(step)
            stretch.runs[taker].append(step)
            sign = (giver == 0 and taker != 1) - (taker == 0 and giver != 1)
            start = (start[0] + sign * step[0], start[1] + sign * step[1])
    return start
