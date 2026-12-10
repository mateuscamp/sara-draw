# SPDX-License-Identifier: GPL-3.0-only
import re
import time
from collections.abc import Callable

import numpy as np
import pytest

from sara_draw.errors import SettingError
from sara_draw.grid.canvas import Color
from sara_draw.grid.rows import from_rows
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

INK: Color = (20, 20, 20, 255)
RED: Color = (200, 30, 30, 255)


def cells(*rows: str) -> Cells:
    return cells_of(from_rows(rows, {"#": INK}))


def transposed(*rows: str) -> tuple[str, ...]:
    return tuple("".join(column) for column in zip(*rows, strict=True))


def test_cells_of_takes_every_opaque_pixel_or_one_color() -> None:
    canvas = from_rows(["#r", ".."], {"#": INK, "r": RED})
    assert cells_of(canvas) == {(0, 0), (1, 0)}
    assert cells_of(canvas, RED) == {(1, 0)}


def test_orphan_is_a_pixel_with_no_neighbor_of_eight() -> None:
    assert orphans(cells("#....", "...##", ".....")) == 1
    assert orphans(cells("#.", ".#")) == 0


def test_components_join_by_eight_neighbors() -> None:
    assert components(cells("##..#", ".....", "#....")) == 3
    assert components(cells("#.", ".#")) == 1
    assert components(frozenset()) == 0


def test_clean_lines_have_no_l_corner() -> None:
    assert l_corners(cells("#..", ".#.", "..#")) == 0
    assert l_corners(cells("##....", "..##..", "....##")) == 0
    assert l_corners(cells("##", "##")) == 0


def test_l_corner_is_a_side_and_an_up_or_down_neighbor_without_the_diagonal() -> None:
    assert l_corners(cells("#.", "##")) == 1
    assert l_corners(cells("#..", "##.", ".##")) == 3


STEPS_2_2_3_2_2 = (
    "##...........",
    "..##.........",
    "....###......",
    ".......##....",
    ".........##..",
)


def test_even_steps_are_not_uneven() -> None:
    assert uneven_steps(cells("##......", "..##....", "....##..", "......##")) == 0


def test_a_step_that_breaks_the_rhythm_is_uneven() -> None:
    assert uneven_steps(cells(*STEPS_2_2_3_2_2)) == 1


def test_uneven_steps_reads_steep_lines_by_columns() -> None:
    assert uneven_steps(cells(*transposed(*STEPS_2_2_3_2_2))) == 1


def test_line_of_its_own_width_has_no_thickness_defect() -> None:
    assert thickness_defects(cells("####"), 1) == 0
    assert thickness_defects(cells("####", "####"), 2) == 0


def test_a_cell_whose_runs_across_are_shorter_than_the_width_is_too_thin() -> None:
    # (1, 0): its column is 1 pixel tall across a 2-pixel line that runs flat
    assert thickness_defects(cells("####", "#.##"), 2) == 1


def test_a_steep_stroke_staggered_row_by_row_keeps_its_width() -> None:
    assert thickness_defects(cells("##..", ".##.", "..##"), 2) == 0


def test_cells_inside_a_block_wider_than_the_width_are_too_thick() -> None:
    assert thickness_defects(cells("###", "###", "###"), 2) == 9
    assert thickness_defects(cells("##", "##"), 1) == 4
    assert thickness_defects(cells("##", "#."), 1) == 0


def test_symmetric_cells_have_their_mirror() -> None:
    assert asymmetric_cells(cells("#..#"), mirror_x=2.0) == 0
    assert asymmetric_cells(cells("#...", "...."), mirror_x=2.0) == 1


def test_asymmetry_adds_both_axes() -> None:
    assert asymmetric_cells(cells("#.", ".."), mirror_x=1.0, mirror_y=1.0) == 2


def test_mirror_must_fall_on_a_pixel_edge_or_center() -> None:
    with pytest.raises(ValueError, match="mirror"):
        _ = asymmetric_cells(cells("#"), mirror_x=1.25)


def test_a_steady_stroke_does_not_wobble() -> None:
    assert wobble(cells("##....", ".##...", "..##..", "...##."), 2) == 0
    assert wobble(cells("######", "######"), 2) == 0


def test_a_stroke_whose_width_swings_back_and_forth_wobbles() -> None:
    assert wobble(cells("###...", ".##...", ".###..", "..##..", "..###."), 2) == 3


def test_steps_that_swing_along_a_one_pixel_line_wobble() -> None:
    assert wobble(cells("##.....", "..#....", "...##.."), 1) == 1


def test_a_sawtooth_that_turns_back_at_every_step_wobbles() -> None:
    # Regression (audit, 04/11): ending the reading at every turn hid it, 5 before and 0 after.
    assert wobble(cells(".#.#.#.", "#.#.#.#", "#.#.#.#"), 1) == 5


def test_a_one_pixel_tip_between_steps_of_two_is_not_a_wobble() -> None:
    # Regression (02/11): the reading ran through the tip, 2, 1, 2, where the line turns back.
    # The midpoint ellipse and Zingl's draw the tip of an ellipse 2 by 6 just like this.
    tip = cells("..#..", ".#.#.", ".#.#.", "#...#", "#...#", ".#.#.", ".#.#.", "..#..")
    assert wobble(tip, 1) == 0


def test_a_bump_two_pixels_long_on_the_edge_of_a_two_pixel_stroke_is_an_edge_bump() -> None:
    # The gap of 06/12: wobble reads 2, 3, 3, 2 as no swing, and thickness finds no block of 3.
    bumped = cells("....##....", "##########", "##########")
    assert (wobble(bumped, 2), thickness_defects(bumped, 2)) == (0, 0)
    assert edge_bumps(bumped, 2) == 1


def test_a_clean_stroke_near_the_diagonal_has_no_edge_bump() -> None:
    # Its columns read 1, 2, 3, 3, 2, 1, but they lie along the stroke: across it, every row is 2.
    staggered = cells("##....", ".##...", "..##..", "..##..", "...##.", "....##")
    assert edge_bumps(staggered, 2) == 0
    assert edge_bumps(cells("##..", "###.", ".###", "..##"), 2) == 0


def test_a_swell_counts_only_between_runs_that_lie_across_the_stroke_in_every_cell() -> None:
    # A run of width + 1 is still across: these two rows of 3 are a stroke near the diagonal.
    assert edge_bumps(cells("###.", ".###"), 2) == 0
    # Column 7, right after the swell, ends on a row 3 long: the stroke does not run flat there.
    assert edge_bumps(cells("#######...", "##########", ".....###.."), 2) == 0


def bar_with_bump(width: int, length: int) -> Cells:
    bump = "...." + "#" * length + "...."
    return cells(bump, *["#" * len(bump)] * width)


@pytest.mark.parametrize(
    ("width", "length", "counted"),
    [(2, 1, 0), (2, 2, 1), (2, 3, 0), (3, 1, 0), (3, 2, 1), (3, 3, 1), (3, 4, 0), (4, 4, 1)],
)
def test_an_edge_bump_is_two_pixels_long_to_as_long_as_the_stroke_is_wide(
    width: int, length: int, counted: int
) -> None:
    # One pixel of it is a wobble, and past the width the block that thickness_defects counts.
    assert edge_bumps(bar_with_bump(width, length), width) == counted


def test_an_edge_bump_counts_on_either_edge_and_on_a_steep_stroke() -> None:
    bumped = ("....##....", "##########", "##########")
    assert edge_bumps(cells(*bumped[::-1]), 2) == 1
    assert edge_bumps(cells(*transposed(*bumped)), 2) == 1


def test_an_edge_that_steps_before_the_other_is_an_edge_bump() -> None:
    assert edge_bumps(cells("#####.....", "##########", ".....#####"), 2) == 0
    assert edge_bumps(cells("#######...", "##########", ".....#####"), 2) == 1


def test_a_stroke_that_thins_and_comes_back_is_not_an_edge_bump() -> None:
    notched = cells("##########", "####..####")
    assert (edge_bumps(notched, 2), thickness_defects(notched, 2)) == (0, 2)


def test_every_edge_bump_of_a_stroke_is_counted() -> None:
    # Audit (09/12): no test expected more than 1, and a count that stopped at 1 passed them all.
    assert edge_bumps(cells("..##..##...", "###########", "###########"), 2) == 2
    # One on each edge, the second after the first is over.
    assert edge_bumps(cells("..##.......", "###########", "###########", "......##..."), 2) == 2


def test_an_edge_bump_on_each_arm_of_a_corner_is_counted() -> None:
    # The flat arm is read by columns and the upright one by rows: one bump in each reading.
    corner = cells(
        "...##........",
        "############.",
        "############.",
        "..........##.",
        "..........##.",
        "..........###",
        "..........###",
        "..........##.",
        "..........##.",
    )
    assert edge_bumps(corner, 2) == 2


def test_a_run_two_cells_past_the_width_already_runs_along_the_reading() -> None:
    # The columns beside the bump lie on rows 4 long, one over the width + 1 that is still across.
    assert edge_bumps(cells(".##.", "####", "####"), 2) == 1


def test_a_width_that_changes_and_does_not_come_back_is_not_an_edge_bump() -> None:
    assert edge_bumps(cells("......##", "########", "########"), 2) == 0
    assert edge_bumps(cells("##......", "########", "########"), 2) == 0
    assert edge_bumps(cells("...##...", "########", "#####..."), 2) == 0


def test_a_stub_two_pixels_tall_is_a_branch_not_an_edge_bump() -> None:
    assert edge_bumps(cells("....##....", "....##....", "##########", "##########"), 2) == 0


@pytest.mark.parametrize("width", [1, 0, -5, True, 2.5])
def test_edge_bumps_refuses_a_width_that_is_not_an_integer_from_two_on(width: float) -> None:
    # Audit (09/12): at 1 the swell would last 2 lines to 1, and every drawing answered 0, as a
    # clean one does; True and 2.5 went through the same way.
    bumped = cells("..##..", "######", "######")
    with pytest.raises(SettingError, match=re.escape(f"width={width!r}, expected an integer >= 2")):
        _ = edge_bumps(bumped, width)  # pyright: ignore[reportArgumentType]  # motivo: the bad value is the point


def test_edge_bumps_takes_a_numpy_integer_as_wobble_and_thickness_do() -> None:
    # Review R1 (09/12): np.int64(2) was refused as not an integer; the other two took it.
    bumped = cells("..##..", "######", "######")
    width = np.int64(2)
    assert edge_bumps(bumped, width) == 1  # pyright: ignore[reportArgumentType]  # motivo: the numpy integer is the point


# The edge needs flanks longer than width + 1 = 128 to run along; the thickness only a bar.
LONG_BUMPED_BAR = frozenset((x, y) for x in range(300) for y in range(1, 4)) | {(150, 0), (151, 0)}


@pytest.mark.parametrize(
    ("detector", "drawing", "small", "same"),
    [
        (thickness_defects, cells("######", "######"), np.uint8(255), 255),
        (edge_bumps, LONG_BUMPED_BAR, np.int8(127), 127),
        (wobble, cells("###", "##.", "###", "##.", "###"), np.uint8(255), 255),
    ],
)
def test_a_small_numpy_width_counts_as_the_python_int_it_holds(
    detector: Callable[[Cells, int], int], drawing: Cells, small: np.uint8 | np.int8, same: int
) -> None:
    # Audit A5 (09/12): width + 1 wrapped around in the numpy type, and 255 counted 0. The gate
    # turns numpy's overflow warning into an error; off here, so the count itself is compared.
    with np.errstate(over="ignore"):
        assert detector(drawing, small) == detector(drawing, same)  # pyright: ignore[reportArgumentType]  # motivo: the numpy integer is the point


@pytest.mark.parametrize("width", [0, -5])
def test_wobble_refuses_a_width_below_one(width: int) -> None:
    # Regression (audit B8, 02/11): wobble answered 0 where thickness_defects refuses the width.
    with pytest.raises(SettingError, match="expected an integer >= 1"):
        _ = wobble(cells("##"), width)


def test_components_of_many_loose_pixels_take_linear_time() -> None:
    # Regression (audit B4, 02/11): each new piece recounted the labels, 5.8 s for 40,000.
    loose = frozenset((2 * x, 2 * y) for x in range(200) for y in range(200))
    start = time.perf_counter()
    count = components(loose)
    elapsed = time.perf_counter() - start
    assert count == 40_000
    assert elapsed < 0.5


CLEAN_CIRCLE = (
    ".....######.....",
    "...##......##...",
    "..#..........#..",
    ".#............#.",
    ".#............#.",
    "#..............#",
    "#..............#",
    "#..............#",
    "#..............#",
    "#..............#",
    "#..............#",
    ".#............#.",
    ".#............#.",
    "..#..........#..",
    "...##......##...",
    ".....######.....",
)


def test_a_circle_whose_steps_change_gently_has_no_abrupt_step() -> None:
    assert abrupt_steps(cells(*CLEAN_CIRCLE)) == 0


def test_a_step_more_than_twice_the_next_on_a_curve_is_abrupt() -> None:
    # The octagon look of a large circle: a long flat top, then short steps at once.
    assert abrupt_steps(cells("#########...", ".........##.", "...........#")) == 1


def test_the_top_of_a_round_shape_counts_half_its_length() -> None:
    # The top is shared by both sides: 10 is 5 per side, abrupt against 1; 4 is 2, gentle.
    assert abrupt_steps(cells(".##########.", "#..........#")) == 2
    assert abrupt_steps(cells(".####.", "#....#")) == 0


def test_corners_and_straight_lines_have_no_abrupt_step() -> None:
    assert abrupt_steps(cells("#########", "#.......#", "#########")) == 0
    assert abrupt_steps(cells("###......", "...###...", "......###")) == 0


TOP_ROW = ((0.0, 0.5), (8.0, 0.5))


def test_a_cell_far_from_its_line_strays() -> None:
    assert stray_cells(cells("........", "........", "##......"), TOP_ROW) == 2


def test_a_cell_a_pixel_and_a_half_from_its_line_does_not_stray() -> None:
    # Sorting steps moves a wide circle off its path with no defect to show: r 100 reaches 1.37.
    assert stray_cells(cells("........", "##......"), ((0.0, 0.0), (8.0, 0.0))) == 0


def test_a_cell_just_past_a_pixel_and_a_half_strays() -> None:
    assert stray_cells(cells("........", "##......"), ((0.0, -0.01), (8.0, -0.01))) == 2


def test_a_cell_on_its_line_or_a_pixel_from_it_does_not_stray() -> None:
    assert stray_cells(cells("########"), TOP_ROW) == 0
    assert stray_cells(cells("........", "########"), TOP_ROW) == 0


def test_only_the_stray_detector_sees_a_clean_line_out_of_place() -> None:
    moved = cells("........", "........", "###.....", "...###..")
    clean = (l_corners(moved), wobble(moved, 1), abrupt_steps(moved), orphans(moved))
    assert (clean, stray_cells(moved, TOP_ROW)) == ((0, 0, 0, 0), 6)


def test_stray_cells_refuses_a_line_with_no_points() -> None:
    with pytest.raises(SettingError, match="line"):
        _ = stray_cells(cells("#"), ())
