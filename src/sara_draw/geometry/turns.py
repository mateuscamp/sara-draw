# SPDX-License-Identifier: GPL-3.0-only
"""Which way a flattened path turns, and where it changes.

A curve that turns one way all along stays on one side of the line between its ends; where it
starts turning the other way, it is two curves (``sara_draw.pixel.steps``). The way a path turns
is read at each point, and rounded coordinates turn it both ways all along. So a curve counts
only as far as it swells off the line between its ends: that is what pixels can show.

    >>> inflections([(0, 0), (2, 0), (3, 1), (5, 1)], closed=False)
    [(1, 2)]
"""

from __future__ import annotations

import functools
import heapq
import itertools
import math
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sara_draw.geometry.path import Point

__all__ = ["inflections"]

# A turn smaller than this is float noise: a straight line's points differ by 1e-15.
_NOISE_DECIMALS = 9
# A curve closer than this to the line between its ends is straight, in pixels: coordinates rounded
# to quarters of a pixel stay within it (audit, 06/11). A wider reach takes in the small bends of
# real curves, and their lines leave the path. The reach of a straight middle line, in ``thin``.
_SWELLS_FROM = 0.25


class _Cut(NamedTuple):
    """Where the way changes, and the way after it.

    ``twice`` is twice the index, so that it can fall halfway between two points.
    """

    twice: int
    way: int


class _Curve(NamedTuple):
    """A stretch that turns one way, from one place to another, each as ``_Cut.twice``."""

    start: int
    end: int
    way: int


def _way(before: Point, at: Point, after: Point) -> int:
    """1 or -1 by the way the path turns at ``at``; 0 going straight or back the way it came.

    The sine, as a turn straight back is half a circle either way, and has no side.
    """
    ax, ay = at[0] - before[0], at[1] - before[1]
    bx, by = after[0] - at[0], after[1] - at[1]
    turn = round(math.sin(math.atan2(ax * by - ay * bx, ax * bx + ay * by)), _NOISE_DECIMALS)
    return (turn > 0) - (turn < 0)


def _together(points: Sequence[Point], *, closed: bool) -> list[list[int]]:
    """The indexes of ``points`` in runs, each point a float's noise from the one before it.

    The way read across two points that close is noise, any way at all: a closed curve whose
    last point lands 1e-14 from its first moved its bend with where it was drawn (audit, 07/11).
    So a run turns as one point, and all of it the same way, however the path runs.
    """
    runs: list[list[int]] = []
    for index, point in enumerate(points):
        if runs and not round(math.dist(points[runs[-1][-1]], point), _NOISE_DECIMALS):
            runs[-1].append(index)
        else:
            runs.append([index])
    if closed and len(runs) > 1 and not round(math.dist(points[-1], points[0]), _NOISE_DECIMALS):
        runs[0] = runs.pop() + runs[0]
    return runs


def _place(points: Sequence[Point], twice: int) -> Point:
    """The point at index ``twice / 2``, the middle of two points when that is no whole index."""
    count = len(points)
    (x0, y0), (x1, y1) = points[twice // 2 % count], points[(twice + 1) // 2 % count]
    return ((x0 + x1) / 2, (y0 + y1) / 2)


def _swell(points: Sequence[Point], curve: _Curve) -> float:
    """How far ``curve`` goes off the line between its ends, on the side it swells to.

    A loop has no such line, as it ends where it starts, or a float's noise away (audit, 07/11):
    it is how far it goes from there.
    """
    start = x0, y0 = _place(points, curve.start)
    x1, y1 = _place(points, curve.end)
    along, across = x1 - x0, y1 - y0
    length = math.hypot(along, across)
    inside = range((curve.start + 1) // 2, curve.end // 2 + 1)
    stretch = [points[index % len(points)] for index in inside]
    if not round(length, _NOISE_DECIMALS):
        return max(math.dist(point, start) for point in stretch)
    return max(curve.way * (across * (x - x0) - along * (y - y0)) / length for x, y in stretch)


class _Line:
    """The cuts of a path in order, linked both ways, each with the way of the curve after it.

    An open path has one more curve than cuts, so it gets a cut at each end that never goes.
    Places are ``_Cut.twice``.
    """

    def __init__(self, cuts: list[_Cut], count: int, *, closed: bool) -> None:
        ends = [] if closed else [(0, -cuts[0].way), (2 * (count - 1), 0)]
        line = sorted([*((cut.twice, cut.way) for cut in cuts), *ends])
        places = [place for place, _ in line]
        self.count: int = count
        self.closed: bool = closed
        self.way: dict[int, int] = dict(line)
        self.after: dict[int, int] = dict(
            itertools.pairwise([*places, places[0]] if closed else places)
        )
        self.before: dict[int, int] = {after: place for place, after in self.after.items()}

    def curve(self, place: int) -> _Curve:
        end = self.after[place]
        return _Curve(place, end if end > place else end + 2 * self.count, self.way[place])

    def curves(self) -> list[_Curve]:
        return [self.curve(place) for place in self.after]

    def has(self, curve: _Curve) -> bool:
        return curve.start in self.after and self.curve(curve.start) == curve

    def cuts(self) -> list[int]:
        inner = sorted(self.way)
        return inner if self.closed else inner[1:-1]

    def join(self, weak: set[int]) -> list[_Curve]:
        """Join each run of ``weak`` curves, by where they start, to the curves on its sides.

        Those two turn the same way when the run has an odd length, and become one curve.
        Otherwise the run keeps its middle cut, the same however the path runs and in a mirror
        (audit, 07/11). A run at an open path's end joins the one curve beside it. Returns the
        curves that changed.
        """
        if len(weak) == len(self.after):
            self.after, self.before, self.way = {}, {}, {}
            return []
        firsts = [place for place in weak if self.before.get(place) not in weak]
        return [curve for first in firsts for curve in self._join_run(self._run(first, weak))]

    def _run(self, first: int, weak: set[int]) -> list[int]:
        run = [first]
        while self.after[run[-1]] in weak:
            run.append(self.after[run[-1]])
        return [*run, self.after[run[-1]]]

    def _join_run(self, touched: list[int]) -> list[_Curve]:
        """Drop the cuts of a run of weak curves, ``touched`` from its first to the one after it."""
        last, length = 2 * (self.count - 1), len(touched) - 1
        at_end = not self.closed and (touched[0] == 0 or touched[-1] == last)
        middle = None if at_end or length % 2 else touched[length // 2]
        if middle is not None:
            self.way[middle] = self.way[touched[-1]]
        if touched[0] == 0 and not self.closed:
            self.way[0] = self.way[touched[-1]]
        beside = touched[0] if touched[0] == 0 and not self.closed else self.before[touched[0]]
        for place in touched:
            if place != middle and (self.closed or place not in {0, last}):
                self._drop(place)
        changed = [place for place in (beside, middle) if place is not None and place in self.after]
        return [self.curve(place) for place in changed]

    def _drop(self, place: int) -> None:
        before, after = self.before.pop(place), self.after.pop(place)
        del self.way[place]
        if before != place:
            self.after[before], self.before[after] = after, before


def _shown(points: Sequence[Point], cuts: list[_Cut], *, closed: bool) -> list[int]:
    """The places of ``cuts`` left once the curves that swell too little to show are joined.

    The least first, as joining makes a longer curve, which may swell enough; the ones that tie go
    at once. The measure leaves out where a curve is and how long: its swell, rounded like a turn,
    the same in a mirror and either way the path runs. A float's noise read one way and not the
    other once chose between curves that swell nothing, and their places chose between equal
    ones (audit, 07/11); the length of their chords then chose, and moved a cut to one end of a
    run of curves too small to show. A queue keeps the least at hand, and a curve that a join
    replaced is passed over when it comes up.
    """

    @functools.cache
    def strength(curve: _Curve) -> float:
        return round(_swell(points, curve), _NOISE_DECIMALS)

    if not cuts:
        return []
    line = _Line(cuts, len(points), closed=closed)
    queue = [(strength(curve), curve) for curve in line.curves()]
    heapq.heapify(queue)
    while queue:
        least, weak = queue[0][0], set[int]()
        while queue and queue[0][0] == least:
            curve = heapq.heappop(queue)[1]
            weak.update([curve.start] if line.has(curve) else [])
        if weak and least >= _SWELLS_FROM:
            break
        for curve in line.join(weak) if weak else []:
            heapq.heappush(queue, (strength(curve), curve))
    return line.cuts()


def inflections(points: Sequence[Point], *, closed: bool) -> list[tuple[int, int]]:
    """Where a path stops turning one way and starts turning the other, by index of ``points``.

    Each place is the middle of the stretch between the last point that turns one way and the
    first that turns the other: two points, or the same one twice. A straight stretch between
    them is no turn, and neither is a turn straight back. A closed path is read across its seam.
    A curve that stays within ``_SWELLS_FROM`` of the line between its ends is part of the ones
    around it.

    >>> inflections([(0, 0), (2, 0), (3, 1), (4, 2), (6, 2)], closed=False)
    [(2, 2)]
    >>> inflections([(0, 0), (4, 0), (5, 0.1), (6, 0), (10, 0)], closed=False)
    []
    """
    count, runs = len(points), _together(points, closed=closed)
    turning = sorted(
        (index, way)
        for at, run in enumerate(runs)
        if (closed or 0 < at < len(runs) - 1)
        and (way := _way(*(points[runs[(at + step) % len(runs)][0]] for step in (-1, 0, 1))))
        for index in run
    )
    wrapped = [(index + count, way) for index, way in turning[:1]] if closed else []
    cuts = [
        _Cut(a + b, way_b)
        for (a, way_a), (b, way_b) in itertools.pairwise([*turning, *wrapped])
        if way_a != way_b
    ]
    return [
        (twice // 2 % count, (twice + 1) // 2 % count)
        for twice in _shown(points, cuts, closed=closed)
    ]
