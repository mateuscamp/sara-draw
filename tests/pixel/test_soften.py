# SPDX-License-Identifier: GPL-3.0-only
from sara_draw.geometry.path import Path, polygon
from sara_draw.grid.canvas import Canvas, Color
from sara_draw.pixel.defects import cells_of
from sara_draw.pixel.fill import fill
from sara_draw.pixel.line import line_cells
from sara_draw.pixel.runs import Stretch
from sara_draw.pixel.soften import soften
from sara_draw.pixel.stroke import stroke

INK: Color = (20, 20, 20, 255)


def test_a_run_over_twice_its_neighbor_passes_it_steps_until_neither_is() -> None:
    # Six cells next to one read as an abrupt step; passing two cells leaves four and three.
    flat = Stretch([[], [(1, 0)] * 5, [], []], [(1, 1)] * 3, closed=False)
    _ = soften(flat, [False] * 4)
    assert [len(run) + 1 for run in flat.runs] == [1, 4, 3, 1]


# A line that crosses itself: run 2 goes back to the left between diagonals that go right.
BACK_RUNS = [[], [(1, 0)], [(-1, 0), (-1, 0)], [], [(0, -1)], [(0, -1)], []]
BACK_DIAGONALS = [(1, 1), (1, 1), (1, 1), (1, 1), (1, -1), (-1, 1)]


def test_a_run_that_goes_back_against_its_diagonals_keeps_its_steps() -> None:
    # Regression (audit, 03/12): it read as 3 cells next to 1 and was asked for a step to the
    # right, which it does not have; list.remove raised a bare ValueError.
    stretch = Stretch([list(run) for run in BACK_RUNS], list(BACK_DIAGONALS), closed=False)
    _ = soften(stretch, [False] * len(BACK_RUNS))
    assert stretch.runs[2] == [(-1, 0), (-1, 0)]


def test_a_line_that_crosses_itself_is_drawn_through_its_ends() -> None:
    points = [(16.5, 16), (19.5, 18), (17, 18.5), (19, 20.5), (21, 17.5), (19.5, 19)]
    path = Path().move_to(*points[0])
    for point in points[1:]:
        path = path.line_to(*point)
    assert {(16, 16), (19, 19)} <= line_cells(path)


# A closed contour that crosses itself, found by the audit of 06/12.
CROSSED_LOOP = [
    *((15, 16.75), (16.75, 18), (15.5, 18), (16.5, 20)),
    *((16, 17), (17.25, 18.75), (22, 19.75), (21, 18.75)),
]


def test_a_closed_line_that_crosses_itself_is_stroked_and_filled() -> None:
    # Regression (audit, 06/12): the tests above use open lines, and skipping the check on closed
    # ones passed them all, while this contour raised in line, stroke and fill again.
    path = polygon(CROSSED_LOOP)
    thin, wide, filled = Canvas(30, 30), Canvas(30, 30), Canvas(30, 30)
    stroke(thin, path, INK, 1)
    stroke(wide, path, INK, 2)
    fill(filled, path, INK)
    assert cells_of(thin) == line_cells(path)
    assert cells_of(thin) <= cells_of(wide)
    assert cells_of(filled)
