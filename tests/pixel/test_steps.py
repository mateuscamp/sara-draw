# SPDX-License-Identifier: GPL-3.0-only
from sara_draw.pixel.steps import Cell, even_out_steps

# rows "####....", "....#...", ".....##.", ".......#": steps of 4, 1, 2, 1 cells
JAGGED: list[Cell] = [(0, 0), (1, 0), (2, 0), (3, 0), (4, 1), (5, 2), (6, 2), (7, 3)]
# rows "####....", "....##..", "......#.", ".......#": steps of 4, 2, 1, 1
SMOOTH: list[Cell] = [(0, 0), (1, 0), (2, 0), (3, 0), (4, 1), (5, 1), (6, 2), (7, 3)]


def test_a_step_out_of_order_swaps_with_its_neighbor() -> None:
    assert even_out_steps(JAGGED, closed=False) == SMOOTH


def test_the_same_line_backwards_gets_the_mirror_fix() -> None:
    assert even_out_steps(JAGGED[::-1], closed=False) == SMOOTH[::-1]


def test_steps_already_in_order_stay() -> None:
    assert even_out_steps(SMOOTH, closed=False) == SMOOTH


def test_a_square_corner_is_not_a_step_to_move() -> None:
    square = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1)]
    assert even_out_steps(square, closed=True) == square


def from_runs(lengths: list[int]) -> list[Cell]:
    """A one-pixel line going right and down: a row run of each length, then a diagonal."""
    cells: list[Cell] = []
    x = 0
    for y, length in enumerate(lengths):
        cells.extend((x + i, y) for i in range(length))
        x += length
    return cells


def test_a_step_between_two_equal_ones_joins_its_kind_on_a_curve() -> None:
    # Regression (02/11): circles from radius 19 had steps like 4, 3, 2, 1, 2, 1, 1, the
    # wobble of a curve. The lone 2 sat between two 1s, a case left alone for straight lines.
    # Its kind is on one side only, and the other side goes on the other way (3 then 4).
    assert even_out_steps(from_runs([4, 3, 2, 1, 2, 1, 1, 1]), closed=False) == from_runs(
        [4, 3, 2, 2, 1, 1, 1, 1]
    )


def test_a_lone_step_far_from_its_kind_travels_back_to_it() -> None:
    assert even_out_steps(from_runs([4, 3, 2, 2, 1, 1, 2, 1, 1, 1]), closed=False) == from_runs(
        [4, 3, 2, 2, 2, 1, 1, 1, 1, 1]
    )


def test_the_rhythm_of_a_straight_line_stays() -> None:
    for lengths in ([2, 3, 2, 3, 2, 3, 2], [2, 2, 3, 2, 2, 3, 2, 2, 3, 2]):
        assert even_out_steps(from_runs(lengths), closed=False) == from_runs(lengths)


def test_steps_on_a_straight_side_keep_their_order() -> None:
    # A polygon of many sides turns less than a kept corner at each vertex, so its sides would
    # read as one curve and be sorted round; their cells are held (seen with a 12-gon, 02/11).
    lengths = [4, 3, 2, 1, 2, 1, 1, 1]
    side = from_runs(lengths)
    assert even_out_steps(side, closed=False, straight=set(side)) == side


# Rise and fall of a curve that bends both ways: the runs shorten, then lengthen.
BOTH_WAYS = [6, 3, 4, 2, 3, 2, 1, 1, 2, 1, 2, 2, 3, 2, 3, 3, 4]
ON_EACH_SIDE = [6, 4, 3, 3, 2, 2, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 4]


def bend_of(lengths: list[int], run: int) -> Cell:
    """The first cell of run ``run`` of ``from_runs(lengths)``."""
    return (sum(lengths[:run]), run)


def at_center(cell: Cell) -> dict[Cell, list[tuple[float, float]]]:
    """A bend at ``cell``, the path changing its way at the cell's center."""
    return {cell: [(cell[0] + 0.5, cell[1] + 0.5)]}


def test_a_curve_that_bends_both_ways_is_ordered_on_each_side_of_the_bend() -> None:
    # Regression (audit, 04/11): sorted as one curve, the steps left the line's place.
    bends = at_center(bend_of(BOTH_WAYS, 7))
    assert even_out_steps(from_runs(BOTH_WAYS), closed=False, bends=bends) == from_runs(
        ON_EACH_SIDE
    )


# The run at the bend differs from the next, so the side it goes to shows.
AT_THE_BEND = [5, 4, 3, 3, 1, 2, 2, 1, 2, 3, 4, 4, 5]
ORDERED_AT_THE_BEND = [5, 4, 3, 3, 1, 1, 2, 2, 2, 3, 4, 4, 5]


def test_the_run_at_a_bend_is_ordered_with_one_side() -> None:
    # Left out of both sides, a run stays where it was, and a step sticks out at the bend.
    bends = at_center(bend_of(AT_THE_BEND, 5))
    fixed = even_out_steps(from_runs(AT_THE_BEND), closed=False, bends=bends)
    assert fixed == from_runs(ORDERED_AT_THE_BEND)


def test_a_bend_cuts_its_run_at_the_end_nearer_its_place() -> None:
    # Regression (audit, 07/11): the cells' order chose the end, and a mirror turned it around.
    first = bend_of(AT_THE_BEND, 5)
    bends = {first: [(first[0] + 1.5, first[1] + 0.5)]}  # in the second and last cell of its run
    fixed = even_out_steps(from_runs(AT_THE_BEND), closed=False, bends=bends)
    assert fixed == from_runs([5, 4, 3, 3, 2, 1, 1, 2, 2, 3, 4, 4, 5])


def test_a_bend_halfway_along_its_run_cuts_the_same_in_a_mirror() -> None:
    # Regression (audit, 07/11): on a grid of half pixels a bend falls right between the ends of
    # its run, and the cells' order chose one, which a mirror turns around.
    line, first = from_runs(AT_THE_BEND), bend_of(AT_THE_BEND, 5)
    place = (first[0] + 1.0, first[1] + 0.5)  # between the two cells of its run
    fixed = even_out_steps(line, closed=False, bends={first: [place]})
    mirrored = even_out_steps(
        [(-1 - x, y) for x, y in line],
        closed=False,
        bends={(-1 - first[0], first[1]): [(-place[0], place[1])]},
    )
    assert [(-1 - x, y) for x, y in mirrored] == fixed


def test_a_bend_halfway_on_a_grid_of_tenths_cuts_the_same_in_a_mirror() -> None:
    # Regression (audit, 07/11): a tenth has no exact float, so the ends tied in the mirror and
    # missed by 1e-14 in the drawing, 5.200000000000012 against 5.19999999999999.
    line, width = from_runs(AT_THE_BEND), 100
    fixed = even_out_steps(line, closed=False, bends={(17, 5): [(17.1, 5.3)]})
    mirrored = even_out_steps(
        [(width - 1 - x, y) for x, y in line],
        closed=False,
        bends={(width - 18, 5): [(width - 17.1, 5.3)]},  # as far from both ends of its run
    )
    assert [(width - 1 - x, y) for x, y in mirrored] == fixed


def test_a_bend_a_hair_off_halfway_cuts_at_the_nearer_end() -> None:
    # Rounded to 1e-9 and no coarser: 0.002 px off halfway is a side, not a tie.
    bends = {(17, 5): [(17.098, 5.3)]}
    fixed = even_out_steps(from_runs(AT_THE_BEND), closed=False, bends=bends)
    assert fixed == from_runs(ORDERED_AT_THE_BEND)


def test_a_bend_halfway_along_its_run_cuts_the_same_from_both_ends() -> None:
    # A rule by the run's place in the line, not its cells, passes a mirror and fails here.
    line, first = from_runs(AT_THE_BEND), bend_of(AT_THE_BEND, 5)
    bends = {first: [(first[0] + 1.0, first[1] + 0.5)]}
    backwards = even_out_steps(line[::-1], closed=False, bends=bends)
    assert backwards == even_out_steps(line, closed=False, bends=bends)[::-1]


def test_a_bend_cuts_the_same_place_from_both_ends() -> None:
    bends = at_center(bend_of(AT_THE_BEND, 5))
    backwards = even_out_steps(from_runs(AT_THE_BEND)[::-1], closed=False, bends=bends)
    assert backwards == from_runs(ORDERED_AT_THE_BEND)[::-1]


def test_a_line_drawn_out_and_back_stays_one_line_across_a_bend() -> None:
    # Each way had put the cut on its own side of the run, and the line came out doubled.
    line = from_runs(AT_THE_BEND)
    bends = at_center(bend_of(AT_THE_BEND, 5))
    there_and_back = even_out_steps([*line, *line[-2:0:-1]], closed=True, bends=bends)
    assert set(there_and_back) == set(from_runs(ORDERED_AT_THE_BEND))


def test_a_bend_in_the_last_run_of_a_closed_line_cuts_at_its_seam() -> None:
    # Regression (found by a deliberate error, 06/11): the run after the last of a closed line is
    # its first, and the cut after the last run fell on no run at all. The line runs backwards
    # and starts right after the bend's run, so that run is the last one and the cut goes after.
    curve = from_runs(AT_THE_BEND)
    x_end, y_end = curve[-1]
    back = [(x_end, y) for y in range(y_end - 1, -1, -1)]
    loop = [*curve, *back, *((x, 0) for x in range(x_end - 1, 4, -1))][::-1]
    start = loop.index(bend_of(AT_THE_BEND, 4))
    fixed = even_out_steps(
        loop[start:] + loop[:start], closed=True, bends=at_center(bend_of(AT_THE_BEND, 5))
    )
    assert set(from_runs(ORDERED_AT_THE_BEND)) <= set(fixed)


def closed_curve(lengths: list[int]) -> list[Cell]:
    """The line of ``from_runs(lengths)``, and two straight sides back to its first run."""
    curve = from_runs(lengths)
    x_end, y_end = curve[-1]
    back = [(x_end, y) for y in range(y_end - 1, -1, -1)]
    return [*curve, *back, *((x, 0) for x in range(x_end - 1, lengths[0] - 1, -1))]


def test_a_closed_line_keeps_its_place_wherever_it_starts() -> None:
    # Regression (audit, 06/11): the line is rebuilt from its start, so a curve lying across the
    # start, once sorted, carried all the rest of the line away.
    loop = closed_curve([4, 3, 2, 1, 2, 1, 1, 1])
    expected = set(closed_curve([4, 3, 2, 2, 1, 1, 1, 1]))
    for start in range(len(loop)):
        fixed = even_out_steps(loop[start:] + loop[:start], closed=True)
        assert set(fixed) == expected, f"from {start}"


def test_a_cell_off_the_line_cuts_nothing() -> None:
    lengths = [4, 3, 2, 1, 2, 1, 1, 1]
    expected = from_runs([4, 3, 2, 2, 1, 1, 1, 1])
    assert even_out_steps(from_runs(lengths), closed=False, bends=at_center((99, 99))) == expected
