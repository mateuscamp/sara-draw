# SPDX-License-Identifier: GPL-3.0-only
"""Defect detectors: the mistakes a pixel artist avoids, each counted as a number.

They measure and never change a pixel, and are meant to be 0 on clean pixel art. Where they
are not, it is known:

- ``stray_cells`` also counts what keeping a wide circle's steps in order costs its place
  (ADR-0008);
- ``edge_bumps`` reads the ink and not the path that drew it: where a wide stroke passes closer
  to itself than it is wide (a thin triangle, a hairpin, a loop), the two stretches are one
  piece of ink, and it counts where that piece swells and comes back; a mark one pixel out on
  the side of a stem, 2 to ``width`` pixels tall (the flag of a "1"), counts 1 (ADR-0010);
- ``wobble`` counts on some clean straight lines 2 pixels wide or more: near the diagonal the
  width read across goes 2, 3, 2;
- ``thickness_defects`` counts high on a narrow ellipse.

The bench (``tests/bench``) holds the score of the rasterizer and only lets it go down.

They read a set of cells, ``(x, y)`` pairs, which ``cells_of`` takes from a canvas, and
``stray_cells`` also the path those cells should follow:

    >>> from sara_draw.grid.rows import from_rows
    >>> line = cells_of(from_rows(["#..", "##.", ".##"], {"#": (0, 0, 0, 255)}))
    >>> l_corners(line), components(line)
    (3, 1)
"""

from __future__ import annotations

import itertools
import operator
from collections import Counter
from numbers import Integral
from typing import TYPE_CHECKING, cast

from sara_draw.errors import SettingError
from sara_draw.geometry.midline import distance_to_line
from sara_draw.pixel.across import Placed, Run, across_runs, chains, run_lengths, runs_of

if TYPE_CHECKING:
    from sara_draw.geometry.path import Point
    from sara_draw.grid.canvas import Canvas, Color

Cell = tuple[int, int]
Cells = frozenset[Cell]

# A step this long or longer may be abrupt; 2 against 1 is how any curve leaves a straight run.
_ABRUPT_FROM = 3
# How far from its path a pixel's center can lie and still be on the line. Sorted steps take this
# much off a wide circle with no defect to show: 1.0 counted the clean circles (decision, 07/11).
_STRAY_FROM = 1.5
# A swell this many lines long or longer is an edge bump; one line of it is a wobble (ADR-0010).
_SWELL_FROM = 2
_EIGHT = tuple((dx, dy) for dx, dy in itertools.product((-1, 0, 1), repeat=2) if dx or dy)


def cells_of(canvas: Canvas, color: Color | None = None) -> Cells:
    """The cells of ``color``, or of every opaque pixel when no color is given."""
    found: set[Cell] = set()
    for y, x in itertools.product(range(canvas.height), range(canvas.width)):
        pixel = canvas.color_at(x, y)
        if pixel is not None and (pixel == color if color is not None else pixel[3] != 0):
            found.add((x, y))
    return frozenset(found)


def _neighbors(cell: Cell) -> list[Cell]:
    x, y = cell
    return [(x + dx, y + dy) for dx, dy in _EIGHT]


def orphans(cells: Cells) -> int:
    """Count the pixels with none of their eight neighbors: the loose pixel."""
    return sum(1 for cell in cells if not any(near in cells for near in _neighbors(cell)))


def component_labels(cells: Cells) -> dict[Cell, int]:
    """Number each piece, joined by any of the eight neighbors, from the top-left one."""
    labels: dict[Cell, int] = {}
    # Counted as they start: recounting the labels for each piece was quadratic (audit B4).
    pieces = itertools.count()
    for start in sorted(cells, key=lambda cell: (cell[1], cell[0])):
        if start in labels:
            continue
        piece = next(pieces)
        labels[start] = piece
        frontier = [start]
        while frontier:
            near = [cell for cell in _neighbors(frontier.pop()) if cell in cells]
            fresh = [cell for cell in near if cell not in labels]
            labels.update(dict.fromkeys(fresh, piece))
            frontier.extend(fresh)
    return labels


def components(cells: Cells) -> int:
    """Count the pieces, joined by any of the eight neighbors: a broken tip adds one."""
    return len(set(component_labels(cells).values()))


def _is_l_corner(cell: Cell, cells: Cells) -> bool:
    x, y = cell
    return any(
        (x + dx, y) in cells and (x, y + dy) in cells and (x + dx, y + dy) not in cells
        for dx, dy in itertools.product((-1, 1), repeat=2)
    )


def l_corners(cells: Cells) -> int:
    """Count the L corners: the cells that make a one-pixel line look doubled.

    An L corner has a side neighbor and an up-or-down neighbor but not the diagonal between
    them. Meant for one-pixel lines; on a fill it also counts concave corners.
    """
    return sum(1 for cell in cells if _is_l_corner(cell, cells))


def uneven_steps(cells: Cells) -> int:
    """Count the inner steps of a straight one-pixel line that break its rhythm.

    A line wider than tall is read row by row, a steeper one column by column; each row (or
    column) is one step. The first and last steps may be cut short; every other step should
    have the most common length (1:1, 1:2, 1:3...). Meant for straight lines.
    """
    if not cells:
        return 0
    xs, ys = [x for x, _ in cells], [y for _, y in cells]
    wide = max(xs) - min(xs) >= max(ys) - min(ys)
    per_line = Counter(ys if wide else xs)
    inner = [per_line[line] for line in sorted(per_line)][1:-1]
    if not inner:
        return 0
    lengths = Counter(inner)
    rhythm = min(lengths, key=lambda length: (-lengths[length], length))
    return sum(1 for length in inner if length != rhythm)


def _covered_by_blocks(cells: Cells, side: int) -> set[Cell]:
    covered: set[Cell] = set()
    for x, y in cells:
        block = [(x + dx, y + dy) for dx, dy in itertools.product(range(side), repeat=2)]
        if all(cell in cells for cell in block):
            covered.update(block)
    return covered


def _turns_back(before: Run, middle: Run, after: Run) -> bool:
    """The line comes into ``middle`` and leaves it on the same side."""
    past_end = before[0] > middle[1] and after[0] > middle[1]
    past_start = before[1] < middle[0] and after[1] < middle[0]
    return past_end or past_start


def _bumps(chain: list[Run]) -> int:
    """Count the a, b, a triples: a width that changes and comes right back.

    A turn with no other beside it is the tip of a curve, not a swing (02/11): the midpoint
    ellipse and Zingl's draw a one-pixel tip between steps of 2, which read 2, 1, 2 through it.
    A turn next to another is a sawtooth, and counts (audit, 04/11).
    """
    middles = range(1, len(chain) - 1)
    turns = {i for i in middles if _turns_back(chain[i - 1], chain[i], chain[i + 1])}
    lengths = [last - first + 1 for first, last in chain]
    swings = [i for i in middles if lengths[i - 1] == lengths[i + 1] != lengths[i]]
    return sum(1 for i in swings if i not in turns or {i - 1, i + 1} & turns)


def thickness_defects(cells: Cells, width: int) -> int:
    """Count where a stroke of ``width`` thins or swells.

    Too thin: a cell whose runs across the stroke (its row and column runs no longer than
    ``width + 1``) are all shorter than ``width``. A steep stroke staggered row by row keeps
    its width; a flat stroke with a one-pixel column does not. Too thick: a cell inside a
    block ``width + 1`` pixels on each side, the blob at a joint.
    """
    if width < 1:
        message = f"width={width!r}, expected an integer >= 1"
        raise SettingError(message)
    # A numpy width would wrap around at width + 1 and sum numpy booleans (audit A5, A8).
    size = operator.index(width)
    rows, columns = run_lengths(cells, by_rows=True), run_lengths(cells, by_rows=False)
    thin = 0
    for cell in cells:
        across = [n for n in (rows[cell], columns[cell]) if n <= size + 1]
        thin += bool(across) and max(across) < size
    return thin + len(_covered_by_blocks(cells, size + 1))


def wobble(cells: Cells, width: int) -> int:
    """Count where a stroke's width swings back and forth: a, b, a along the stroke.

    The width is read across the stroke, on the row and column runs no longer than
    ``width + 1``, followed from line to line. A width that changes and stays, as a curve
    turns, does not count; one that flips 3, 2, 3 is the stroke that swells and thins.
    """
    if width < 1:
        message = f"width={width!r}, expected an integer >= 1"
        raise SettingError(message)
    # A numpy width would wrap around at width + 1 (audit N1); index, not int: 2.5 is no width.
    size = operator.index(width)
    total = 0
    for by_rows in (True, False):
        for chain in chains(across_runs(cells, by_rows=by_rows, longest=size + 1)):
            total += _bumps([run for _, run in chain])
    return total


def _swells(widths: list[int], longest: int) -> list[tuple[int, int]]:
    """Where the widths go a, b, ..., b, a with b over a for 2 to ``longest`` lines.

    Each one is told by where its two a lie: the line right before it and the one right after.
    """
    found: list[tuple[int, int]] = []
    start = 0
    for end in range(1, len(widths)):
        if widths[end] == widths[start]:
            continue
        back = start > 0 and widths[start - 1] == widths[end] < widths[start]
        if back and _SWELL_FROM <= end - start <= longest:
            found.append((start - 1, end))
        start = end
    return found


def _runs_along(placed: Placed, other: dict[Cell, int], longest: int, *, by_rows: bool) -> bool:
    """The stroke runs along the reading here: each cell's run the other way is past ``longest``."""
    line, (first, last) = placed
    cells = [(spot, line) if by_rows else (line, spot) for spot in range(first, last + 1)]
    return all(other[cell] > longest for cell in cells)


def _edge_bumps_on(cells: Cells, width: int, *, by_rows: bool) -> int:
    # Near the diagonal both readings are short, and the rhythm of the stairs reads as a width
    # that comes and goes: a swell counts only between runs that lie across the stroke (ADR-0010).
    other = run_lengths(cells, by_rows=not by_rows)
    count = 0
    for chain in chains(across_runs(cells, by_rows=by_rows, longest=width + 1)):
        widths = [last - first + 1 for _, (first, last) in chain]
        for before, after in _swells(widths, width):
            flanks = (chain[before], chain[after])
            count += all(_runs_along(run, other, width + 1, by_rows=by_rows) for run in flanks)
    return count


def edge_bumps(cells: Cells, width: int) -> int:
    """Count where an edge of a wide stroke steps out and comes back: a swell 2 to ``width`` long.

    Where a stroke runs flat, both its edges step in the same column. A width that grows and is
    back where it was after 2 to ``width`` columns is one edge that went out and came back, or
    stepped before the other: ink the stroke keeps its width without. A steep stroke is read the
    same by rows. One line of it is a ``wobble``, and ``width + 1`` the block that
    ``thickness_defects`` counts. Not read near the diagonal, where no run lies across the
    stroke (ADR-0010). A width under 2 is refused: one pixel has no room for it.

    It reads the ink: two stretches of a stroke closer than ``width`` to each other merge, and
    a swell of their union counts like any other.

    >>> from sara_draw.grid.rows import from_rows
    >>> early_step = from_rows(["#######...", "##########", ".....#####"], {"#": (0, 0, 0, 255)})
    >>> edge_bumps(cells_of(early_step), 2)
    1
    """
    given = cast("object", width)  # motivo: untyped callers pass a float
    if not isinstance(given, Integral) or given < _SWELL_FROM:
        # Under 2 a swell has no length to last, and 0 for every drawing would read as clean.
        # True and False are integers under 2, so they are refused here too. Integral and not
        # int: a numpy integer is a width, as wobble and thickness_defects take it (review R1).
        message = f"width={width!r}, expected an integer >= {_SWELL_FROM}"
        raise SettingError(message)
    # A numpy width would wrap around at width + 1 (audit A5): the reading takes a Python int.
    size = int(given)
    return _edge_bumps_on(cells, size, by_rows=True) + _edge_bumps_on(cells, size, by_rows=False)


def _mirror_offset(axis: float, name: str) -> int:
    """Pixel ``p`` mirrors to ``offset - p`` across ``axis``.

    Its center p + 0.5 lands on 2 * axis - p - 0.5.
    """
    doubled = axis * 2
    if doubled != int(doubled):
        message = f"{name}={axis!r}, expected a whole or half number (a pixel edge or center)"
        raise SettingError(message)
    return int(doubled) - 1


def asymmetric_cells(
    cells: Cells, *, mirror_x: float | None = None, mirror_y: float | None = None
) -> int:
    """Count the cells whose mirror image is missing.

    The mirrors are a vertical line ``x = mirror_x`` and a horizontal line ``y = mirror_y``;
    each axis adds its own count.
    """
    count = 0
    if mirror_x is not None:
        offset = _mirror_offset(mirror_x, "mirror_x")
        count += sum(1 for x, y in cells if (offset - x, y) not in cells)
    if mirror_y is not None:
        offset = _mirror_offset(mirror_y, "mirror_y")
        count += sum(1 for x, y in cells if (x, offset - y) not in cells)
    return count


def _lines_of_runs(cells: Cells, *, by_rows: bool) -> dict[int, list[Run]]:
    per_line: dict[int, list[int]] = {}
    for x, y in cells:
        line, position = (y, x) if by_rows else (x, y)
        per_line.setdefault(line, []).append(position)
    return {line: runs_of(positions) for line, positions in per_line.items()}


def _continues(first: Run, second: Run) -> bool:
    """``second``, on the next line, starts where ``first`` ends, corner to corner: a curve."""
    return second[0] == first[1] + 1 or second[1] == first[0] - 1


def _reach(run: Run, line: int, runs: dict[int, list[Run]]) -> float:
    """The length of a step; half of it on top of a round shape, shared by both sides."""
    near = {
        side: [other for other in runs.get(line + side, []) if _continues(run, other)]
        for side in (-1, 1)
    }
    length = run[1] - run[0] + 1
    shared = any(len(near[side]) > 1 and not near[-side] for side in (-1, 1))
    return length / 2 if shared else length


def _abrupt_on(cells: Cells, *, by_rows: bool) -> int:
    runs = _lines_of_runs(cells, by_rows=by_rows)
    count = 0
    for line, here in runs.items():
        for run, below in itertools.product(here, runs.get(line + 1, [])):
            if not _continues(run, below):
                continue
            longer, shorter = sorted((_reach(run, line, runs), _reach(below, line + 1, runs)))[::-1]
            count += longer > 2 * shorter and longer >= _ABRUPT_FROM
    return count


def abrupt_steps(cells: Cells) -> int:
    """Count where a curve's step is more than twice the next: the octagon look.

    A step is a run along a row (or a column); the next one starts corner to corner from it.
    The top of a round shape, shared by its two sides, counts half its length. A corner, where
    the next run starts right under the end of the step, and a straight line, whose steps
    differ by one at most, never count. Meant for round shapes: a long straight side that
    meets a small rounded corner counts too.

    >>> from sara_draw.grid.rows import from_rows
    >>> flat_then_steep = from_rows(["#########...", ".........##."], {"#": (0, 0, 0, 255)})
    >>> abrupt_steps(cells_of(flat_then_steep))
    1
    """
    return _abrupt_on(cells, by_rows=True) + _abrupt_on(cells, by_rows=False)


def stray_cells(cells: Cells, line: tuple[Point, ...]) -> int:
    """Count the cells whose center is over 1.5 pixels from ``line``, the path they should follow.

    The other detectors read the cells alone, so a line in the wrong place passes them all: it
    comes out clean, with no L and even steps (audit, 04/11). Not every clean line counts 0
    here. Keeping a circle's steps in order moves it off its path, more the wider it is and by
    where its center falls: 0.49 at radius 20; at radius 100, 1.375 with the center on a pixel
    corner and 1.72 a quarter pixel off; past 1.5 for some radii from 69 on, and on a corner from
    79 on. The bench counts it at radii 16 and 100 only, centered on a corner: 0 (``PLANO.md``).

    >>> from sara_draw.grid.rows import from_rows
    >>> below = cells_of(from_rows(["...", "...", "###"], {"#": (0, 0, 0, 255)}))
    >>> stray_cells(below, ((0.0, 0.5), (3.0, 0.5)))
    3
    """
    if not line:
        message = f"line={line!r}, expected at least one point"
        raise SettingError(message)
    return sum(1 for x, y in cells if distance_to_line((x + 0.5, y + 0.5), line) > _STRAY_FROM)
