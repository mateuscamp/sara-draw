# SPDX-License-Identifier: GPL-3.0-only
import itertools
import math

import pytest

from bands import ARC_BAND, S_BAND
from sara_draw.geometry.midline import distance_to_line, midline, straightened
from sara_draw.geometry.path import Path, Point, ellipse, polygon, rect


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


def test_a_thin_triangle_with_two_like_corners_has_one_middle_line() -> None:
    # Both corners of its short side are as far from its tip, but for rounding: the end must not
    # be the one that comes first in the contour, or the one rounding puts farther.
    corners = [(0, 0.1), (10, 0.3), (0, 0.5)]
    contours = [[*corners[start:], *corners[:start]] for start in range(3)]
    lines = {midline(contour[::way], 1) for contour in contours for way in (1, -1)}
    assert lines == {midline(corners, 1)}


def test_a_thin_triangle_with_two_like_corners_keeps_its_middle_line_wherever_it_is_moved() -> None:
    # The two corners are as far from the tip, but for the noise of where it lies: the distances
    # are rounded before they are compared, or the noise picks the end (review, 07/12).
    corners = [(0, 0.5), (10, 0), (10, 1)]
    line = midline(corners, 1.2)
    assert line is not None
    for step in range(200):
        dx, dy = 0.1 * step + 0.013, 0.07 * step + 0.029
        moved = midline([(x + dx, y + dy) for x, y in corners], 1.2)
        assert moved is not None
        back = [(x - dx, y - dy) for x, y in moved]
        assert back == [pytest.approx(point, abs=1e-9) for point in line]


def test_a_thin_band_runs_between_its_two_vertices_farthest_apart() -> None:
    # The search starts from the vertex farthest from the middle, an end, and the line runs from
    # the vertex farthest from it: from the innermost one, the band split between two corners
    # 10.5 apart, short of the 10.55 between (0, 0) and (10.5, 1) (review, 07/12).
    band = [(0, 0), (10, 0), (10.5, 1), (0, 1)]
    expected = ((0, 0.5), (0.4833927821195606, 0.5), (9.67177767743677, 0.5), (10.25, 0.5))
    assert midline(band, 1.2) == expected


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
    # Its fill is empty, as it has no area; the line along it is sara_draw.pixel.line's (audit B5).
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


@pytest.mark.parametrize("scale", [1, 3])
def test_a_thin_u_with_a_band_over_half_the_width_has_a_middle_line(scale: int) -> None:
    # The corners of a blunt end are over half the width apart here, and each must still count
    # the other's turn, or a corner of the bend turns back as much as they do. Three times
    # larger and read with three times the width, it is the same shape.
    outer = [(2, 1), (2, 9), (12, 9), (12, 1)]
    inner = [(11.4, 1), (11.4, 8.4), (2.6, 8.4), (2.6, 1)]
    line = midline([(scale * x, scale * y) for x, y in (*outer, *inner)], scale)
    assert line is not None
    ends = [pytest.approx((2.3 * scale, scale)), pytest.approx((11.7 * scale, scale))]
    assert sorted([line[0], line[-1]]) == ends


@pytest.mark.parametrize("start", [3, 21])
def test_a_thin_s_has_the_same_middle_line_wherever_its_contour_starts(start: int) -> None:
    # Regression (audit, 07/12): its ends were the vertex farthest from the first one and the
    # vertex farthest from that, so they moved with where the contour started.
    contour = [*S_BAND[start:], *S_BAND[:start]]
    assert midline(contour, 1) == midline(S_BAND, 1)
    assert midline(contour[::-1], 1) == midline(S_BAND, 1)


def test_a_thin_band_closed_by_its_first_point_has_one_middle_line_wherever_it_starts() -> None:
    # Regression (audit, 07/12): a contour that ends on its first point counted that point twice,
    # and the point counted twice moved the middle of the outline with where the contour started.
    contours = [[*ARC_BAND[start:], *ARC_BAND[:start]] for start in range(len(ARC_BAND))]
    closed = [[*way, way[0]] for contour in contours for way in (contour, contour[::-1])]
    assert {midline(contour, 1) for contour in closed} == {midline(ARC_BAND, 1)}


@pytest.mark.parametrize("twice", [2, 3, 4])
def test_a_thin_band_with_a_vertex_given_twice_in_a_row_has_the_same_middle_line(
    twice: int,
) -> None:
    # A vertex repeated in a row counts once in the search for the ends too, not only where the
    # outline turns back: counted twice, it moved the middle of the outline (audit, 07/12).
    contour = [*ARC_BAND[: twice + 1], ARC_BAND[twice], *ARC_BAND[twice + 1 :]]
    assert midline(contour, 1) == midline(ARC_BAND, 1)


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
    # Only shares that rounding alone tells apart are one: these are 0.05 px apart on 12. The
    # ends are points, so that no tie between the diagonals of a square end decides them (07/12).
    band = [(-1, 0.2), (0, 0), (4, 0), (10, 0), (11, 0.2), (10, 0.4), (3.95, 0.4), (0, 0.4)]
    line = midline(band, 1)
    assert line is not None
    assert sorted(x for x, _ in line) == pytest.approx([-1, 0, 3.95, 4, 10, 11])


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


def test_a_thin_u_moved_sideways_by_whole_pixels_has_the_same_middle_line_moved() -> None:
    # Its two outer corners are as far from the middle of the outline, but for rounding: three
    # pixels to the left the other one came out the farther, and the line ran the other way.
    outer = [(5.7, 6.1), (5.7, 15.6), (13.4, 15.6), (13.4, 6.1)]
    inner = [(13.2, 6.1), (13.2, 15.4), (5.9, 15.4), (5.9, 6.1)]
    home = midline((*outer, *inner), 1)
    away = midline([(x - 3, y) for x, y in (*outer, *inner)], 1)
    assert home is not None
    assert away is not None
    assert [(x + 3, y) for x, y in away] == [pytest.approx(point) for point in home]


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


def _round_u(radius: float) -> list[Point]:
    """One side of a U around x = 16: legs of 8 pixels and a half circle, cut every half pixel."""
    turn = int(math.pi * radius / 0.5)
    angles = [math.pi * step / turn for step in range(turn)]
    down = [(16 - radius, 1 + step / 2) for step in range(16)]
    bend = [(16 - radius * math.cos(a), 9 + radius * math.sin(a)) for a in angles]
    up = [(16 + radius, 9 - step / 2) for step in range(17)]
    return [*down, *bend, *up]


def test_a_thin_u_cut_fine_has_the_same_middle_line_wherever_its_contour_starts() -> None:
    # Regression (audit, 07/12): the four corners of its two blunt ends turn back alike, and the
    # first by index was taken: the line ran between other corners by where the contour started
    # and by which way it went.
    outline = [*_round_u(6.7), *_round_u(5.9)[::-1]]
    at_each_corner_and_between = [0, 1, 37, 74, 75, 76, 110, 144]
    contours = [[*outline[start:], *outline[:start]] for start in at_each_corner_and_between]
    lines = {midline(contour[::way], 1) for contour in contours for way in (1, -1)}
    assert lines == {midline(outline, 1)}


def test_a_thin_u_that_is_its_own_mirror_image_has_a_middle_line_that_is_too() -> None:
    # Of the corners that turn back alike, an end is the outer one: taken in reading order
    # alone, the line ran from an outer corner to an inner one, and a leg came out longer.
    outline = [*_round_u(6.7), *_round_u(5.9)[::-1]]
    line = midline([*outline[40:], *outline[:40]], 1)
    assert line is not None
    assert line[-1] == pytest.approx((32 - line[0][0], line[0][1]))
    assert all(distance_to_line((32 - x, y), line) < 1e-9 for x, y in line)


def test_a_thin_u_cut_fine_has_a_middle_line_between_its_outer_corners() -> None:
    # Of the corners of a blunt end that turn back alike, the end is the outer one, as it is on
    # a curve, where the outer side turns back the more.
    line = midline([*_round_u(6.7), *_round_u(5.9)[::-1]], 1)
    assert line is not None
    assert (line[0], line[-1]) == (pytest.approx((9.3, 1)), pytest.approx((22.7, 1)))


def test_the_middle_line_of_a_shape_with_two_like_ends_starts_at_the_left_one() -> None:
    # Nothing in this tilted U tells one end from the other: their place does, left before
    # right, so that the line is drawn the same way wherever the contour starts.
    tilted = [(3, 11), (11, 19), (21, 9), (13, 1), (12.6, 1.4), (20.2, 9), (11, 18.2), (3.4, 10.6)]
    line = midline(tilted, 1)
    assert line is not None
    assert (line[0], line[-1]) == (pytest.approx((3.2, 10.8)), pytest.approx((12.8, 1.2)))


def test_the_middle_line_of_a_shape_with_one_end_above_the_other_starts_at_the_upper_one() -> None:
    # The two ends of this arc are as far to the left, but for rounding, which put the lower
    # one first: places a millionth of a pixel apart are the same place.
    angles = [math.radians(25 + 10 * step) for step in range(32)]
    outer = [(8.2 * math.cos(a), 8.2 * math.sin(a)) for a in angles]
    inner = [(7.8 * math.cos(a), 7.8 * math.sin(a)) for a in reversed(angles)]
    line = midline((*outer, *inner), 1)
    assert line is not None
    assert line[0][1] < 0 < line[-1][1]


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


def test_the_curl_of_a_thin_hook_ends_on_its_outer_side() -> None:
    # A turn counts with its sign: the inner side of the curl turns the other way, against the
    # end. Counted without it, the end fell on the inner corner, 0.6 px away.
    angles = [math.radians(15 * step) for step in range(19)]
    outer = [(math.cos(a), math.sin(a)) for a in angles]
    inner = [(0.4 * math.cos(a), 0.4 * math.sin(a)) for a in reversed(angles)]
    line = midline((*outer, (8, -1), (8, -0.4), *inner), 1)
    assert line is not None
    assert min(line[0], line[-1]) == pytest.approx((1, 0))
