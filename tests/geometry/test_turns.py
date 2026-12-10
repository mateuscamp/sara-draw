# SPDX-License-Identifier: GPL-3.0-only
import math

from hypothesis import example, given
from hypothesis import strategies as st

from bench_cases import flower
from sara_draw.geometry.path import Path, Point, ellipse
from sara_draw.geometry.turns import inflections

# Turns right at (2, 0) and left at (3, 1): one change of way, between those two points.
S_BEND: list[Point] = [(0, 0), (2, 0), (3, 1), (5, 1)]


def test_a_path_that_turns_one_way_has_no_inflection() -> None:
    assert inflections([(0, 0), (2, 0), (3, 1), (3, 3)], closed=False) == []


def test_a_path_that_starts_turning_the_other_way_has_one_between_those_points() -> None:
    assert inflections(S_BEND, closed=False) == [(1, 2)]


def test_a_straight_stretch_between_two_turns_puts_the_inflection_in_its_middle() -> None:
    bend = [(0.0, 0.0), (2.0, 0.0), (3.0, 1.0), (4.0, 2.0), (5.0, 3.0), (7.0, 3.0)]
    assert inflections(bend, closed=False) == [(2, 3)]
    assert inflections(bend[:4] + bend[5:], closed=False) == [(2, 2)]


def test_a_circle_has_no_inflection_from_any_start() -> None:
    points = ellipse(20, 20, 15).contours()[0].points
    assert inflections(points, closed=True) == []
    assert inflections(points[7:] + points[:7], closed=True) == []


def test_a_closed_shape_is_read_across_its_seam() -> None:
    # A square with a dent in one side: two changes of way, one at each end of the dent.
    dented: list[Point] = [(0, 0), (4, 0), (4, 4), (2, 3), (0, 4)]
    for start in range(len(dented)):
        assert len(inflections(dented[start:] + dented[:start], closed=True)) == 2, f"from {start}"


def test_a_cubic_with_opposite_controls_has_one_inflection_at_its_middle() -> None:
    points = Path().move_to(0, 0).cubic_to(10, 20, 20, -20, 30, 0).contours()[0].points
    found = inflections(points, closed=False)
    assert len(found) == 1
    assert all(math.isclose(points[index][0], 15, abs_tol=1) for index in found[0])


def test_a_straight_line_and_a_turn_back_have_no_way_to_turn() -> None:
    assert inflections([(0, 0), (1, 1), (2, 2), (3, 3)], closed=False) == []
    assert inflections([(0, 0), (4, 0), (2, 0), (6, 0)], closed=False) == []


def test_a_repeated_point_turns_no_way() -> None:
    assert inflections([(0, 0), (2, 0), (2, 0), (3, 1)], closed=False) == []


def test_float_noise_on_a_straight_line_is_no_turn() -> None:
    noisy = [(0.0, 0.0), (1.0, 1e-15), (2.0, -1e-15), (3.0, 1e-15), (4.0, 0.0)]
    assert inflections(noisy, closed=False) == []


def rounded_circle(decimals: int) -> list[Point]:
    """About one point per pixel: rounding moves a point by more than the circle turns there."""
    count = 251
    angles = [index / count * math.tau for index in range(count)]
    return [
        (round(45.3 + 40 * math.cos(a), decimals), round(45.3 + 40 * math.sin(a), decimals))
        for a in angles
    ]


def test_the_rounding_of_a_curve_is_no_inflection() -> None:
    # Regression (audit, 06/11): read point by point, the noise turned both ways all around.
    points = rounded_circle(1)
    assert inflections(points, closed=True) == []
    assert inflections(points, closed=False) == []


def test_the_rounding_of_a_closed_curve_is_no_inflection_from_any_start() -> None:
    points = rounded_circle(1)
    for start in range(0, len(points), 17):
        assert inflections(points[start:] + points[:start], closed=True) == [], f"from {start}"


def test_a_stretch_counts_only_on_the_side_it_turns_away_from() -> None:
    # A wide circle on a grid of quarters of a pixel: a stretch of noise that turns the wrong way
    # can last long enough to leave its chord by a quarter of a pixel, toward the circle's side.
    count = 502
    angles = [index / count * math.tau for index in range(count)]
    points = [
        (round((86.3 + 80 * math.cos(a)) * 4) / 4, round((86.3 + 80 * math.sin(a)) * 4) / 4)
        for a in angles
    ]
    assert inflections(points, closed=True) == []


def test_a_circle_rounded_to_whole_pixels_reads_the_same_backwards_and_in_a_mirror() -> None:
    # Its noise turns both ways in runs of curves that swell alike: which go, and where a run of
    # an even count keeps its cut, must not depend on how the circle is drawn (audit, 07/11).
    count = 71
    angles = [index / count * math.tau for index in range(count)]
    points: list[Point] = [
        (round(17 + 14 * math.cos(a)), round(17 + 14 * math.sin(a))) for a in angles
    ]
    last = count - 1
    forward = sorted(inflections(points, closed=True))
    backward = sorted(
        ((last - b) % count, (last - a) % count) for a, b in inflections(points[::-1], closed=True)
    )
    mirrored = sorted(inflections([(-x, y) for x, y in points], closed=True))
    assert forward == backward == mirrored


def test_a_convex_shape_with_a_point_doubled_by_noise_has_no_inflection() -> None:
    # The doubled point made curves that swell nothing, which the shorter chord ordered; the two
    # points now turn as one (audit, 07/11). A curve on the side it turns toward is no bend.
    pentagon: list[Point] = [
        (7.72, 6.24),
        (10.55, 15.9),
        (12.37, 18.34),
        (12.37 - 4e-15, 18.34 - 4e-15),
        (11.93, 18.71),
    ]
    assert inflections(pentagon, closed=True) == []


def test_a_seam_doubled_by_float_noise_reads_the_same_wherever_the_shape_is() -> None:
    # Regression (audit, 07/11): this flower's last point lands 1e-14 from its first, and the way
    # read between them is noise: drawn 45 pixels lower, its bend moved half a point along.
    points = flower(3, 12.2566, 0.28763, 22.2647, 2.70642).contours()[0].points
    high, low = (inflections([(x, y + down) for x, y in points], closed=True) for down in (3.3, 45))
    assert high == low


def test_two_points_a_float_s_noise_apart_turn_as_one_anywhere_along_the_path() -> None:
    # The same flower, started halfway round: its two points that close lie inside the path.
    points = flower(3, 12.2566, 0.28763, 22.2647, 2.70642).contours()[0].points
    inside = points[50:] + points[:50]
    high, low = (inflections([(x, y + down) for x, y in inside], closed=True) for down in (3.3, 45))
    assert high == low


def test_a_circle_rounded_to_whole_pixels_reads_the_same_moved() -> None:
    # Its curves swell alike but for a float's noise, which a move changes: rounded like a turn,
    # the swell leaves the noise out of which curve goes first (audit, 07/11).
    count = 72
    angles = [index / count * math.tau for index in range(count)]
    points: list[Point] = [
        (round(60.25 + 15 * math.cos(a)), round(60.25 + 15 * math.sin(a))) for a in angles
    ]
    moved = [(x + 45.3, y + 17.1) for x, y in points]
    assert inflections(points, closed=True) == inflections(moved, closed=True)


def test_a_curve_that_turns_a_little_at_each_point_still_changes_its_way() -> None:
    # A wave 1 px tall and 400 px long, a point every eighth of a pixel: each turns a sine of
    # 3.1e-5 at most, real and not noise. Rounded to 1e-3 or 1e-4, every turn read as straight.
    points = [(x / 8, math.sin(x / 8 * math.tau / 400)) for x in range(3201)]
    assert inflections(points, closed=False) == [(1600, 1600)]


def test_curves_that_swell_alike_go_at_once_whatever_their_chords() -> None:
    # The middle two swell 0.17 px, too little to show, along chords of 2.24 and 2.80. Shorter
    # first, the cut went to one end of the pair; at once, the pair keeps its middle cut. On a
    # grid of half pixels, an S cut that way had 17 cells over 1.5 px off its path (audit, 07/11).
    path: list[Point] = [(0.5, 0.5), (1.75, -1.5), (3, -0.5), (5.75, 0.5), (8, 2), (13.75, 2)]
    assert inflections(path, closed=False) == [(2, 3)]


def swell(height: float) -> list[Point]:
    """A path that turns one way, the other at (2, ``height``), then back: half of it shows."""
    return [(-2, 1), (0, 0), (2, height), (4, 0), (6, 1)]


def test_a_stretch_a_quarter_of_a_pixel_off_its_chord_is_a_bend() -> None:
    assert inflections(swell(0.5), closed=False) == [(1, 2), (2, 3)]


def test_a_stretch_closer_to_its_chord_than_that_is_no_bend() -> None:
    assert inflections(swell(0.49), closed=False) == []


def test_noise_beside_an_inflection_leaves_that_one_inflection() -> None:
    wiggly = [(0.0, 0.0), (4.0, 0.0), (5.0, 1.0), (6.0, 2.05), (7.0, 3.0), (8.0, 4.0), (12.0, 4.0)]
    assert len(inflections(wiggly, closed=False)) == 1


def test_a_curve_that_barely_turns_back_at_an_end_has_no_inflection() -> None:
    hook: list[Point] = [(0, 0), (5, 0), (8, 3), (8, 7), (8.1, 8)]
    assert inflections(hook, closed=False) == []
    assert inflections(hook[::-1], closed=False) == []


def test_a_figure_of_eight_changes_way_where_it_crosses_itself() -> None:
    # Each loop starts and ends at the same place: there is no line between them to swell from.
    eight: list[Point] = [(0, 0), (2, -1), (4, 0), (2, 1), (0, 0), (-2, -1), (-4, 0), (-2, 1)]
    assert len(inflections(eight, closed=True)) == 2


def test_float_noise_in_a_straight_stretch_leaves_the_inflection_in_its_middle() -> None:
    # Without the rounding in _way, the joints of a wave moved their cut by a pixel (07/11).
    noisy = [(0.0, 0.0), (2.0, 0.0), (3.0, 1.0 + 1e-14), (4.0, 2.0), (5.0, 3.0), (7.0, 3.0)]
    assert inflections(noisy, closed=False) == [(2, 3)]


def test_too_few_points_have_no_inflection() -> None:
    assert inflections([], closed=True) == []
    assert inflections([(0, 0)], closed=True) == []
    assert inflections([(0, 0), (1, 1)], closed=True) == []
    assert inflections([(0, 0), (1, 1)], closed=False) == []


_COORDINATE = st.integers(0, 40).map(float)


@given(st.lists(st.tuples(_COORDINATE, _COORDINATE), min_size=3, max_size=12))
@example([(0.0, 2.0), (0.0, 1.0), (0.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
def test_a_path_drawn_backwards_has_the_same_inflections(points: list[Point]) -> None:
    # Property (ADR-0006): the two sides of a pixel line must not depend on how it was drawn.
    last = len(points) - 1
    forward = inflections(points, closed=False)
    backward = inflections(points[::-1], closed=False)
    assert sorted(forward) == sorted((last - second, last - first) for first, second in backward)


@given(
    st.lists(st.tuples(_COORDINATE, _COORDINATE), min_size=3, max_size=12),
    st.integers(0, 11),
)
def test_a_closed_path_has_the_same_inflections_from_any_start(
    points: list[Point], start: int
) -> None:
    # Property (ADR-0006): a closed path has no first point, and no noise to drop first either.
    count = len(points)
    start %= count
    moved = inflections(points[start:] + points[:start], closed=True)
    found = inflections(points, closed=True)
    assert sorted(found) == sorted(
        ((first + start) % count, (second + start) % count) for first, second in moved
    )


_FRACTION = st.integers(0, 2000).map(lambda thousandths: thousandths / 100)


@given(
    st.lists(st.tuples(_FRACTION, _FRACTION), min_size=3, max_size=9),
    st.integers(0, 8),
    st.sampled_from([1e-14, -3e-15, 1e-13]),
)
@example([(0.0, 6.97), (0.04, 6.16), (2.93, 0.0), (0.0, 0.0)], 1, -3e-15)
def test_a_point_doubled_by_float_noise_reads_the_same_backwards_and_in_a_mirror(
    points: list[Point], at: int, nudge: float
) -> None:
    # Property (ADR-0006): two points a float's noise apart turned the path any way at all, a
    # curve that swells nothing, whose order hung on how the path is drawn; now they turn as one
    # (audit, 07/11). Flattened curves meet that way where one segment ends.
    at %= len(points)
    x, y = points[at]
    noisy = [*points[: at + 1], (x + nudge, y + nudge), *points[at + 1 :]]
    last = len(noisy) - 1
    forward = sorted(inflections(noisy, closed=False))
    backward = sorted((last - b, last - a) for a, b in inflections(noisy[::-1], closed=False))
    mirrored = sorted(inflections([(-x, y) for x, y in noisy], closed=False))
    assert forward == backward == mirrored


@given(
    st.lists(st.tuples(_FRACTION, _FRACTION), min_size=3, max_size=9),
    st.sampled_from([1e-14, -3e-15, 1e-13]),
    st.sampled_from([3.3, 45.0, 100.0]),
)
@example([(0.0, 0.0), (0.25, 0.0), (0.0, 0.01), (0.25, 0.0)], -3e-15, 45.0)
@example([(0.01, 0.5), (0.01, 0.0), (0.0, 0.5), (0.0, 0.0)], 1e-14, 45.0)
def test_a_seam_doubled_by_float_noise_reads_the_same_moved_down(
    points: list[Point], nudge: float, down: float
) -> None:
    # Property (ADR-0006): moved, the last point of a closed path lands a float's noise from its
    # first, or right on it; either way the seam turns as one point (audit, 07/11).
    x, y = points[0]
    noisy = [*points, (x + nudge, y + nudge)]
    moved = [(x, y + down) for x, y in noisy]
    assert inflections(noisy, closed=True) == inflections(moved, closed=True)
