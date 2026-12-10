# SPDX-License-Identifier: GPL-3.0-only
"""Lint a picture against the pixel artist's rules, whoever drew it: by hand, by an AI, or here.

Every check is a count, 0 on clean pixel art but for the known exceptions of the line checks
(below), so ``sara-draw lint`` can fail a build:

- half alpha: pixels neither transparent nor opaque (pixel art has no half tones);
- loose pixels: opaque pixels with none of their eight neighbors opaque;
- near colors: opaque colors at most ``near`` apart on every channel (one of them is a slip);

and, given the color of a line (the outline, say) and its width, the line checks of
``sara_draw.pixel.defects``: wobble, thickness and extra pieces, with L corners when the line is
one pixel wide and edge bumps when it is wider. Those read the ink of the line color: where the
line passes closer to itself than it is wide, the two stretches count as one piece. Edge bumps
then counts where that piece swells and comes back, and a mark one pixel out on the side of a
stem, 2 to ``width`` pixels tall (the flag of a "1"), counts 1 even in clean art. Wobble also
counts on some clean straight lines 2 pixels wide or more, and thickness on a narrow ellipse
(``sara_draw.pixel.defects`` says where).

    >>> from sara_draw.grid.rows import from_rows
    >>> legend = {"k": (30, 20, 40, 255), "s": (230, 180, 140, 255)}
    >>> sprite = from_rows([".kk.", "kssk", ".kk."], legend)
    >>> [finding.count for finding in lint(sprite)]
    [0, 0, 0]
"""

from __future__ import annotations

from dataclasses import dataclass
from numbers import Integral
from typing import TYPE_CHECKING, cast

from sara_draw.errors import ColorError, SettingError
from sara_draw.grid.palette import collect, near_pairs, to_hex
from sara_draw.pixel.defects import (
    cells_of,
    components,
    edge_bumps,
    l_corners,
    orphans,
    thickness_defects,
    wobble,
)

if TYPE_CHECKING:
    from sara_draw.grid.canvas import Canvas, Color

_OPAQUE = 255


@dataclass(frozen=True, slots=True)
class Finding:
    """One check: its name, how many times it failed (0 is clean), and which, when it says."""

    check: str
    count: int
    detail: str


def _half_alpha(canvas: Canvas) -> Finding:
    count = sum(use.pixels for use in collect({"picture": canvas}) if 0 < use.color[3] < _OPAQUE)
    return Finding("half alpha", count, "")


def _loose(canvas: Canvas) -> Finding:
    opaque = frozenset(
        cell for cell in cells_of(canvas) if (canvas.color_at(*cell) or (0, 0, 0, 0))[3] == _OPAQUE
    )
    return Finding("loose pixels", orphans(opaque), "")


def _near(canvas: Canvas, tolerance: int) -> Finding:
    colors = [use.color for use in collect({"picture": canvas}) if use.color[3] == _OPAQUE]
    pairs = near_pairs(colors, tolerance)
    detail = ", ".join(f"{to_hex(first)} {to_hex(second)}" for first, second in pairs)
    return Finding("near colors", len(pairs), detail)


def _check_width(width: int) -> None:
    """Refuse a line width that is not a whole number of pixels, 1 or more."""
    given = cast("object", width)  # motivo: untyped callers pass a float or a bool
    # True is an integer to Python and would lint as a line one pixel wide; 1.5 would reach
    # edge_bumps, which names 2 where a line here can be 1 (audit A3).
    if isinstance(given, bool) or not isinstance(given, Integral) or given < 1:
        message = f"width={width!r}, expected an integer >= 1"
        raise SettingError(message)


def _line(canvas: Canvas, color: Color, width: int) -> list[Finding]:
    cells = cells_of(canvas, color)
    if not cells:
        # A typo in the line color would zero every line check and pass as clean (audit A4).
        message = f"line color {to_hex(color)} is not in the picture, expected one of its colors"
        raise ColorError(message)
    # The L corner is what doubles a one-pixel line; a clean wider stroke has them too. Its spare
    # ink is the edge bump, which a one-pixel line has no room for (ADR-0010).
    edges = (
        Finding("edge bumps", edge_bumps(cells, width), "")
        if width > 1
        else Finding("L corners", l_corners(cells), "")
    )
    return [
        edges,
        Finding("wobble", wobble(cells, width), ""),
        Finding("thickness", thickness_defects(cells, width), ""),
        Finding("extra pieces", max(0, components(cells) - 1), ""),
    ]


def lint(
    canvas: Canvas, *, line: Color | None = None, width: int = 1, near: int = 10
) -> list[Finding]:
    """Check ``canvas``; ``line`` and ``width`` add the checks of a line of that color."""
    # Checked with or without a line: a bad width passing clean would hide the typo (review).
    _check_width(width)
    findings = [_half_alpha(canvas), _loose(canvas), _near(canvas, near)]
    if line is not None:
        findings.extend(_line(canvas, line, width))
    return findings
