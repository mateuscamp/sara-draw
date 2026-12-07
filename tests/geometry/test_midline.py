# SPDX-License-Identifier: GPL-3.0-only
import itertools
import math

import pytest

from ai_draw.geometry.midline import distance_to_line, midline, straightened
from ai_draw.geometry.path import Path, Point, ellipse, polygon, rect


def _points(path: Path) -> tuple[Point, ...]:
    return path.contours()[0].points


def test_a_thin_rectangle_runs_from_the_middle_of_one_end_to_the_other() -> None:
    line = midline(_points(rect(0, 10, 20, 0.5)), 1)
    assert line is not None
    assert {line[0], line[-1]} == {(0, 10.25), (20, 10.25)}
    assert all(y == 10.25 for _, y in line)


def test_a_thin_triangle_ends_at_its_tip_and_on_its_short_side() -> None:
    line = midline(_points(polygon([(0, 0), (10, 1), (0, 0.5)])), 1)
    assert line is not None
    tip, blunt = sorted([line[0], line[-1]], reverse=True)
    assert tip == (10, 1)
    assert blunt[0] == 0
    assert 0 < blunt[1] < 0.5


def test_the_line_of_a_round_shape_runs_from_tip_to_tip_without_turning_back() -> None:
    # Regression (audit, 04/11): the first end landed on the far tip, and the line doubled back.
    line = midline(_points(ellipse(20, 20, 10, 0.4)), 1)
    assert line is not None
    across = [x for x, _ in line]
    assert across in (sorted(across), sorted(across, reverse=True))
    assert {across[0], across[-1]} == {10, 30}


def test_the_line_of_a_pointed_shape_reaches_its_tips() -> None:
    corners = [(0, 0), (0.5, -0.2), (10, -0.2), (10.5, 0), (10, 0.2), (0.5, 0.2)]
    line = midline(_points(polygon(corners)), 1)
    assert line is not None
    assert {line[0], line[-1]} == {(0, 0), (10.5, 0)}


def test_a_shape_as_wide_as_the_width_has_no_middle_line() -> None:
    assert midline(_points(rect(0.2, 0.2, 1, 1)), 1) is None


def test_a_flat_shape_has_no_middle_line() -> None:
    # Its fill is empty, as it has no area; the line along it is ai_draw.pixel.line's (audit B5).
    assert midline(_points(rect(0, 4, 8, 0)), 1) is None


def test_a_line_near_its_chord_becomes_the_chord() -> None:
    assert straightened(((0, 0), (5, 0.2), (10, 0)), 0.25) == ((0, 0), (10, 0))


def test_a_line_that_bends_away_from_its_chord_stays() -> None:
    bent = ((0.0, 0.0), (5.0, 0.3), (10.0, 0.0))
    assert straightened(bent, 0.25) == bent


def test_a_thin_u_has_a_middle_line_from_one_tip_to_the_other() -> None:
    # Regression (06/12): the farthest vertices of a U are a tip and the opposite corner, not its
    # two tips; it read as wide, was sampled at pixel centers and often filled as nothing.
    outer = [(2, 1), (2, 9), (12, 9), (12, 1)]
    inner = [(11.6, 1), (11.6, 8.6), (2.4, 8.6), (2.4, 1)]
    line = midline((*outer, *inner), 1)
    assert line is not None
    ends = sorted([line[0], line[-1]])
    assert ends == [pytest.approx((2.2, 1)), pytest.approx((11.8, 1))]
    assert distance_to_line((7, 8.8), line) < 0.25


def test_a_thin_arc_past_a_half_turn_has_a_middle_line_along_it() -> None:
    # Regression (06/12): the same reading, on a band of 270 degrees around the origin.
    angles = [math.radians(270 * step / 48) for step in range(49)]
    outer = [(8.2 * math.cos(a), 8.2 * math.sin(a)) for a in angles]
    inner = [(7.8 * math.cos(a), 7.8 * math.sin(a)) for a in reversed(angles)]
    line = midline((*outer, *inner), 1)
    assert line is not None
    assert all(abs(math.hypot(x, y) - 8) < 0.25 for x, y in line)
    # On a band cut this fine an end lands on its corner, as it does on a short arc.
    low, right = sorted([line[0], line[-1]])
    assert math.dist(low, (0, -8)) < 0.25
    assert math.dist(right, (8, 0)) < 0.25


def test_a_thin_arc_cut_into_short_steps_has_a_middle_line_to_both_its_ends() -> None:
    # Regression (review, 07/12): every vertex within the width of a blunt end has the whole half
    # turn within its reach, and the outer side turns a little more: on steps of a fifth of a
    # pixel the end was taken on that side, most of a pixel short of the end of the band.
    angles = [math.radians(270 * step / 188) for step in range(189)]
    outer = [(8.2 * math.cos(a), 8.2 * math.sin(a)) for a in angles]
    inner = [(7.8 * math.cos(a), 7.8 * math.sin(a)) for a in reversed(angles)]
    line = midline((*outer, *inner), 1)
    assert line is not None
    low, right = sorted([line[0], line[-1]])
    assert math.dist(low, (0, -8)) < 0.25
    assert math.dist(right, (8, 0)) < 0.25


def test_the_middle_line_of_a_thin_arc_has_no_point_twice() -> None:
    # Halfway along, each side of this band has a vertex at the same share of its length, but
    # for rounding: the line had two points there or one, by where the band was (07/12).
    angles = [math.radians(270 * step / 48) for step in range(49)]
    outer = [(8.2 * math.cos(a), 8.2 * math.sin(a)) for a in angles]
    inner = [(7.8 * math.cos(a), 7.8 * math.sin(a)) for a in reversed(angles)]
    line = midline((*outer, *inner), 1)
    assert line is not None
    assert min(math.dist(start, end) for start, end in itertools.pairwise(line)) > 1e-9


def test_vertices_a_little_apart_along_the_two_sides_each_keep_their_point() -> None:
    # Only shares that rounding alone tells apart are one: these are 0.05 px apart on 10.
    band = [(0, 0), (4, 0), (10, 0), (10, 0.4), (3.65, 0.4), (0, 0.4)]
    line = midline(band, 1)
    assert line is not None
    assert sorted(x for x, _ in line) == pytest.approx([0, 0.2, 3.8, 3.85, 9.8, 10])


@pytest.mark.parametrize("move", [(-3, -3), (-4, 2)])
def test_a_thin_arc_moved_by_whole_pixels_has_the_same_middle_line_moved(
    move: tuple[int, int],
) -> None:
    # Regression (review, 07/12): the two ends of a band turn back alike, and so do the two
    # corners of each. Rounding chose among them, so a move changed where the line starts, or
    # the corner it starts from and with it the line's points.
    angles = [math.radians(270 * step / 48) for step in range(49)]
    outer = [(8.2 * math.cos(a), 8.2 * math.sin(a)) for a in angles]
    inner = [(7.8 * math.cos(a), 7.8 * math.sin(a)) for a in reversed(angles)]
    (across, down), home = move, midline((*outer, *inner), 1)
    away = midline([(x + across, y + down) for x, y in (*outer, *inner)], 1)
    assert home is not None
    assert away is not None
    assert [(x - across, y - down) for x, y in away] == [pytest.approx(point) for point in home]


def test_a_thin_u_moved_by_whole_pixels_has_the_same_middle_line_moved() -> None:
    # The same, at the second end: the two corners of a blunt end between straight sides turn
    # back exactly alike.
    outer = [(5.7, 6.1), (5.7, 15.6), (13.4, 15.6), (13.4, 6.1)]
    inner = [(13.2, 6.1), (13.2, 15.4), (5.9, 15.4), (5.9, 6.1)]
    home = midline((*outer, *inner), 1)
    away = midline([(x, y + 5) for x, y in (*outer, *inner)], 1)
    assert home is not None
    assert away is not None
    assert [(x, y - 5) for x, y in away] == [pytest.approx(point) for point in home]


def test_a_thin_u_with_a_vertex_given_twice_has_the_same_middle_line() -> None:
    # A repeated vertex has an edge of no length, and the turn at it would go unseen.
    outer = [(2, 1), (2, 9), (12, 9), (12, 1)]
    inner = [(11.6, 1), (11.6, 8.6), (2.4, 8.6), (2.4, 1)]
    once = midline((*outer, *inner), 1)
    twice = midline(((2, 1), *outer, (11.6, 1), *inner, (2.4, 1)), 1)
    assert once is not None
    assert twice == once


def test_a_thin_u_closed_on_its_first_vertex_has_the_same_middle_line() -> None:
    # The same, across the seam: the last vertex repeats the first.
    outer = [(2, 1), (2, 9), (12, 9), (12, 1)]
    inner = [(11.6, 1), (11.6, 8.6), (2.4, 8.6), (2.4, 1)]
    once = midline((*outer, *inner), 1)
    assert once is not None
    assert midline((*outer, *inner, outer[0]), 1) == once


@pytest.mark.parametrize("start", range(8))
@pytest.mark.parametrize("turned", [False, True])
def test_a_thin_u_has_the_same_ends_wherever_its_contour_starts(
    start: int, *, turned: bool
) -> None:
    # One end is blunt and the other a point: both corners of the blunt one turn back more than
    # the point does, and the second end must still be the point, on either side of the seam.
    # The blunt end is narrow and the point short, or the point would turn back the most now
    # that a turn counts less the farther it is (07/12).
    outline = [(2, 1), (2, 9), (12, 9), (12, 1), (11.6, 2), (11.6, 8.6), (2.2, 8.6), (2.2, 1)]
    contour = [*outline[start:], *outline[:start]]
    line = midline(contour[::-1] if turned else contour, 1)
    assert line is not None
    assert sorted([line[0], line[-1]]) == [pytest.approx((2.1, 1)), pytest.approx((12, 1))]


@pytest.mark.parametrize("scale", [1, 4])
def test_a_thin_hook_has_a_middle_line_from_its_curl_to_its_tail(scale: int) -> None:
    # The curl turns three quarters of a turn in a few pixels, more than an end does, but not
    # within the width, and that is what makes an end. Four times larger and read with four
    # times the width, it is the same shape.
    angles = [math.radians(15 * step) for step in range(19)]
    outer = [(math.cos(a), math.sin(a)) for a in angles]
    inner = [(0.6 * math.cos(a), 0.6 * math.sin(a)) for a in reversed(angles)]
    hook = [(scale * x, scale * y) for x, y in (*outer, (8, -1), (8, -0.6), *inner)]
    line = midline(hook, scale)
    assert line is not None
    curl, tail = sorted([line[0], line[-1]])
    assert math.dist(curl, (0.8 * scale, 0)) < 0.25 * scale
    assert math.dist(tail, (8 * scale, -0.8 * scale)) < 0.25 * scale
