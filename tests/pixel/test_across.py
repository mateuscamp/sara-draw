# SPDX-License-Identifier: GPL-3.0-only
from sara_draw.grid.canvas import Color
from sara_draw.grid.rows import from_rows
from sara_draw.pixel.across import Cells, across_runs, chains, run_lengths, runs_of
from sara_draw.pixel.defects import cells_of

INK: Color = (20, 20, 20, 255)


def cells(*rows: str) -> Cells:
    return cells_of(from_rows(rows, {"#": INK}))


def test_positions_in_a_row_make_one_run_and_a_gap_starts_another() -> None:
    assert runs_of([3, 1, 2, 5]) == [(1, 3), (5, 5)]


def test_a_run_longer_than_the_longest_is_not_across_the_stroke() -> None:
    bar = cells("####", "##..")
    assert across_runs(bar, by_rows=True, longest=3) == {0: [], 1: [(0, 1)]}
    assert across_runs(bar, by_rows=True, longest=4) == {0: [(0, 3)], 1: [(0, 1)]}


def test_across_runs_read_columns_too() -> None:
    bar = cells("####", "##..")
    by_column = across_runs(bar, by_rows=False, longest=2)
    assert by_column == {0: [(0, 1)], 1: [(0, 1)], 2: [(0, 0)], 3: [(0, 0)]}


def test_a_chain_follows_the_runs_that_touch_from_line_to_line_with_their_lines() -> None:
    # The second run starts corner to corner from the first: a staggered stroke is one chain.
    steep = cells("##...", "..##.", "..###")
    assert chains(across_runs(steep, by_rows=True, longest=3)) == [
        [(0, (0, 1)), (1, (2, 3)), (2, (2, 4))]
    ]


def test_a_chain_ends_where_a_run_has_two_runs_after_it() -> None:
    fork = cells(".##.", "#..#")
    assert chains(across_runs(fork, by_rows=True, longest=2)) == [
        [(0, (1, 2))],
        [(1, (0, 0))],
        [(1, (3, 3))],
    ]


def test_a_chain_ends_where_two_runs_meet_in_one() -> None:
    join = cells("#..#", ".##.")
    assert chains(across_runs(join, by_rows=True, longest=2)) == [
        [(0, (0, 0))],
        [(0, (3, 3))],
        [(1, (1, 2))],
    ]


def test_a_chain_does_not_jump_a_line_with_no_run_across() -> None:
    # Row 1 is longer than the stroke is wide: the runs above and below it are two chains.
    crossed = cells("##...", "#####", "##...")
    assert chains(across_runs(crossed, by_rows=True, longest=2)) == [[(0, (0, 1))], [(2, (0, 1))]]


def test_a_chain_does_not_jump_an_empty_line() -> None:
    apart = frozenset({(0, 0), (0, 2)})
    assert chains(across_runs(apart, by_rows=True, longest=2)) == [[(0, (0, 0))], [(2, (0, 0))]]


def test_every_cell_knows_the_length_of_its_run_each_way() -> None:
    bar = cells("###", "#..")
    assert run_lengths(bar, by_rows=True) == {(0, 0): 3, (1, 0): 3, (2, 0): 3, (0, 1): 1}
    assert run_lengths(bar, by_rows=False) == {(0, 0): 2, (0, 1): 2, (1, 0): 1, (2, 0): 1}
