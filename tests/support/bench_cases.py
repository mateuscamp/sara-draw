# SPDX-License-Identifier: GPL-3.0-only
"""The fixed bench: shapes judged by the craft rules, measured by ``sara_draw.pixel.defects``.

Every metric is 0 on clean pixel art. ``measure()`` gives the score that
``tests/bench/score.json`` records; a later phase that improves the rasterizer lowers it.
The shapes are drawn with today's public API, so the bench measures what a user gets.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import TYPE_CHECKING

from sara_draw.geometry.path import Path, Point, ellipse, polygon, rect
from sara_draw.geometry.transform import Transform
from sara_draw.grid.canvas import Canvas, Color
from sara_draw.pixel.defects import (
    Cells,
    abrupt_steps,
    asymmetric_cells,
    cells_of,
    components,
    edge_bumps,
    l_corners,
    orphans,
    stray_cells,
    thickness_defects,
    uneven_steps,
    wobble,
)
from sara_draw.pixel.fill import FillRule, fill
from sara_draw.pixel.stroke import stroke

if TYPE_CHECKING:
    from collections.abc import Callable

INK: Color = (20, 20, 20, 255)
Score = dict[str, int]


def filled(size: tuple[int, int], path: Path, rule: FillRule = "nonzero") -> Cells:
    canvas = Canvas(*size)
    fill(canvas, path, INK, rule)
    return cells_of(canvas)


def stroked(size: tuple[int, int], path: Path, width: int) -> Cells:
    canvas = Canvas(*size)
    stroke(canvas, path, INK, width)
    return cells_of(canvas)


def star(cx: float, cy: float, radius: float) -> Path:
    """Five tips in one stroke: "evenodd" leaves the middle pentagon hollow."""
    tips = [math.radians(-90 + tip * 144) for tip in range(5)]
    return polygon([(cx + radius * math.cos(a), cy + radius * math.sin(a)) for a in tips])


def heart() -> Path:
    """Four cubics, mirror images around x = 16."""
    return (
        Path()
        .move_to(16, 10)
        .cubic_to(14, 5, 5, 4, 4, 12)
        .cubic_to(4, 19, 12, 24, 16, 28)
        .cubic_to(20, 24, 28, 19, 28, 12)
        .cubic_to(27, 4, 18, 5, 16, 10)
        .close()
    )


def wave() -> Path:
    """Two periods of a quadratic wave."""
    return (
        Path()
        .move_to(3, 16)
        .quad_to(9, 6, 15, 16)
        .quad_to(21, 26, 27, 16)
        .quad_to(33, 6, 39, 16)
        .quad_to(45, 26, 51, 16)
    )


def s_curve(wide: int, tall: int, lean: float, back: float) -> Path:
    """A cubic with one inflection: its controls lie ``lean`` and ``back`` chords to each side.

    Unequal, as a mirror-even S hides from the sorting of steps: both its ends weigh the same.
    """
    (x0, y0), (x3, y3) = (4.0, 4.0), (4.0 + wide, 4.0 + tall)
    along = (wide / 3, tall / 3)
    first = (x0 + along[0] - tall * lean, y0 + along[1] + wide * lean)
    second = (x3 - along[0] + tall * back, y3 - along[1] - wide * back)
    return Path().move_to(x0, y0).cubic_to(*first, *second, x3, y3)


def rounded_circle() -> Path:
    """A circle with a point per pixel and one decimal: the noise exceeds the turn at each point."""
    count = 251
    angles = [index / count * math.tau for index in range(count)]
    return polygon(
        [(round(45.3 + 40 * math.cos(a), 1), round(45.3 + 40 * math.sin(a), 1)) for a in angles]
    )


def dented_circle(start: int) -> Path:
    """A round shape with five dents and a point per pixel, whose contour begins at ``start``."""
    count = 188
    angles = [index / count * math.tau for index in range(count)]
    radii = [30 * (1 + 0.3 * math.sin(5 * angle + 0.55)) for angle in angles]
    points = [
        (45 + radius * math.cos(angle), 45 + radius * math.sin(angle))
        for radius, angle in zip(radii, angles, strict=True)
    ]
    return polygon(points[start:] + points[:start])


def flower(petals: int, radius: float, depth: float, center: float, turn: float) -> Path:
    """A closed curve whose radius swells and shrinks by ``depth`` once per petal.

    One cubic from each crossing of ``radius`` to the next, tangent to the curve there; each
    petal bends both ways.
    """
    step = math.pi / petals

    def at(angle: float) -> tuple[Point, Point]:
        reach = radius * (1 + depth * math.sin(petals * angle))
        growth = radius * depth * petals * math.cos(petals * angle)
        cos, sin = math.cos(angle + turn), math.sin(angle + turn)
        point = (center + reach * cos, center + reach * sin)
        return point, (growth * cos - reach * sin, growth * sin + reach * cos)

    path = Path().move_to(*at(0)[0])
    for index in range(2 * petals):
        (start, ahead), (end, behind) = at(index * step), at((index + 1) * step)
        first = (start[0] + ahead[0] * step / 3, start[1] + ahead[1] * step / 3)
        second = (end[0] - behind[0] * step / 3, end[1] - behind[1] * step / 3)
        path = path.cubic_to(*first, *second, *end)
    return path.close()


def traced(path: Path) -> tuple[Point, ...]:
    """The points a one-pixel ``path`` follows, all the way round if it closes."""
    contour = path.contours()[0]
    return (*contour.points, contour.points[0]) if contour.closed else contour.points


def shape_score(cells: Cells) -> Score:
    return {"extra_components": max(0, components(cells) - 1), "orphans": orphans(cells)}


def line_score(cells: Cells, width: int) -> Score:
    return {
        **shape_score(cells),
        "thickness": thickness_defects(cells, width),
        "wobble": wobble(cells, width),
    }


def curve_score(cells: Cells, path: Path) -> Score:
    return {**line_score(cells, 1), "stray_cells": stray_cells(cells, traced(path))}


def total(scores: list[Score]) -> Score:
    summed: Counter[str] = Counter()
    for score in scores:
        summed.update(score)
    return {metric: summed[metric] for metric in sorted(summed)}


def star_evenodd() -> Score:
    return shape_score(filled((32, 32), star(16, 16, 14), "evenodd"))


def star_nonzero() -> Score:
    cells = filled((32, 32), star(16, 16, 14))
    return {**shape_score(cells), "asymmetry": asymmetric_cells(cells, mirror_x=16)}


def heart_fill() -> Score:
    cells = filled((32, 32), heart())
    return {**shape_score(cells), "asymmetry": asymmetric_cells(cells, mirror_x=16)}


def circle_fill(radius: int) -> Score:
    center = radius + 2
    cells = filled((2 * center, 2 * center), ellipse(center, center, radius))
    asymmetry = asymmetric_cells(cells, mirror_x=center, mirror_y=center)
    return {**shape_score(cells), "asymmetry": asymmetry}


def circle_stroke(radius: int, *, far: bool) -> Score:
    """``far`` measures stray cells too: they cost the most, and a wider circle strays more."""
    center = radius + 3
    circle = ellipse(center, center, radius)
    cells = stroked((2 * center, 2 * center), circle, 1)
    asymmetry = asymmetric_cells(cells, mirror_x=center, mirror_y=center)
    corners = {"l_corners": l_corners(cells), "abrupt_steps": abrupt_steps(cells)}
    score = curve_score(cells, circle) if far else line_score(cells, 1)
    return {**score, "asymmetry": asymmetry, **corners}


def straight_line(run: int, *, steep: bool) -> Score:
    """A 1:run line through pixel centers, wide or (``steep``) tall."""
    start, end = (1.5, 1.5), (1.5 + 4 * run, 5.5)
    size = (4 * run + 3, 7)
    if steep:
        (start, end), size = ((1.5, 1.5), (5.5, 1.5 + 4 * run)), (7, 4 * run + 3)
    cells = stroked(size, Path().move_to(*start).line_to(*end), 1)
    steps = {"l_corners": l_corners(cells), "uneven_steps": uneven_steps(cells)}
    return {**line_score(cells, 1), **steps}


def diamond_stroke() -> Score:
    turned = Transform.rotate(45).then(Transform.translate(16, 16))
    cells = stroked((32, 32), rect(-8, -8, 16, 16).transformed(turned), 1)
    asymmetry = asymmetric_cells(cells, mirror_x=16, mirror_y=16)
    return {**line_score(cells, 1), "asymmetry": asymmetry, "l_corners": l_corners(cells)}


def wide_stroke(size: tuple[int, int], path: Path, width: int) -> Score:
    """A stroke 2 pixels wide or more: the line score, and the bumps of its edges (ADR-0010)."""
    cells = stroked(size, path, width)
    return {**line_score(cells, width), "edge_bumps": edge_bumps(cells, width)}


def clean_strokes_3px() -> Score:
    """A ring and four lines near the diagonal, 3 pixels wide, with no defect to count.

    Near the diagonal the width read across comes and goes with the stairs: these lines count
    edge bumps if a swell no longer needs any flank to run along the reading. A swell that needs
    only one of the two still measures 0 here; the unit tests of ``edge_bumps`` catch that one.
    """
    ends = ((16, 19), (19, 16), (17, 20), (20, 17))
    lines = [
        wide_stroke((dx + 8, dy + 8), Path().move_to(3.5, 3.5).line_to(3.5 + dx, 3.5 + dy), 3)
        for dx, dy in ends
    ]
    return total([wide_stroke((28, 28), ellipse(14, 14, 10), 3), *lines])


def open_curve(path: Path, size: tuple[int, int] = (70, 70)) -> Score:
    cells = stroked(size, path, 1)
    corners = {"l_corners": l_corners(cells), "abrupt_steps": abrupt_steps(cells)}
    return {**curve_score(cells, path), **corners}


CASES: dict[str, Callable[[], Score]] = {
    "star_fill_evenodd": star_evenodd,
    "star_fill_nonzero": star_nonzero,
    "heart_fill": heart_fill,
    "circle_fill_r2_to_r16": lambda: total([circle_fill(r) for r in range(2, 17)]),
    "circle_stroke_1px_r3_to_r16": lambda: total(
        [circle_stroke(r, far=r == 16) for r in range(3, 17)]
    ),
    "circle_stroke_1px_r20_to_r100": lambda: total(
        [circle_stroke(r, far=r == 100) for r in range(20, 101, 10)]
    ),
    "lines_1px_1to1_to_1to6": lambda: total(
        [straight_line(run, steep=steep) for run in range(1, 7) for steep in (False, True)]
    ),
    "diamond_stroke_1px": diamond_stroke,
    "wave_stroke_2px": lambda: wide_stroke((54, 32), wave(), 2),
    "ring_and_slanted_lines_3px": clean_strokes_3px,
    "wave_1px": lambda: open_curve(wave()),
    "rounded_circle_1px": lambda: open_curve(rounded_circle(), (92, 92)),
    "dented_circle_1px_from_the_middle_of_a_curve": lambda: open_curve(dented_circle(15), (92, 92)),
    "s_curves_1px": lambda: total(
        [
            open_curve(s_curve(wide, tall, lean, back))
            for wide, tall in ((48, 32), (32, 48), (48, 48))
            for lean, back in ((0.5, 0.2), (0.35, 0.15), (0.5, 0.35))
        ]
    ),
}


def measure() -> dict[str, Score]:
    """The score of every case, by case name."""
    return {name: case() for name, case in CASES.items()}


def _verdict(before: int | None, after: int | None) -> str:
    if before is None:
        return "new"
    if after is None:
        return "gone"
    return "worse" if after > before else "better"


def differences(recorded: dict[str, Score], measured: dict[str, Score]) -> list[str]:
    """One line per metric that changed, saying if it got worse or better."""
    lines: list[str] = []
    for case in sorted(recorded.keys() | measured.keys()):
        old, new = recorded.get(case, {}), measured.get(case, {})
        for metric in sorted(old.keys() | new.keys()):
            before, after = old.get(metric), new.get(metric)
            if before != after:
                lines.append(f"{case}.{metric}: {before} -> {after} ({_verdict(before, after)})")
    return lines


def worse(recorded: dict[str, Score], measured: dict[str, Score]) -> list[str]:
    """The changes the ratchet refuses: a metric that went up, or one that disappeared.

    A metric or case that disappears would stop guarding what it measured (audit A3); taking
    one out of the bench is a decision for an ADR, not a side effect.
    """
    refused = ("(worse)", "(gone)")
    return [line for line in differences(recorded, measured) if line.endswith(refused)]
