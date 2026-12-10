# SPDX-License-Identifier: GPL-3.0-only
import math
import time
from collections.abc import Callable

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from bench_cases import dented_circle, flower, rounded_circle, s_curve, traced
from sara_draw.errors import ColorError
from sara_draw.geometry.midline import distance_to_line
from sara_draw.geometry.path import Contour, Path, Point, ellipse, polygon, rect
from sara_draw.geometry.transform import Transform
from sara_draw.grid.canvas import Canvas, Color
from sara_draw.grid.rows import to_rows
from sara_draw.pixel.defects import (
    Cells,
    abrupt_steps,
    asymmetric_cells,
    components,
    l_corners,
    orphans,
    stray_cells,
    wobble,
)
from sara_draw.pixel.line import Cell, contour_line, line, line_cells

INK: Color = (20, 20, 20, 255)
LEGEND = {"#": INK}


def drawn(path: Path, size: tuple[int, int]) -> list[str]:
    canvas = Canvas(*size)
    line(canvas, path, INK)
    return to_rows(canvas, LEGEND)


def test_line_through_pixel_centers_paints_those_pixels() -> None:
    expected = ["......", "#####.", "......"]
    assert drawn(Path().move_to(0.5, 1.5).line_to(4.5, 1.5), (6, 3)) == expected


def test_diagonal_steps_corner_to_corner_without_l() -> None:
    expected = ["#...", ".#..", "..#.", "...#"]
    assert drawn(Path().move_to(0.5, 0.5).line_to(3.5, 3.5), (4, 4)) == expected


ONE_TO_TWO = ["##.......", "..##.....", "....##...", "......##.", "........#"]


def test_one_to_two_line_keeps_steps_of_two_and_puts_the_odd_one_at_the_end() -> None:
    assert drawn(Path().move_to(0.5, 0.5).line_to(8.5, 4.5), (9, 5)) == ONE_TO_TWO


def test_steep_line_is_the_transpose_of_its_wide_twin() -> None:
    transposed = ["".join(column) for column in zip(*ONE_TO_TWO, strict=True)]
    assert drawn(Path().move_to(0.5, 0.5).line_to(4.5, 8.5), (5, 9)) == transposed


def test_line_runs_the_same_backwards() -> None:
    assert drawn(Path().move_to(8.5, 4.5).line_to(0.5, 0.5), (9, 5)) == ONE_TO_TWO


def test_square_keeps_its_corners() -> None:
    expected = ["####", "#..#", "#..#", "####"]
    assert drawn(rect(0.5, 0.5, 3, 3), (4, 4)) == expected


def test_circle_is_one_clean_symmetric_ring() -> None:
    cells = frozenset(line_cells(ellipse(8, 8, 5)))
    assert (components(cells), orphans(cells), l_corners(cells)) == (1, 0, 0)
    assert asymmetric_cells(cells, mirror_x=8, mirror_y=8) == 0


def test_turned_square_has_no_l_corner() -> None:
    turned = Transform.rotate(45).then(Transform.translate(16, 16))
    cells = frozenset(line_cells(rect(-8, -8, 16, 16).transformed(turned)))
    assert (components(cells), l_corners(cells)) == (1, 0)
    assert asymmetric_cells(cells, mirror_x=16, mirror_y=16) == 0


def test_open_line_ending_on_a_pixel_edge_keeps_only_its_own_pixels() -> None:
    expected = ["......", "####..", "......"]
    assert drawn(Path().move_to(0, 1.5).line_to(4, 1.5), (6, 3)) == expected


@pytest.mark.parametrize("radius", range(3, 17))
def test_circles_of_every_small_radius_are_mirror_images_without_l(radius: int) -> None:
    center = radius + 3
    cells = frozenset(line_cells(ellipse(center, center, radius)))
    assert asymmetric_cells(cells, mirror_x=center, mirror_y=center) == 0
    assert l_corners(cells) == 0
    assert wobble(cells, 1) == 0


def test_curve_that_only_touches_a_pixel_edge_stays_on_its_own_side() -> None:
    dip = Path().move_to(0.5, 1).line_to(4, 3).line_to(7.5, 1)
    assert max(y for _, y in line_cells(dip)) == 2


def test_a_large_ellipse_settles_its_steps_quickly() -> None:
    # Regression (audit G1, 01/11): this ellipse's steps swapped back and forth until the
    # n**2 pass ceiling, 2.3 s here and minutes for a circle of radius 220.
    start = time.perf_counter()
    cells = frozenset(line_cells(ellipse(62, 63, 59, 60)))
    elapsed = time.perf_counter() - start
    assert elapsed < 0.5
    assert l_corners(cells) == 0


def test_a_repeated_vertex_draws_the_same_line_as_a_single_one() -> None:
    # Regression (audit M1, 01/11): the repeated point had no tangent and added two pixels.
    single = Path().move_to(0.5, 0.5).line_to(4.5, 0.5).line_to(4.5, 4.5)
    repeated = Path().move_to(0.5, 0.5).line_to(4.5, 0.5).line_to(4.5, 0.5).line_to(4.5, 4.5)
    assert line_cells(repeated) == line_cells(single)


def test_a_zero_length_line_paints_one_pixel() -> None:
    assert len(line_cells(Path().move_to(4, 4).line_to(4, 4))) == 1


def test_line_refuses_a_half_transparent_color() -> None:
    with pytest.raises(ColorError, match="alpha"):
        line(Canvas(8, 8), Path().move_to(0.5, 0.5).line_to(6.5, 0.5), (20, 20, 20, 128))


@pytest.mark.parametrize("rx", [1.0, 1.5, 2.0, 2.5])
def test_narrow_ellipses_end_in_a_clean_tip(rx: float) -> None:
    # Regression (audit M2, 01/11): the two-pixel tip lost only one of its halves, which left
    # an L and a lopsided tip in 76 of 2,418 ellipses of a sweep.
    for ry in [step / 2 for step in range(2, 41)]:
        cells = frozenset(line_cells(ellipse(40, 40, rx, ry)))
        assert l_corners(cells) == 0, f"ellipse(40, 40, {rx}, {ry})"


def test_a_narrow_ellipse_tip_stays_mirrored() -> None:
    cells = frozenset(line_cells(ellipse(40, 40, 2, 8.5)))
    assert asymmetric_cells(cells, mirror_x=40, mirror_y=40) == 0


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (rect(0, 4, 8, 0), {(x, 4) for x in range(8)}),
        (polygon([(0, 4), (4, 4), (8, 4)]), {(x, 4) for x in range(8)}),
        (ellipse(8, 8, 6, 0), {(x, 8) for x in range(2, 14)}),
        (Path().move_to(4, 4).close(), {(4, 4)}),
        (ellipse(4, 4, 0), {(4, 4)}),
    ],
    ids=["flat_rect", "flat_polygon", "flat_ellipse", "closed_point", "zero_circle"],
)
def test_a_flat_shape_on_a_pixel_edge_is_one_pixel_thick(
    path: Path, expected: set[tuple[int, int]]
) -> None:
    # Regression (audit B5, 02/11): a closed contour of zero area runs both ways over the same
    # pixels, and each way took its own side of the edge: two rows, or a 2x2 block for a point.
    # Like the fill's half-open rows, it takes the pixel past the edge.
    assert line_cells(path) == expected


@pytest.mark.parametrize(
    ("rx", "ry"),
    [
        (2.5, 13.5),
        (3.5, 21.5),
        (4.0, 25.5),
        (4.5, 25.5),
        (6.0, 30.0),
        (12.0, 29.5),
        (15.5, 6.5),
        (18.0, 4.5),
        (25.0, 7.5),
        (27.0, 5.0),
        (28.5, 6.5),
    ],
)
def test_ellipses_are_mirror_images(rx: float, ry: float) -> None:
    # Regression (audit M2's rest, 02/11): 184 of 3,481 ellipses of a sweep came out lopsided.
    # A segment's middle tie was decided from its smaller cell, which mirror images have at
    # opposite ends.
    cells = frozenset(line_cells(ellipse(40, 40, rx, ry)))
    assert asymmetric_cells(cells, mirror_x=40, mirror_y=40) == 0


@pytest.mark.parametrize(("radius", "center"), [(186, 189), (200, 203.5), (214, 217.5)])
def test_large_circles_are_mirror_images(radius: int, center: float) -> None:
    # Regression (02/11): from radius about 180, 28 circles of a sweep came out lopsided, by the
    # same middle tie as the ellipses.
    cells = frozenset(line_cells(ellipse(center, center, radius)))
    assert asymmetric_cells(cells, mirror_x=center, mirror_y=center) == 0


@pytest.mark.parametrize("radius", range(17, 61))
def test_larger_circles_have_steps_that_only_grow_or_shrink(radius: int) -> None:
    # Regression (02/11): from radius 19, most circles had a step out of its run, as in
    # 2, 2, 1, 1, 2, 1, 1, which the wobble detector counts.
    for center in (radius + 3, radius + 3.5):
        cells = frozenset(line_cells(ellipse(center, center, radius)))
        assert wobble(cells, 1) == 0, f"center {center}"


@pytest.mark.parametrize("radius", [8, 12, 20, 40, 60, 100])
def test_circles_have_no_abrupt_step(radius: int) -> None:
    # Regression (02/11): a large circle read as an octagon, a flat top of 9 and then 3 at once
    # at radius 40. The top now passes cells to the runs after it while one is over twice the
    # other.
    for center in (radius + 3, radius + 3.5):
        cells = frozenset(line_cells(ellipse(center, center, radius)))
        assert abrupt_steps(cells) == 0, f"center {center}"


_ON_CANVAS = st.floats(0.3, 30)


def _on_an_edge(value: float) -> bool:
    """Within the rounding that treats a point as lying on a pixel edge (``_SNAP_DECIMALS``)."""
    return abs(value - round(value)) < 1e-9  # line.py rounds to 9 decimals


@given(st.tuples(_ON_CANVAS, _ON_CANVAS), st.tuples(_ON_CANVAS, _ON_CANVAS))
def test_an_open_line_off_the_pixel_edges_is_the_same_both_ways(start: Point, end: Point) -> None:
    # Property (ADR-0006). On a pixel edge the direction decides, on purpose (audit B6); the
    # first draft of this property found 1.0000000000000002, which rounds onto the edge.
    _ = assume(not any(_on_an_edge(value) for value in (*start, *end)))
    forward = line_cells(Path().move_to(*start).line_to(*end))
    backward = line_cells(Path().move_to(*end).line_to(*start))
    assert forward == backward


_HALVES = st.integers(60, 100).map(lambda doubled: doubled / 2)
_RADII = st.floats(1.5, 18)


@given(_HALVES, _HALVES, _RADII, _RADII)
@example(cx=30.5, cy=30.0, rx=2.0, ry=5.0)
@example(cx=30.0, cy=30.0, rx=7.0, ry=6.125)
@example(cx=30.0, cy=30.0, rx=1.5, ry=10.026991306811004)
@example(cx=30.5, cy=30.5, rx=2.0, ry=6.0)
def test_the_line_of_any_ellipse_is_one_clean_mirrored_ring(
    cx: float, cy: float, rx: float, ry: float
) -> None:
    # Property (ADR-0006). The grid sweeps only tried centers on whole pixels. The first two
    # examples are the softening of abrupt steps making a stroke swell and thin (2, 1, 2), which
    # 146 of 3,000 random ellipses had (02/11). The third, from the ADR's prototype, had two L
    # corners and came out lopsided: float noise of 1e-15 tilted the tangent at one tip only.
    # The fourth, found with --hypothesis-profile=explore, is a one-pixel tip between steps of
    # 2, as the midpoint ellipse and Zingl's draw it; the wobble reading ran through it.
    cells = frozenset(line_cells(ellipse(cx, cy, rx, ry)))
    assert (components(cells), orphans(cells)) == (1, 0)
    assert l_corners(cells) == 0
    assert wobble(cells, 1) == 0
    assert asymmetric_cells(cells, mirror_x=cx, mirror_y=cy) == 0


@pytest.mark.parametrize(("wide", "tall"), [(48, 32), (32, 48), (48, 48)])
@pytest.mark.parametrize(("lean", "back"), [(0.5, 0.2), (0.35, 0.15), (0.2, 0.5)])
def test_a_curve_that_bends_both_ways_stays_on_its_path(
    wide: int, tall: int, lean: float, back: float
) -> None:
    # Regression (audit, 04/11): sorted as one curve, the line came out clean and up to 6.6 pixels
    # off its path. No detector saw it: it has no L, and its steps are in order.
    path = s_curve(wide, tall, lean, back)
    cells = frozenset(line_cells(path))
    assert stray_cells(cells, traced(path)) == 0
    assert l_corners(cells) == 0


def wave_of(start: Point, height: float, half: float, halves: int) -> Path:
    """Curves of quads, ``half`` wide and ``height`` tall, each turning opposite to the last."""
    x, y = start
    path = Path().move_to(x, y)
    for index in range(halves):
        peak = y + height * (1 if index % 2 else -1)
        path = path.quad_to(x + half * (index + 0.5), peak, x + half * (index + 1), y)
    return path


def test_a_bend_keeps_its_cut_when_dropping_an_l_took_its_pixel() -> None:
    # A wave this steep drops the pixel under each inflection: without one near it, its two sides
    # were sorted as one curve, 34 cells off the path here.
    path = wave_of((2.375, 30.125), 17.75, 25.5, 6)
    assert stray_cells(frozenset(line_cells(path)), traced(path)) == 0


def test_a_bend_whose_pixels_an_l_took_reads_the_points_beside_it() -> None:
    # The test above passed with only the bend's own points read (audit, 07/11): this wave loses
    # its cut that way, its two sides sorted as one and 2 cells over 1.5 pixels off the path.
    path = wave_of((2.5, 30.125), 12, 14.5, 2)
    assert stray_cells(frozenset(line_cells(path)), traced(path)) == 0


def test_a_bend_finds_the_same_pixel_near_it_from_both_ends() -> None:
    # The cut takes the side of its run by the bend's place, not by the way the line runs, or
    # each direction cuts its own. An L took the bends' own pixels: each finds one a point away.
    points = wave_of((2.25, 30.125), 13.5, 21.5, 4).contours()[0].points
    forward = contour_line(Contour(points, closed=False))
    backward = contour_line(Contour(points[::-1], closed=False))
    assert set(forward) == set(backward)


def test_two_bends_nearest_one_pixel_both_cut_whichever_way_the_line_runs() -> None:
    # Regression (audit, 07/11): the pixel kept the bend read last, so the way it ran chose.
    quarters = ((33, 31), (49, 35), (59, 25), (61, 17), (71, 15), (79, 9))  # of a pixel
    points = tuple((x / 4, y / 4) for x, y in quarters)
    forward = contour_line(Contour(points, closed=False))
    backward = contour_line(Contour(points[::-1], closed=False))
    assert set(forward) == set(backward)


def test_a_bend_cuts_a_curve_in_two_and_no_more() -> None:
    # The two pixels around a bend can lie in two runs; both cutting left a run alone between them.
    path = Path().move_to(9, 9.75).cubic_to(5.75, 39.75, 47, 35.25, 36.25, 56.75)
    assert wobble(frozenset(line_cells(path)), 1) == 0


def test_the_rounding_of_a_circle_leaves_its_steps_in_order() -> None:
    # Regression (audit, 06/11): the rounding read as bends, and each cut left a wobble.
    assert wobble(frozenset(line_cells(rounded_circle())), 1) == 0


def test_a_closed_shape_stays_on_its_path_wherever_its_contour_starts() -> None:
    # Regression (audit, 06/11): from the wrong point, the whole line moved by 13 pixels.
    around = traced(dented_circle(0))
    for start in (0, 15):
        cells = line_cells(dented_circle(start))
        worst = max(distance_to_line((x + 0.5, y + 0.5), around) for x, y in cells)
        assert worst <= 2, f"from {start}"


def mirrored(path: Path, across: Transform, flip: Callable[[Cell], Cell]) -> tuple[Cells, Cells]:
    """The line of ``path`` drawn in the mirror, and the line of ``path`` turned by ``flip``."""
    return frozenset(line_cells(path.transformed(across))), frozenset(map(flip, line_cells(path)))


def test_a_flower_in_a_mirror_left_to_right_is_drawn_in_the_mirror() -> None:
    # Regression (audit, 07/11): the side of a bend went by the order of the cells' x, which a
    # mirror turns around, so the cut moved to the other end of its run.
    across = Transform.scale(-1, 1).then(Transform.translate(80, 0))
    drawn, expected = mirrored(flower(3, 20, 0.3, 36.3, 0), across, lambda c: (79 - c[0], c[1]))
    assert drawn == expected


def test_a_flower_in_a_mirror_top_to_bottom_is_drawn_in_the_mirror() -> None:
    # The cells' y decided only where their x tied, as along a column (audit, 07/11).
    across = Transform.scale(1, -1).then(Transform.translate(0, 90))
    drawn, expected = mirrored(flower(3, 21, 0.22, 33.3, 4.9), across, lambda c: (c[0], 89 - c[1]))
    assert drawn == expected


def test_the_pixel_that_marks_a_bend_does_not_depend_on_a_mirror() -> None:
    # Regression (audit, 07/11): of the pixels near a bend, the smallest by coordinates marked it,
    # and in the mirror that was a pixel on the other side of the cut.
    count = 318
    angles = [index / count * math.tau for index in range(count)]
    radii = [50.7 * (1 + 0.35 * math.sin(6 * angle + 4.53)) for angle in angles]
    path = polygon(
        [(90 + r * math.cos(a), 90 + r * math.sin(a)) for r, a in zip(radii, angles, strict=True)]
    )
    across = Transform.scale(-1, 1).then(Transform.translate(180, 0))
    drawn, expected = mirrored(path, across, lambda c: (179 - c[0], c[1]))
    assert drawn == expected


_WIDE = st.integers(24, 60)
_LEANS = st.floats(0.1, 0.6)
_OFFSETS = st.integers(0, 15).map(lambda eighths: eighths / 8)


@given(_WIDE, _WIDE, _LEANS, _LEANS, _OFFSETS)
@example(50, 26, 0.4375, 0.3671875, 0.125)
def test_no_cell_of_an_s_curve_leaves_its_path(
    wide: int, tall: int, lean: float, back: float, offset: float
) -> None:
    # Property (ADR-0006). Three pixels, a ceiling Mateus accepted (07/11), and not two: softening
    # an abrupt step (soften.soften) takes the @example to 2.375 px, 1.43 px and 2 abrupt steps
    # without it. Of 6,000 random S, 2 pass 2 px (5,412 on main, unsorted by bends); the worst
    # found, climbing from the example, is 2.49 px at (49, 24, 0.4118, 0.3870, 1.125).
    path = s_curve(wide, tall, lean, back).transformed(Transform.translate(offset, offset))
    points = traced(path)
    worst = max(distance_to_line((x + 0.5, y + 0.5), points) for x, y in line_cells(path))
    assert worst <= 3


@given(_WIDE, _WIDE, _LEANS, _LEANS, _OFFSETS)
def test_an_s_curve_is_the_same_both_ways(
    wide: int, tall: int, lean: float, back: float, offset: float
) -> None:
    # Property (ADR-0006): the two sides of a bend do not depend on which end was drawn first. A
    # mirror-even S ties when dropping an L, and that tie goes by the way the line runs, as on main.
    _ = assume(lean != back)
    moved = s_curve(wide, tall, lean, back).transformed(Transform.translate(offset, offset))
    points = moved.contours()[0].points
    _ = assume(not any(_on_an_edge(value) for point in points for value in point))
    forward = contour_line(Contour(points, closed=False))
    backward = contour_line(Contour(points[::-1], closed=False))
    assert set(forward) == set(backward)
