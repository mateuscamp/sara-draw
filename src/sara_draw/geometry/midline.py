# SPDX-License-Identifier: GPL-3.0-only
"""The line along the middle of a shape thinner than a given width.

A shape thinner than a pixel all along has no inside to sample at one pixel: a long sliver
covers one pixel center, or none. Its middle line keeps its length and its place, and drawn
one pixel wide it is what the shape looks like at that size (``sara_draw.pixel.fill``).

The two sides run from one end of the shape to the other. The middle line joins the halfway
points between them, taken at the same share of each side's length, and ends at a tip or at
the middle of a blunt end.

    >>> midline(((0, 0), (8, 0), (8, 0.5), (0, 0.5)), 1)
    ((8.0, 0.25), (7.75, 0.25), (0.25, 0.25), (0.0, 0.25))
"""

from __future__ import annotations

import bisect
import itertools
import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sara_draw.geometry.path import Point

    # How far out a vertex is, negated, and where: what sorts the outer one first.
    Place = tuple[float, float, float]

__all__ = ["distance_to_line", "midline", "straightened"]

# Turns this close, in radians, are the same turn, and shares of a length this close the same
# share: what rounding adds is far smaller.
_ALIKE = 1e-9
# Decimal places of a pixel kept to compare two places, for the same reason.
_PLACES = 6


def midline(points: Sequence[Point], width: float) -> tuple[Point, ...] | None:
    """The middle line of the closed contour ``points``, if it is thinner than ``width``.

    None when the shape is ``width`` wide or more somewhere, or has no area.

    >>> midline(((0, 0), (1, 0), (1, 1), (0, 1)), 1) is None
    True
    """
    if not _could_be_thin(points, width):
        return None
    sides = _thin_sides(points, width)
    if sides is None:
        return None
    near, far = sides
    middles = _middles(near, far) or [_halfway(near[0], near[-1])]
    start = _end(near, far, width, middles[0])
    finish = _end(near[::-1], far[::-1], width, middles[-1])
    return tuple(point for point, _ in itertools.groupby([start, *middles, finish]))


def straightened(line: tuple[Point, ...], tolerance: float) -> tuple[Point, ...]:
    """Only the ends of ``line``, if all of it lies within ``tolerance`` of the chord between them.

    A straight middle line comes in many short segments, and the pixel line takes those for a
    curve and sorts its steps, which bends it off the shape (audit, 04/11). All or nothing: a
    real curve keeps every point, or its smooth steps would turn into a polygon's.

    >>> straightened(((0, 0), (5, 0.2), (10, 0)), 0.25)
    ((0, 0), (10, 0))
    """
    start, end = line[0], line[-1]
    near = all(_to_segment(point, start, end) <= tolerance for point in line)
    return (start, end) if near else line


def distance_to_line(point: Point, line: tuple[Point, ...]) -> float:
    """How far ``point`` is from the open polyline ``line``.

    >>> distance_to_line((5, 3), ((0, 0), (10, 0)))
    3.0
    """
    return min(
        (_to_segment(point, start, end) for start, end in itertools.pairwise(line)),
        default=math.dist(point, line[0]),
    )


def _could_be_thin(points: Sequence[Point], width: float) -> bool:
    """Spares the slower test a shape too large for its way around to be thin.

    A shape thinner than ``width`` all along has less area than ``width`` times half its way
    around: each side is at least as long as the shape.
    """
    ends = [*points[1:], *points[:1]]
    pairs = list(zip(points, ends, strict=True))
    area = abs(math.fsum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in pairs)) / 2
    around = math.fsum(math.dist(start, end) for start, end in pairs)
    return 0 < area < width * around / 2


def _thin_sides(points: Sequence[Point], width: float) -> tuple[list[Point], list[Point]] | None:
    """The two sides, if they stay within ``width`` of each other all along.

    The two vertices farthest apart are the ends of a shape that bends little. Bent past a
    half turn (a U, an arc of 270 degrees) they are not: split there, each side holds a piece
    of both and they look far apart, so the shape was sampled as nothing or as its own outline
    (06/12). The ends are then looked for where the outline turns back.

    A point repeated in a row, or the first one closing the contour, counts once: counted twice
    it moved the middle of the outline, and the ends, with where the contour started (audit,
    07/12).
    """
    outline = [point for point, _ in itertools.groupby(points)]
    outline = outline[: -1 if len(outline) > 1 and outline[0] == outline[-1] else None]
    straight = _sides(outline, *_far_ends(outline))
    if not _apart(*straight, width):
        return straight
    ends = _turned_ends(outline, width)
    if ends is None:
        return None
    bent = _sides(*ends)
    return None if _apart(*bent, width) else bent


def _far_ends(points: Sequence[Point]) -> tuple[int, int]:
    """The two ends, by index: an end is the vertex farthest from the other.

    The search starts from the outermost vertex, never from the first: the first one moved the
    ends with where the contour started (audit, 07/12).
    """
    order = _outer_first(points)
    outermost = min(range(len(points)), key=order.__getitem__)
    first = _farthest(points, points[outermost], order)
    return first, _farthest(points, points[first], order)


def _sides(points: Sequence[Point], first: int, last: int) -> tuple[list[Point], list[Point]]:
    """The two sides from the vertex ``first`` to the vertex ``last``, one each way around."""
    count = len(points)
    forward = (last - first) % count
    near = [points[(first + step) % count] for step in range(forward + 1)]
    far = [points[(first - step) % count] for step in range(count - forward + 1)]
    return near, far


def _farthest(points: Sequence[Point], origin: Point, order: list[Place]) -> int:
    """The index of the point farthest from ``origin``; on a tie, the least ``order``."""

    def rank(index: int) -> tuple[float, Place]:
        return -round(math.dist(points[index], origin), _PLACES), order[index]

    return min(range(len(points)), key=rank)


def _turned_ends(outline: list[Point], width: float) -> tuple[list[Point], int, int] | None:
    """The outline and its two ends, by index: where it turns back the most within ``width``.

    An end turns the outline half a turn within the shape's own width. A bend of the shape
    turns one side as much as it turns the other the opposite way, far along the outline.
    The second end is looked for more than a quarter of the way around from the first, so
    that it is not the other corner of the same blunt end.
    """
    along = _lengths([*outline, outline[0]])
    around = along.pop()
    back = _turned_back(_turns(outline), along, around, width)
    order = _outer_first(outline)
    first = _most_turned(range(len(outline)), back, order)
    away = [
        index
        for index, place in enumerate(along)
        if around / 4 < (place - along[first]) % around < 3 * around / 4
    ]
    return (outline, first, _most_turned(away, back, order)) if away else None


def _most_turned(indices: Sequence[int], back: list[float], order: list[Place]) -> int:
    """The one of ``indices`` where the outline turns back the most: on a tie, the least ``order``.

    The two ends of a band turn back alike, and so do the two corners of a blunt end. Within
    ``_ALIKE`` they are a tie, or rounding would choose, and the same shape a few pixels away
    would get its line from another corner (review, 07/12).
    """
    most = max(back[index] for index in indices)
    alike = (index for index in indices if back[index] >= most - _ALIKE)
    return min(alike, key=order.__getitem__)


def _outer_first(outline: Sequence[Point]) -> list[Place]:
    """What puts each vertex before another: farther from the middle of the outline, then its place.

    It settles a tie by where the vertices are, never by their index: taken by index, the line
    of a U ran between other corners by where its contour started, and the U filled differently
    (audit, 07/12). The farthest corners of two blunt ends are the outer ones, so a shape that
    is its own mirror image keeps a line that is too.
    """
    count = len(outline)
    middle = (math.fsum(x for x, _ in outline) / count, math.fsum(y for _, y in outline) / count)
    return [
        (
            -round(math.dist(point, middle), _PLACES),
            round(point[0], _PLACES),
            round(point[1], _PLACES),
        )
        for point in outline
    ]


def _turns(outline: list[Point]) -> list[float]:
    """The angle the outline turns by at each vertex, positive the way it goes around."""
    count = len(outline)
    angles = [
        _turn(outline[index - 1], outline[index], outline[(index + 1) % count])
        for index in range(count)
    ]
    way = 1.0 if math.fsum(angles) > 0 else -1.0
    return [way * angle for angle in angles]


def _turn(before: Point, at: Point, after: Point) -> float:
    (bx, by), (ax, ay), (cx, cy) = before, at, after
    in_x, in_y, out_x, out_y = ax - bx, ay - by, cx - ax, cy - ay
    return math.atan2(in_x * out_y - in_y * out_x, in_x * out_x + in_y * out_y)


def _turned_back(
    turns: list[float], along: list[float], around: float, reach: float
) -> list[float]:
    """How much the outline turns near each vertex: a turn counts less the farther along it is.

    Whole at the vertex, down to nothing at ``reach``. Counted whole all the way, every vertex
    within ``reach`` of a blunt end has the same half turn, and the end was taken on a side, up
    to a pixel short, on an outline cut into steps shorter than that (review, 07/12).

    Three laps of running sums, of the turns and of each turn times its place, so that a window
    across the first vertex is a few differences.
    """
    laps = [place + lap * around for lap in (-1, 0, 1) for place in along]
    summed = list(itertools.accumulate(turns * 3, initial=0.0))
    placed = (turn * place for turn, place in zip(turns * 3, laps, strict=True))
    moments = list(itertools.accumulate(placed, initial=0.0))

    def near(place: float) -> float:
        low, at = bisect.bisect_left(laps, place - reach), bisect.bisect_left(laps, place)
        high = bisect.bisect_right(laps, place + reach)
        before = place * (summed[at] - summed[low]) - (moments[at] - moments[low])
        after = (moments[high] - moments[at]) - place * (summed[high] - summed[at])
        return summed[high] - summed[low] - (before + after) / reach

    return [near(place) for place in along]


def _apart(near: list[Point], far: list[Point], width: float) -> bool:
    """Whether the sides get ``width`` apart: some vertex of one is that far from the other.

    It stops at the first such vertex, so a shape that is not thin is told in a few steps.
    """
    pairs = itertools.chain(((point, far) for point in near), ((point, near) for point in far))
    return any(_to_side(point, side) >= width for point, side in pairs)


def _to_side(point: Point, side: list[Point]) -> float:
    return min(_to_segment(point, start, end) for start, end in itertools.pairwise(side))


def _to_segment(point: Point, start: Point, end: Point) -> float:
    (px, py), (sx, sy), (ex, ey) = point, start, end
    dx, dy = ex - sx, ey - sy
    squared = dx * dx + dy * dy
    share = 0.0 if squared == 0 else ((px - sx) * dx + (py - sy) * dy) / squared
    share = min(max(share, 0.0), 1.0)
    return math.hypot(px - sx - share * dx, py - sy - share * dy)


def _middles(near: list[Point], far: list[Point]) -> list[Point]:
    """The halfway points between the sides, at each vertex's share of its side's length.

    One point where both sides have a vertex at the same share. Rounding tells the two shares
    apart or not by where the shape is, and the line had two points there, or one (07/12).
    """
    near_lengths, far_lengths = _lengths(near), _lengths(far)
    shares = {length / near_lengths[-1] for length in near_lengths}
    shares |= {length / far_lengths[-1] for length in far_lengths}
    return [
        _halfway(_at(near, near_lengths, share), _at(far, far_lengths, share))
        for share in _told_apart(sorted(shares - {0.0, 1.0}))
    ]


def _told_apart(shares: list[float]) -> list[float]:
    """``shares``, which come in order, without those within ``_ALIKE`` of the one kept before."""
    kept: list[float] = []
    for share in shares:
        if not kept or share - kept[-1] > _ALIKE:
            kept.append(share)
    return kept


def _lengths(side: list[Point]) -> list[float]:
    """How far along ``side`` each of its vertices is."""
    steps = (math.dist(start, end) for start, end in itertools.pairwise(side))
    return list(itertools.accumulate(steps, initial=0.0))


def _at(side: list[Point], lengths: list[float], share: float) -> Point:
    """The point ``share`` of the way along ``side``."""
    target = share * lengths[-1]
    index = min(max(bisect.bisect_left(lengths, target), 1), len(side) - 1)
    span = lengths[index] - lengths[index - 1]
    along = (target - lengths[index - 1]) / span if span else 0.0
    (sx, sy), (ex, ey) = side[index - 1], side[index]
    return (sx + along * (ex - sx), sy + along * (ey - sy))


def _halfway(first: Point, second: Point) -> Point:
    return ((first[0] + second[0]) / 2, (first[1] + second[1]) / 2)


def _end(near: list[Point], far: list[Point], width: float, inside: Point) -> Point:
    """Where the middle line ends, coming from ``inside`` on the way to the tip of both sides.

    A blunt end's middle lies halfway between the last vertices of each side within ``width``
    of the tip. On a pointed or round tip the line is already at least as close to the tip as
    that point: aimed at it, the line would turn back (audit, 04/11), so the tip is the end.
    """
    tip, aim = near[0], _halfway(_last_within(near, width), _last_within(far, width))
    return tip if math.dist(tip, inside) <= math.dist(tip, aim) else aim


def _last_within(side: list[Point], width: float) -> Point:
    tip = side[0]
    return list(itertools.takewhile(lambda point: math.dist(tip, point) <= width, side))[-1]
