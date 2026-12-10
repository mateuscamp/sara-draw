# SPDX-License-Identifier: GPL-3.0-only
from sara_draw.pixel.runs import Stretch, slope

RIGHT, DOWN, LEFT = (1, 0), (0, 1), (-1, 0)


def test_the_slope_of_a_run_is_its_rise_over_its_cells() -> None:
    assert (slope([RIGHT, RIGHT]), slope([DOWN, DOWN]), slope([])) == (1 / 3, 3.0, 1.0)


def test_a_run_that_mixes_ways_has_no_slope() -> None:
    assert slope([RIGHT, DOWN]) is None


def test_an_open_line_has_no_diagonal_before_its_first_run() -> None:
    stretch = Stretch([[], [RIGHT], []], [(1, 1), (1, -1)], closed=False)
    assert stretch.diagonal_before(0) is None
    assert stretch.diagonal_before(2) == (1, -1)


def test_a_closed_line_reads_its_last_diagonal_before_its_first_run() -> None:
    stretch = Stretch([[], [RIGHT]], [(1, 1), (-1, -1)], closed=True)
    assert stretch.diagonal_before(0) == (-1, -1)


def test_the_ends_of_an_open_line_have_no_two_neighbors() -> None:
    stretch = Stretch([[], [RIGHT], []], [(1, 1), (1, 1)], closed=False)
    assert stretch.neighbors(1) == (0, 2)
    assert stretch.neighbors(0) is None
    assert stretch.neighbors(2) is None


def test_a_closed_line_wraps_around_for_neighbors() -> None:
    stretch = Stretch([[], [RIGHT], [DOWN]], [(1, 1), (1, 1), (-1, -1)], closed=True)
    assert stretch.neighbors(0) == (2, 1)


def test_a_run_fits_a_diagonal_that_goes_its_way() -> None:
    stretch = Stretch([], [], closed=False)
    assert stretch.fits([RIGHT, RIGHT], (1, 1))
    assert stretch.fits([DOWN], (-1, 1))
    assert not stretch.fits([LEFT], (1, 1))


def test_two_plain_runs_between_three_equal_diagonals_can_swap() -> None:
    stretch = Stretch([[], [RIGHT], [RIGHT, RIGHT], []], [(1, 1)] * 3, closed=False)
    assert stretch.swappable(1, 2)


def test_runs_across_a_turn_or_against_their_diagonals_cannot_swap() -> None:
    turned = Stretch([[], [RIGHT], [RIGHT, RIGHT], []], [(1, 1), (1, 1), (1, -1)], closed=False)
    backward = Stretch([[], [RIGHT], [LEFT, LEFT], []], [(1, 1)] * 3, closed=False)
    assert not turned.swappable(1, 2)
    assert not backward.swappable(1, 2)


def test_a_run_that_mixes_ways_cannot_swap() -> None:
    # Audit (06/12): its two steps both go the diagonal's way, so only its slope tells it apart.
    mixed = Stretch([[], [RIGHT, DOWN], [RIGHT, RIGHT], []], [(1, 1)] * 3, closed=False)
    assert not mixed.swappable(1, 2)
