# SPDX-License-Identifier: GPL-3.0-only
"""The runs of a one-pixel line: straight stretches of cells between diagonal steps.

``sara_draw.pixel.steps`` puts them in order and ``sara_draw.pixel.soften`` evens their lengths;
both read the line as a ``Stretch``.

    >>> slope([(1, 0), (1, 0)])
    0.3333333333333333
"""

from __future__ import annotations

__all__ = ["Step", "Stretch", "slope"]

Step = tuple[int, int]


def slope(run: list[Step]) -> float | None:
    """Rise over run of a stretch; None for a kept corner, which mixes directions."""
    if not run:
        return 1.0
    if any(step != run[0] for step in run):
        return None
    length = len(run) + 1
    return 1 / length if run[0][1] == 0 else float(length)


class Stretch:
    """The runs of one line with the diagonals between them; open or closed."""

    def __init__(self, runs: list[list[Step]], diagonals: list[Step], *, closed: bool) -> None:
        """``runs`` has one more item than ``diagonals``, or as many when ``closed``."""
        self.runs: list[list[Step]] = runs
        self.diagonals: list[Step] = diagonals
        self.closed: bool = closed

    def diagonal_before(self, index: int) -> Step | None:
        """The diagonal step that leads into run ``index``; None at an open line's start."""
        if index == 0:
            return self.diagonals[-1] if self.closed else None
        return self.diagonals[index - 1]

    def fits(self, run: list[Step], diagonal: Step) -> bool:
        """Whether every step of ``run`` goes the way ``diagonal`` goes on its own axis."""
        return all(step in {(diagonal[0], 0), (0, diagonal[1])} for step in run)

    def swappable(self, first: int, second: int) -> bool:
        """Two neighbors that lie between three equal diagonals, both plain runs."""
        before, between = self.diagonal_before(first), self.diagonals[first]
        after = self.diagonals[second] if second < len(self.diagonals) else None
        if before is None or after is None or not before == between == after:
            return False
        return all(
            slope(self.runs[i]) is not None and self.fits(self.runs[i], between)
            for i in (first, second)
        )

    def neighbors(self, index: int) -> tuple[int, int] | None:
        """The runs on both sides of run ``index``; None at an open line's ends."""
        count = len(self.runs)
        if self.closed:
            return (index - 1) % count, (index + 1) % count
        return (index - 1, index + 1) if 0 < index < count - 1 else None
