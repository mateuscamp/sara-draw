# SPDX-License-Identifier: GPL-3.0-only
import math
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pytest

from sara_draw.errors import CanvasError, SettingError
from sara_draw.grid.canvas import CLEAR, Canvas, Color
from sara_draw.grid.rows import from_rows, to_rows

RED: Color = (255, 0, 0, 255)
BLUE: Color = (0, 0, 255, 255)
LEGEND = {"#": RED}


def test_new_canvas_is_transparent_with_rows_first() -> None:
    canvas = Canvas(3, 2)
    assert (canvas.width, canvas.height) == (3, 2)
    assert canvas.pixels.shape == (2, 3, 4)
    assert canvas.color_at(2, 1) == CLEAR


@pytest.mark.parametrize(("width", "height"), [(0, 1), (1, -2)])
def test_canvas_needs_positive_size(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="expected positive"):
        _ = Canvas(width, height)


@pytest.mark.parametrize(("width", "height"), [(2.5, 4), (4, 2.5)])
def test_canvas_refuses_a_size_that_is_not_whole(width: float, height: float) -> None:
    # Regression (06/12): 5 / 2 reached numpy and raised a bare TypeError.
    with pytest.raises(CanvasError, match="expected positive integers"):
        _ = Canvas(width, height)  # pyright: ignore[reportArgumentType]  # motivo: the bad value is the point


@pytest.mark.parametrize(("width", "height"), [(2**40, 2**40), (1e300, 1), (10**7, 10**7)])
def test_canvas_too_large_for_memory_is_a_canvas_error(width: float, height: float) -> None:
    # Regression (audit P1, 06/12): numpy's own ValueError came out, outside the family.
    with pytest.raises(CanvasError, match=r"size=.*too large"):
        _ = Canvas(width, height)  # pyright: ignore[reportArgumentType]  # motivo: the float is the test


@pytest.mark.parametrize("factor", [1e300, 2**40])
def test_enlarging_past_memory_is_a_setting_error(factor: float) -> None:
    # Regression (audit P1, 06/12): numpy's OverflowError or MemoryError came out.
    with pytest.raises(SettingError, match=r"factor=.*too large"):
        _ = Canvas(10, 10).enlarged(factor)  # pyright: ignore[reportArgumentType]  # motivo: the float is the test


def test_canvas_takes_a_whole_size_written_as_a_float() -> None:
    # Regression (06/12): 32 / 2 is 16.0 in Python, and numpy refused it with a TypeError.
    canvas = Canvas(32 / 2, 8.0)  # pyright: ignore[reportArgumentType]  # motivo: untyped callers pass floats
    assert (canvas.width, canvas.height, canvas.pixels.shape) == (16, 8, (8, 16, 4))
    assert isinstance(canvas.width, int)
    assert isinstance(canvas.height, int)


@pytest.mark.parametrize(("width", "height"), [(math.nan, 4), (4, math.inf)])
def test_canvas_refuses_a_size_that_is_not_finite(width: float, height: float) -> None:
    # Audit (06/12): comparing with int(number) would raise a bare ValueError or OverflowError.
    with pytest.raises(CanvasError, match="expected positive integers"):
        _ = Canvas(width, height)  # pyright: ignore[reportArgumentType]  # motivo: the bad value is the point


@pytest.mark.parametrize("color", [(256, 0, 0, 255), (0, 0, -1, 255), (0, 0, 0)])
def test_invalid_color_is_an_error(color: Color) -> None:
    with pytest.raises(ValueError, match="color"):
        Canvas(1, 1).paint(0, 0, color)


def test_paint_outside_is_ignored_and_color_at_outside_is_none() -> None:
    canvas = Canvas(2, 2)
    canvas.paint(5, 0, RED)
    assert canvas.color_at(5, 0) is None
    assert to_rows(canvas, LEGEND) == ["..", ".."]


def test_paint_overwrites_even_with_transparent() -> None:
    canvas = Canvas(1, 1)
    canvas.paint(0, 0, RED)
    canvas.paint(0, 0, CLEAR)
    assert canvas.color_at(0, 0) == CLEAR


def test_span_is_clipped_to_the_canvas() -> None:
    canvas = Canvas(4, 2)
    canvas.span(-1, 0, 3, RED)
    canvas.span(0, 5, 3, RED)
    assert to_rows(canvas, LEGEND) == ["##..", "...."]


def test_rect_paints_width_by_height() -> None:
    canvas = Canvas(4, 3)
    canvas.rect(1, 1, 2, 2, RED)
    assert to_rows(canvas, LEGEND) == ["....", ".##.", ".##."]


def test_overlay_keeps_the_ground_under_transparent_pixels() -> None:
    ground = from_rows(["oooo", "oooo", "oooo"], {"o": BLUE})
    sprite = from_rows(["#.", ".#"], LEGEND)
    ground.overlay(sprite, 1, 1)
    assert to_rows(ground, {"#": RED, "o": BLUE}) == ["oooo", "o#oo", "oo#o"]


def test_overlay_is_clipped_to_the_canvas() -> None:
    ground = Canvas(3, 2)
    ground.overlay(from_rows(["##", "##"], LEGEND), -1, 1)
    assert to_rows(ground, LEGEND) == ["...", "#.."]


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (-1, -1, ["##.", "...", "..."]),
        (2, 1, ["...", "..#", "..."]),
        (-10, 0, ["...", "...", "..."]),
        (0, 5, ["...", "...", "..."]),
    ],
)
def test_overlay_is_clipped_on_every_side(x: int, y: int, expected: list[str]) -> None:
    ground = Canvas(3, 3)
    ground.overlay(from_rows(["#.#", ".##", "#.."], LEGEND), x, y)
    assert to_rows(ground, LEGEND) == expected


@pytest.mark.parametrize(("x", "y"), [(2.5, 0), (0, 0.5), (math.nan, 0), (0, math.inf)])
def test_overlay_refuses_a_position_that_is_not_whole(x: float, y: float) -> None:
    with pytest.raises(SettingError, match=r"position=.*expected integers"):
        Canvas(3, 3).overlay(from_rows(["#"], LEGEND), x, y)  # pyright: ignore[reportArgumentType]  # motivo: an untyped caller passes a float


def test_overlay_takes_a_whole_float_as_its_integer() -> None:
    ground = Canvas(3, 2)
    ground.overlay(from_rows(["#"], LEGEND), 2.0, 1.0)  # pyright: ignore[reportArgumentType]  # motivo: 2.0 from a division in an untyped caller
    assert to_rows(ground, LEGEND) == ["...", "..#"]


@pytest.mark.parametrize(("x", "y"), [("1", 0), (0, None), ("abc", 0)])
def test_overlay_refuses_a_position_that_is_not_a_number(x: object, y: object) -> None:
    with pytest.raises(SettingError, match=r"position=.*expected integers"):
        Canvas(3, 3).overlay(from_rows(["#"], LEGEND), x, y)  # pyright: ignore[reportArgumentType]  # motivo: an untyped caller passes anything


@pytest.mark.parametrize("x", [10**400, -(10**400)], ids=["far_right", "far_left"])
def test_overlay_clips_a_picture_a_huge_integer_away(x: int) -> None:
    ground = Canvas(3, 1)
    ground.overlay(from_rows(["#"], LEGEND), x, 0)
    assert to_rows(ground, LEGEND) == ["..."]


@pytest.mark.parametrize(
    "x", [Fraction(10**400), Fraction(-(10**400))], ids=["far_right", "far_left"]
)
def test_overlay_clips_a_picture_a_huge_whole_fraction_away(x: Fraction) -> None:
    ground = Canvas(3, 1)
    ground.overlay(from_rows(["#"], LEGEND), x, 0)  # pyright: ignore[reportArgumentType]  # motivo: an untyped caller passes a Fraction
    assert to_rows(ground, LEGEND) == ["..."]


def test_overlay_refuses_a_huge_fraction_that_is_not_whole() -> None:
    with pytest.raises(SettingError, match=r"position=.*expected integers"):
        Canvas(3, 1).overlay(from_rows(["#"], LEGEND), Fraction(10**400, 3), 0)  # pyright: ignore[reportArgumentType]  # motivo: an untyped caller passes a Fraction


@pytest.mark.parametrize(
    "x", [Decimal(1), np.True_, np.array(1)], ids=["decimal", "numpy_bool", "numpy_0d"]
)
def test_overlay_refuses_a_number_type_a_pixel_position_does_not_need(x: object) -> None:
    with pytest.raises(SettingError, match=r"position=.*expected integers"):
        Canvas(3, 1).overlay(from_rows(["#"], LEGEND), x, 0)  # pyright: ignore[reportArgumentType]  # motivo: an untyped caller passes anything


@pytest.mark.parametrize(
    ("x", "y"),
    [
        (Fraction(10**5000, 3), 0),
        (Fraction(1, 10**5000), 0),
        (10**5000, "a"),
        (0, Fraction(10**5000, 3)),
    ],
    ids=["huge_numerator", "huge_denominator", "huge_integer_beside_text", "huge_y"],
)
def test_overlay_refuses_a_position_too_long_to_print(x: object, y: object) -> None:
    with pytest.raises(SettingError, match=r"position=.*too long to print.*expected integers"):
        Canvas(3, 1).overlay(from_rows(["#"], LEGEND), x, y)  # pyright: ignore[reportArgumentType]  # motivo: an untyped caller passes anything


def test_overlay_takes_a_numpy_integer_as_a_position() -> None:
    ground = Canvas(3, 1)
    ground.overlay(from_rows(["#"], LEGEND), np.int64(1), np.int64(0))  # pyright: ignore[reportArgumentType]  # motivo: a position read from an array
    assert to_rows(ground, LEGEND) == [".#."]


def test_overlay_leaves_a_transparent_ground_pixel_as_it_was() -> None:
    ground = Canvas(1, 1)
    ground.pixels[0, 0] = (9, 9, 9, 0)
    ground.overlay(Canvas(1, 1), 0, 0)
    assert ground.color_at(0, 0) == (9, 9, 9, 0)


@pytest.mark.parametrize(
    ("under", "over", "expected"),
    [
        ((0, 0, 0, 255), (255, 255, 255, 128), (128, 128, 128, 255)),
        ((0, 0, 0, 0), (255, 0, 0, 128), (255, 0, 0, 128)),
        ((0, 0, 255, 128), (255, 0, 0, 128), (170, 0, 85, 192)),
    ],
)
def test_overlay_mixes_a_half_transparent_pixel_source_over(
    under: Color, over: Color, expected: Color
) -> None:
    ground = Canvas(1, 1)
    ground.paint(0, 0, under)
    picture = Canvas(1, 1)
    picture.paint(0, 0, over)
    ground.overlay(picture, 0, 0)
    assert ground.color_at(0, 0) == expected


def test_enlarged_repeats_each_pixel() -> None:
    canvas = Canvas(2, 1)
    canvas.paint(0, 0, RED)
    assert to_rows(canvas.enlarged(2), LEGEND) == ["##..", "##.."]


def test_reduced_undoes_enlarged() -> None:
    canvas = Canvas(3, 2)
    canvas.paint(0, 0, RED)
    canvas.paint(2, 1, RED)
    assert canvas.enlarged(3).reduced(3).same_pixels(canvas)


@pytest.mark.parametrize(
    ("rows", "factor", "message"),
    [
        (["#.", ".."], 2, r"factor=2: the block at \(0, 0\) is not one color"),
        (["....", "...#"], 2, r"factor=2: the block at \(1, 0\) is not one color"),
        (["###", "###"], 2, r"factor=2: size 3x2 is not a whole number of blocks"),
        (["##", "##", "##"], 2, r"factor=2: size 2x3 is not a whole number of blocks"),
        (["#"], 0, r"factor=0, expected an integer >= 1"),
    ],
)
def test_reduced_refuses_a_picture_that_is_not_enlarged(
    rows: list[str], factor: int, message: str
) -> None:
    with pytest.raises(SettingError, match=message):
        _ = from_rows(rows, LEGEND).reduced(factor)


def test_reduced_tells_colors_apart_by_every_channel() -> None:
    canvas = Canvas(2, 2)
    canvas.rect(0, 0, 2, 2, RED)
    canvas.paint(1, 1, (RED[0], RED[1] + 1, RED[2], RED[3]))
    with pytest.raises(SettingError, match="not one color"):
        _ = canvas.reduced(2)


def test_reduced_tells_colors_apart_by_their_alpha_too() -> None:
    # A block opaque in one corner and see-through in another was not drawn as one pixel.
    canvas = Canvas(2, 2)
    canvas.rect(0, 0, 2, 2, RED)
    canvas.paint(1, 1, (*RED[:3], 128))
    with pytest.raises(SettingError, match="not one color"):
        _ = canvas.reduced(2)


def test_enlarged_needs_a_positive_integer() -> None:
    with pytest.raises(ValueError, match="factor"):
        _ = Canvas(1, 1).enlarged(0)


def test_enlarged_refuses_a_factor_that_is_not_whole() -> None:
    # Regression (06/12): 2.5 was cut to 2 without a word, against the error's own text.
    with pytest.raises(SettingError, match=r"factor=2\.5, expected an integer"):
        _ = Canvas(2, 1).enlarged(2.5)  # pyright: ignore[reportArgumentType]  # motivo: the bad value is the point


@pytest.mark.parametrize("factor", [math.nan, math.inf])
def test_enlarged_refuses_a_factor_that_is_not_finite(factor: float) -> None:
    with pytest.raises(SettingError, match="expected an integer"):
        _ = Canvas(2, 1).enlarged(factor)  # pyright: ignore[reportArgumentType]  # motivo: the bad value is the point


def test_enlarged_takes_a_whole_factor_written_as_a_float() -> None:
    canvas = Canvas(2, 1)
    canvas.paint(0, 0, RED)
    enlarged = canvas.enlarged(4 / 2)  # pyright: ignore[reportArgumentType]  # motivo: untyped callers pass floats
    assert to_rows(enlarged, LEGEND) == ["##..", "##.."]


def test_from_pixels_copies_the_array() -> None:
    pixels = np.zeros((1, 2, 4), dtype=np.uint8)
    canvas = Canvas.from_pixels(pixels)
    pixels[0, 0] = RED
    assert canvas.color_at(0, 0) == CLEAR
    assert canvas.width == 2


def test_from_pixels_needs_rgba_rows() -> None:
    with pytest.raises(ValueError, match="shape"):
        _ = Canvas.from_pixels(np.zeros((2, 2, 3), dtype=np.uint8))


def test_same_pixels_compares_size_and_every_channel() -> None:
    first, second = Canvas(2, 1), Canvas(2, 1)
    assert first.same_pixels(second)
    second.paint(1, 0, RED)
    assert not first.same_pixels(second)
    assert not first.same_pixels(Canvas(1, 2))


def test_copy_is_independent_of_the_original() -> None:
    canvas = Canvas(1, 1)
    copy = canvas.copy()
    copy.paint(0, 0, RED)
    assert canvas.color_at(0, 0) == CLEAR
    assert copy.color_at(0, 0) == RED
