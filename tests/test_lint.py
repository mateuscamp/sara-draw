# SPDX-License-Identifier: GPL-3.0-only
import re

import numpy as np
import pytest

from sara_draw.errors import ColorError, SettingError
from sara_draw.geometry.path import ellipse
from sara_draw.grid.canvas import Canvas, Color
from sara_draw.grid.rows import from_rows
from sara_draw.lint import Finding, lint
from sara_draw.pixel.stroke import stroke

INK: Color = (30, 20, 40, 255)
SKIN: Color = (230, 180, 140, 255)
BLUSH: Color = (236, 176, 142, 255)


def counts(findings: list[Finding]) -> dict[str, int]:
    return {finding.check: finding.count for finding in findings}


def test_clean_sprite_has_nothing_to_report() -> None:
    sprite = from_rows([".kk.", "kssk", ".kk."], {"k": INK, "s": SKIN})
    assert counts(lint(sprite)) == {"half alpha": 0, "loose pixels": 0, "near colors": 0}


def test_lint_counts_half_alpha_loose_pixels_and_near_colors() -> None:
    sprite = from_rows(["ss..", "sb..", "...s"], {"s": SKIN, "b": BLUSH})
    sprite.paint(3, 0, (230, 180, 140, 120))
    found = counts(lint(sprite, near=10))
    assert found == {"half alpha": 1, "loose pixels": 1, "near colors": 1}


def test_near_colors_name_the_pair() -> None:
    sprite = from_rows(["sb"], {"s": SKIN, "b": BLUSH})
    details = [finding.detail for finding in lint(sprite) if finding.check == "near colors"]
    assert details == ["#e6b48c #ecb08e"]


def test_a_line_color_adds_the_line_checks() -> None:
    corner = from_rows(["k..", "kk.", ".kk"], {"k": INK})
    found = counts(lint(corner, line=INK, width=1))
    assert found.get("L corners") == 3
    assert found.get("extra pieces") == 0
    assert set(found) >= {"wobble", "thickness"}


def test_a_clean_stroke_two_pixels_wide_has_nothing_to_report() -> None:
    # Regression (06/12): the L corner is a rule of the one-pixel line, and this ring counted 48.
    ring = Canvas(32, 32)
    stroke(ring, ellipse(16, 16, 12), INK, 2)
    found = counts(lint(ring, line=INK, width=2))
    assert "L corners" not in found
    assert not any(found.values())


@pytest.mark.parametrize("width", [2, 3, 4])
def test_a_line_wider_than_one_pixel_has_no_l_corner_check(width: int) -> None:
    # Review (06/12): counting L corners again from 3 pixels on passed every test.
    bar = from_rows(["kkkkkk"] * width, {"k": INK})
    assert "L corners" not in counts(lint(bar, line=INK, width=width))


def test_a_line_wider_than_one_pixel_is_checked_for_edge_bumps() -> None:
    # ADR-0010: the bump wobble and thickness miss, 2 pixels long on a stroke 2 wide.
    bumped = from_rows(["....kk....", "kkkkkkkkkk", "kkkkkkkkkk"], {"k": INK})
    found = counts(lint(bumped, line=INK, width=2))
    assert (found.get("wobble"), found.get("thickness"), found.get("edge bumps")) == (0, 0, 1)


def test_a_bump_as_long_as_the_line_is_wide_is_an_edge_bump_and_a_longer_one_is_thickness() -> None:
    three = from_rows(["...kkk....", "kkkkkkkkkk", "kkkkkkkkkk"], {"k": INK})
    found = counts(lint(three, line=INK, width=2))
    assert (found.get("thickness"), found.get("edge bumps")) == (9, 0)
    wider = from_rows(["...kkk....", "kkkkkkkkkk", "kkkkkkkkkk", "kkkkkkkkkk"], {"k": INK})
    found = counts(lint(wider, line=INK, width=3))
    assert (found.get("thickness"), found.get("edge bumps")) == (0, 1)


def test_a_line_one_pixel_wide_has_no_edge_bump_check() -> None:
    # At one pixel the swell would last from 2 lines to 1: the L corner is that line's check.
    bar = from_rows(["kkkkkk"], {"k": INK})
    assert "edge bumps" not in counts(lint(bar, line=INK, width=1))


def test_a_width_below_one_is_refused_as_the_width_of_a_line() -> None:
    # lint takes a line one pixel wide: the refusal names 1, not the 2 edge_bumps starts at.
    bar = from_rows(["kkkkkk"], {"k": INK})
    with pytest.raises(SettingError, match="width=0, expected an integer >= 1"):
        _ = lint(bar, line=INK, width=0)


@pytest.mark.parametrize("width", [1.5, 2.0, True])
def test_a_width_that_is_not_an_integer_is_refused_as_the_width_of_a_line(width: float) -> None:
    # Audit A3 (09/12): 1.5 and 2.0 were refused by edge_bumps, which names 2 where lint takes
    # 1, and True went through as a line one pixel wide.
    bar = from_rows(["kkkkkk"] * 2, {"k": INK})
    expected = re.escape(f"width={width!r}, expected an integer >= 1")
    with pytest.raises(SettingError, match=expected):
        _ = lint(bar, line=INK, width=width)  # pyright: ignore[reportArgumentType]  # motivo: the bad value is the point


@pytest.mark.parametrize("width", [1.5, True, 0])
def test_a_bad_width_is_refused_even_without_a_line_color(width: float) -> None:
    # Review (09/12): without line= the width went unchecked, and lint(width=1.5) passed clean.
    bar = from_rows(["kkkkkk"] * 2, {"k": INK})
    expected = re.escape(f"width={width!r}, expected an integer >= 1")
    with pytest.raises(SettingError, match=expected):
        _ = lint(bar, width=width)  # pyright: ignore[reportArgumentType]  # motivo: the bad value is the point


def test_every_count_is_a_python_int_with_a_numpy_width() -> None:
    # Audit A8 (09/12): thickness summed numpy booleans and answered np.int64 for a Finding.count.
    bar = from_rows(["kkkkkk"] * 2, {"k": INK})
    width = np.int64(2)
    findings = lint(bar, line=INK, width=width)  # pyright: ignore[reportArgumentType]  # motivo: the numpy integer is the point
    assert {f.check: type(f.count).__name__ for f in findings if type(f.count) is not int} == {}


def test_an_empty_canvas_is_clean() -> None:
    assert [finding.count for finding in lint(Canvas(3, 3))] == [0, 0, 0]


def test_a_line_color_that_is_not_in_the_picture_is_an_error() -> None:
    # Regression (audit A4, 01/11): a typo in --line zeroed every line check and passed.
    sprite = from_rows(["kk"], {"k": INK})
    with pytest.raises(ValueError, match="#ff00ff") as caught:
        _ = lint(sprite, line=(255, 0, 255, 255))
    assert isinstance(caught.value, ColorError)
