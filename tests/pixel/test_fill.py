# SPDX-License-Identifier: GPL-3.0-only
import math
from collections.abc import Callable
from typing import cast

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from sara_draw.errors import ColorError
from sara_draw.geometry.path import Path, Point, ellipse, polygon, rect
from sara_draw.grid.canvas import Canvas, Color
from sara_draw.grid.rows import to_rows
from sara_draw.pixel.defects import cells_of, components, l_corners, orphans, wobble
from sara_draw.pixel.fill import FillRule, Span, fill, spans
from sara_draw.smooth.stroke import stroke_outline

INK: Color = (20, 20, 20, 255)
LEGEND = {"#": INK}


def filled(path: Path, size: tuple[int, int], rule: FillRule = "nonzero") -> list[str]:
    canvas = Canvas(*size)
    fill(canvas, path, INK, rule)
    return to_rows(canvas, LEGEND)


def test_square_on_the_grid_fills_exactly_its_pixels() -> None:
    expected = [Span(0, 0, 4), Span(0, 1, 4), Span(0, 2, 4), Span(0, 3, 4)]
    assert spans(rect(0, 0, 4, 4).contours(), "nonzero", 8) == expected


def test_pixel_enters_when_its_center_is_inside() -> None:
    assert filled(rect(0.4, 0.6, 2.2, 1), (4, 3)) == ["....", "###.", "...."]


def test_vertex_on_a_pixel_center_opens_no_hole() -> None:
    diamond = polygon([(2, 0), (4, 1.5), (2, 3), (0, 1.5)])
    assert filled(diamond, (4, 3)) == [".##.", "####", ".##."]


def test_evenodd_hollows_a_nested_square_and_nonzero_does_not() -> None:
    nested = rect(0, 0, 4, 4).extend(rect(1, 1, 2, 2))
    assert filled(nested, (4, 4), "nonzero") == ["####"] * 4
    assert filled(nested, (4, 4), "evenodd") == ["####", "#..#", "#..#", "####"]


def test_nonzero_hollows_when_the_inner_contour_runs_backwards() -> None:
    backwards = polygon([(1, 1), (1, 3), (3, 3), (3, 1)])
    assert filled(rect(0, 0, 4, 4).extend(backwards), (4, 4)) == ["####", "#..#", "#..#", "####"]


def test_rows_outside_the_height_are_skipped() -> None:
    assert [span.y for span in spans(rect(0, -2, 1, 9).contours(), "nonzero", 3)] == [0, 1, 2]


def test_empty_path_has_no_spans() -> None:
    assert spans(Path().contours(), "nonzero", 4) == []


def test_unknown_rule_is_an_error() -> None:
    bad_rule = cast("FillRule", cast("object", "winding"))  # motivo: the bad rule is the test
    with pytest.raises(ValueError, match="nonzero"):
        _ = spans(rect(0, 0, 1, 1).contours(), bad_rule, 4)


def test_evenodd_star_keeps_its_tips_joined() -> None:
    tips = [math.radians(-90 + tip * 144) for tip in range(5)]
    star = polygon([(16 + 14 * math.cos(a), 16 + 14 * math.sin(a)) for a in tips])
    canvas = Canvas(32, 32)
    fill(canvas, star, INK, "evenodd")
    assert components(cells_of(canvas)) == 1


def test_separate_shapes_close_together_in_one_path_stay_apart() -> None:
    # Regression (audit A1, 01/11): the thin-part bridge joined two subpaths 1 to 2 px apart.
    two_rects = rect(0.5, 0, 4, 4).extend(rect(5.5, 0, 4, 4))
    assert filled(two_rects, (12, 4))[0] == "####.####..."
    eyes = ellipse(3.5, 4, 2.6).extend(ellipse(9.5, 4, 2.6))
    canvas = Canvas(14, 8)
    fill(canvas, eyes, INK)
    assert components(cells_of(canvas)) == 2


def test_a_thin_ring_drawn_as_two_contours_stays_in_one_piece() -> None:
    # Regression of the A1 fix, caught by the post-audit (01/11): the ring's gaps are bridged
    # by the outline of its hole, which is another contour of the same shape.
    canvas = Canvas(30, 30)
    fill(canvas, ellipse(15, 15, 12).extend(ellipse(15, 15, 11.5)), INK, "evenodd")
    assert components(cells_of(canvas)) == 1


def test_a_shape_thinner_than_a_pixel_fills_as_the_line_along_its_middle() -> None:
    # Regression (02/11): it covered no pixel center and vanished.
    expected = ["........", "........", ".######.", "........"]
    assert filled(rect(1, 2, 6, 0.5), (8, 4)) == expected


SLIT_ACROSS_A_SQUARE = [
    "................",
    "..####..........",
    "##....##########",
    "..####..........",
    "..####..........",
]


def test_a_thin_u_fills_as_the_line_along_its_middle() -> None:
    # Regression (06/12): its band missed every pixel center, and the U filled as nothing.
    outer = [(1.6, 0.2), (1.6, 5.9), (7.9, 5.9), (7.9, 0.2)]
    inner = [(7.6, 0.2), (7.6, 5.6), (1.9, 5.6), (1.9, 0.2)]
    assert filled(polygon([*outer, *inner]), (9, 7)) == [
        ".#.....#.",
        ".#.....#.",
        ".#.....#.",
        ".#.....#.",
        ".#.....#.",
        ".#######.",
        ".........",
    ]


@pytest.mark.parametrize("start", range(8))
@pytest.mark.parametrize("turned", [False, True])
def test_a_thin_u_fills_the_same_wherever_its_contour_starts(start: int, *, turned: bool) -> None:
    # Regression (audit, 07/12): the four corners of its two blunt ends turn back alike, and the
    # line ran between the first two by index: a corner of the U lost its pixel by where the
    # contour started and by which way it went.
    corners = [(1.2, 1), (1.2, 7.5), (8.8, 7.5), (8.8, 1), (8.3, 1), (8.3, 7), (1.7, 7), (1.7, 1)]
    contour = [*corners[start:], *corners[:start]]
    assert filled(polygon(contour[::-1] if turned else contour), (10, 9)) == [
        "..........",
        ".#......#.",
        ".#......#.",
        ".#......#.",
        ".#......#.",
        ".#......#.",
        ".#......#.",
        ".########.",
        "..........",
    ]


def test_a_thin_arc_past_a_half_turn_fills_as_a_clean_line() -> None:
    # Regression (06/12): read as wide, it was sampled and bridged with its own outline, which
    # doubled the line: 8 L corners on this band of 270 degrees.
    angles = [math.radians(20 + 270 * step / 64) for step in range(65)]
    outer = [(12.3 + 8.2 * math.cos(a), 12.2 + 8.2 * math.sin(a)) for a in angles]
    inner = [(12.3 + 7.8 * math.cos(a), 12.2 + 7.8 * math.sin(a)) for a in reversed(angles)]
    canvas = Canvas(24, 24)
    fill(canvas, polygon([*outer, *inner]), INK)
    cells = cells_of(canvas)
    assert (l_corners(cells), components(cells)) == (0, 1)


def test_a_thin_arc_cut_into_short_steps_fills_up_to_both_its_ends() -> None:
    # Regression (review, 07/12): on steps of a fifth of a pixel the line stopped most of a pixel
    # short of the far end of this band of 270 degrees, and the pixel of that end stayed empty.
    angles = [math.radians(270 * step / 188) for step in range(189)]
    outer = [(12.3 + 8.2 * math.cos(a), 10.5 + 8.2 * math.sin(a)) for a in angles]
    inner = [(12.3 + 7.8 * math.cos(a), 10.5 + 7.8 * math.sin(a)) for a in reversed(angles)]
    canvas = Canvas(24, 24)
    fill(canvas, polygon([*outer, *inner]), INK)
    assert {(20, 10), (12, 2)} <= set(cells_of(canvas))


def test_a_thin_contour_that_crosses_a_shape_keeps_the_slit_it_cuts() -> None:
    # Regression (audit, 04/11): one point decided the whole contour, past the square here, and
    # the slit filled in.
    crossing = rect(2, 1, 4, 4).extend(rect(0, 2.2, 16, 0.6))
    assert filled(crossing, (16, 5), "evenodd") == SLIT_ACROSS_A_SQUARE


def test_a_thin_contour_running_backwards_keeps_the_slit_it_cuts() -> None:
    backwards = polygon([(0, 2.2), (0, 2.8), (16, 2.8), (16, 2.2)])
    assert filled(rect(2, 1, 4, 4).extend(backwards), (16, 5)) == SLIT_ACROSS_A_SQUARE


def test_two_thin_contours_that_cancel_out_paint_nothing() -> None:
    twice = rect(1, 2, 6, 0.5).extend(rect(1, 2, 6, 0.5))
    assert filled(twice, (8, 4), "evenodd") == ["........"] * 4


@pytest.mark.parametrize(
    ("corners", "pixels"),
    [
        ([(2.5, 1.1), (20, 9.1), (20, 9.7), (2.5, 1.7)], 18),
        ([(0.5, 0.5), (20.5, 10.5), (21, 10.5), (1, 0.5)], 21),
    ],
    ids=["left_edge", "both_edges"],
)
def test_a_thin_contour_with_an_edge_on_a_pixel_center_is_still_a_line(
    corners: list[Point], pixels: int
) -> None:
    # The fill counts a center on the entry; a first version of the cut check did not (04/11).
    canvas = Canvas(24, 12)
    fill(canvas, polygon(corners), INK)
    cells = cells_of(canvas)
    assert (len(cells), l_corners(cells)) == (pixels, 0)


def _ribbon(x0: float, y0: float, x1: float, y1: float) -> Path:
    return polygon([(x0, y0), (x1, y1), (x1, y1 + 0.5), (x0, y0 + 0.5)])


def _ribbon_backwards(x0: float, y0: float, x1: float, y1: float) -> Path:
    return polygon([(x0, y0 + 0.5), (x1, y1 + 0.5), (x1, y1), (x0, y0)])


@pytest.mark.parametrize(
    ("second", "rule"),
    [(_ribbon, "evenodd"), (_ribbon_backwards, "nonzero")],
    ids=["evenodd", "nonzero_backwards"],
)
def test_two_thin_lines_that_cross_stay_lines(second: Callable[..., Path], rule: FillRule) -> None:
    # The pixel they share sent both back to the sampled fill, in a first version (04/11).
    first = _ribbon(2, 4.3, 30, 17.7)
    other = second(8, 17.7, 30, 1.3)
    canvas, apart = Canvas(34, 22), Canvas(34, 22)
    fill(apart, first, INK)
    fill(apart, other, INK)
    fill(canvas, first.extend(other), INK, rule)  # extend changes first: last
    assert cells_of(canvas) == cells_of(apart)


def test_a_slit_that_divides_a_shape_stays_open() -> None:
    # Regression (audit, 04/11): the bridge between the two halves painted the slit over.
    divided = rect(2, 1, 4, 4).extend(rect(2, 2.2, 4, 0.6))
    expected = ["......", "..####", "......", "..####", "..####"]
    assert filled(divided, (6, 5), "evenodd") == expected


def _outside(cells: frozenset[tuple[int, int]], square: range) -> set[tuple[int, int]]:
    return {(x, y) for x, y in cells if x not in square or y not in square}


_LEAVES_THE_SQUARE = polygon([(9.2, 9.3), (9.2, 9.45), (30, 20.4), (30, 20.25)])
_CROSSES_THE_SQUARE = polygon([(0, 0), (0, 0.8), (24, 24.8), (24, 24)])


@pytest.mark.parametrize(
    ("line", "side", "rule"),
    [
        (_LEAVES_THE_SQUARE, 5, "evenodd"),
        (_LEAVES_THE_SQUARE, 5, "nonzero"),
        (_CROSSES_THE_SQUARE, 16, "evenodd"),
    ],
    ids=["leaves_evenodd", "leaves_nonzero_backwards", "crosses_evenodd"],
)
def test_a_thin_line_keeps_its_way_outside_a_shape_it_cuts(
    line: Path, side: int, rule: FillRule
) -> None:
    # Past the square the line stays a line. A first version sent it all back to the sampled
    # fill for one center under the square (04/11), and the ends of the last case vanish on main.
    together, alone = Canvas(34, 34), Canvas(34, 34)
    fill(together, rect(5, 5, side, side).extend(line), INK, rule)
    fill(alone, line, INK)
    square = range(5, 5 + side)
    assert _outside(cells_of(together), square) == _outside(cells_of(alone), square)


def test_a_thin_line_through_the_middle_of_another_stays_a_line() -> None:
    # Regression (audit, 04/11): the middle of one fell on the other.
    width = 0.3
    first = polygon([(2, 4.3), (30, 17.7), (30, 17.7 + width), (2, 4.3 + width)])
    second = polygon([(4, -1), (32, 27), (32, 27 + width), (4, -1 + width)])
    together, apart = Canvas(34, 30), Canvas(34, 30)
    fill(apart, first, INK)
    fill(apart, second, INK)
    fill(together, first.extend(second), INK, "evenodd")  # extend changes first: last
    assert cells_of(together) == cells_of(apart)


def test_a_thin_contour_drawn_both_ways_paints_nothing_under_nonzero() -> None:
    both_ways = rect(1, 2, 6, 0.5).extend(polygon([(1, 2), (1, 2.5), (7, 2.5), (7, 2)]))
    assert filled(both_ways, (8, 4)) == ["........"] * 4


def test_a_thin_contour_that_adds_to_a_shape_is_still_a_line() -> None:
    whisker = rect(2, 1, 4, 4).extend(rect(0, 2, 8, 0.5))
    expected = ["........", "..####..", "########", "..####..", "..####.."]
    assert filled(whisker, (8, 5)) == expected


def _round_tip(center: Point, facing: float) -> list[Point]:
    turns = [math.radians(facing + step * 20) for step in range(10)]
    return [(center[0] + 0.25 * math.cos(a), center[1] + 0.25 * math.sin(a)) for a in turns]


def _on_circle(radius: float, degrees: float) -> Point:
    a = math.radians(degrees)
    return (30 + radius * math.cos(a), 40 + radius * math.sin(a))


def test_a_thin_arc_with_round_tips_fills_without_l_corners() -> None:
    # Regression (audit, 04/11): each end of the middle line hooked back from the tip.
    outer = [_on_circle(20.25, 200 + step * 14 / 3) for step in range(31)]
    inner = [_on_circle(19.75, 340 - step * 14 / 3) for step in range(31)]
    tips = _round_tip(_on_circle(20, 340), 340), _round_tip(_on_circle(20, 200), 20)
    canvas = Canvas(64, 64)
    fill(canvas, polygon([*outer, *tips[0], *inner, *tips[1]]), INK)
    assert l_corners(cells_of(canvas)) == 0
    assert all(abs(math.dist((x + 0.5, y + 0.5), (30, 40)) - 20) < 1.2 for x, y in cells_of(canvas))
    assert wobble(cells_of(canvas), 1) == 0  # a smooth curve keeps its steps sorted


def test_a_hole_thinner_than_a_pixel_keeps_the_sampled_fill() -> None:
    slit = rect(0, 0, 8, 5).extend(rect(1, 2.2, 6, 0.6))
    expected = ["########", "########", "#......#", "########", "########"]
    assert filled(slit, (8, 5), "evenodd") == expected


def test_fill_refuses_a_half_transparent_color() -> None:
    # Regression (audit M4, 01/11): pixel output is alpha 0 or 255, and 128 was written as is.
    with pytest.raises(ColorError, match="alpha"):
        fill(Canvas(8, 8), rect(1, 1, 4, 4), (20, 20, 20, 128))


_INSIDE = st.floats(1, 31)
_CORNERS = st.lists(st.tuples(_INSIDE, _INSIDE), min_size=3, max_size=3)


def _area(corners: list[Point]) -> float:
    ends = [*corners[1:], corners[0]]
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(corners, ends, strict=True))) / 2


@given(_CORNERS)
@example(corners=[(1.0, 20.0), (1.0, 21.0), (10.0, 1.0)])
@example(corners=[(1.0, 22.5), (27.0, 9.25), (22.375, 12.09375)])
def test_a_filled_triangle_is_one_piece_without_loose_pixels(corners: list[Point]) -> None:
    # Property (ADR-0006): "thin parts kept joined" (README). A sliver's gap was wider than the
    # bridge of one or two outline cells: 91 of 3,000 random triangles came out in pieces
    # (02/11). The second example, found with --hypothesis-profile=explore, is a sliver thin all
    # along, whose fill was one lone pixel; 2 of the 3,000 still had one.
    _ = assume(_area(corners) > 4)  # a sliver smaller than this may vanish altogether
    canvas = Canvas(32, 32)
    fill(canvas, polygon(corners), INK)
    cells = cells_of(canvas)
    assert components(cells) <= 1
    assert orphans(cells) == 0


def test_a_thin_arc_a_little_off_its_line_keeps_its_steps_in_order() -> None:
    # The fill used to draw a line again unsorted when a cell left it by 1.2 pixels, a guard for
    # the curves that bend both ways. Those now sort each side, and it only made this arc wobble.
    arc = Path().move_to(6.5, 7.5).cubic_to(24, 7.5, 56.5, 41, 56.5, 56.5)
    canvas = Canvas(64, 64)
    fill(canvas, stroke_outline(arc, 0.5), INK)
    assert wobble(cells_of(canvas), 1) == 0


def test_the_uneven_middle_line_of_a_thin_arc_is_no_bend() -> None:
    # Regression (audit, 06/11): the two sides of this tenth of a circle are cut unevenly, so its
    # middle line turns both ways by less than a pixel can show.
    radius, start, end = 50.0, 2.0, 2.6
    (x0, y0), (x1, y1) = [
        (64 + radius * math.cos(angle), 64 + radius * math.sin(angle)) for angle in (start, end)
    ]
    reach = 4 / 3 * math.tan((end - start) / 4) * radius
    arc = (
        Path()
        .move_to(x0, y0)
        .cubic_to(
            x0 - reach * math.sin(start),
            y0 + reach * math.cos(start),
            x1 + reach * math.sin(end),
            y1 - reach * math.cos(end),
            x1,
            y1,
        )
    )
    canvas = Canvas(130, 130)
    fill(canvas, stroke_outline(arc, 0.5), INK)
    assert wobble(cells_of(canvas), 1) == 0
