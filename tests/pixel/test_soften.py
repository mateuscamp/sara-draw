# SPDX-License-Identifier: GPL-3.0-only
from ai_draw.geometry.path import Path
from ai_draw.pixel.line import line_cells
from ai_draw.pixel.runs import Stretch
from ai_draw.pixel.soften import soften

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
