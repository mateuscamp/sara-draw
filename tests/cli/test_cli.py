# SPDX-License-Identifier: GPL-3.0-only
from importlib import metadata
from pathlib import Path

import pytest

from sara_draw import cli
from sara_draw.cli import main
from sara_draw.grid.canvas import Canvas
from sara_draw.io.png import read_png, write_png

SCENE = """
from sara_draw.geometry.path import ellipse
from sara_draw.grid.canvas import Canvas
from sara_draw.pixel.fill import fill


def draw() -> Canvas:
    canvas = Canvas(16, 12)
    fill(canvas, ellipse(8, 6, 5, 4), (200, 40, 40, 255))
    return canvas
"""


def write_scene(tmp_path: Path, source: str = SCENE) -> Path:
    scene = tmp_path / "scene.py"
    _ = scene.write_text(source, encoding="utf-8")
    return scene


def test_render_writes_the_png_next_to_the_scene(tmp_path: Path) -> None:
    scene = write_scene(tmp_path)
    assert main(["render", str(scene)]) == 0
    canvas = read_png(tmp_path / "scene.png")
    assert (canvas.width, canvas.height) == (16, 12)
    assert canvas.color_at(8, 6) == (200, 40, 40, 255)


def test_render_scale_enlarges_and_output_picks_the_file(tmp_path: Path) -> None:
    target = tmp_path / "big.png"
    assert main(["render", str(write_scene(tmp_path)), "--scale", "3", "-o", str(target)]) == 0
    assert (read_png(target).width, read_png(target).height) == (48, 36)


def test_render_is_deterministic(tmp_path: Path) -> None:
    scene = write_scene(tmp_path)
    first, second = tmp_path / "first.png", tmp_path / "second.png"
    assert main(["render", str(scene), "-o", str(first)]) == 0
    assert main(["render", str(scene), "-o", str(second)]) == 0
    assert read_png(first).same_pixels(read_png(second))


@pytest.mark.parametrize(
    ("source", "message"),
    [("x = 1\n", "draw()"), ("def draw():\n    return 3\n", "Canvas")],
)
def test_scene_without_a_canvas_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], source: str, message: str
) -> None:
    assert main(["render", str(write_scene(tmp_path, source))]) == 2
    assert message in capsys.readouterr().err


def test_watch_once_draws_without_opening_a_viewer(tmp_path: Path) -> None:
    scene = write_scene(tmp_path)
    assert main(["watch", str(scene), "--once", "--no-viewer", "--scale", "2"]) == 0
    assert (tmp_path / "scene.png").exists()
    assert read_png(tmp_path / "scene.png").width == 32


def test_watch_once_reports_a_broken_scene(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    scene = write_scene(tmp_path, "x = 1\n")
    assert main(["watch", str(scene), "--once", "--no-viewer"]) == 2
    assert "draw()" in capsys.readouterr().err


def test_palette_lists_the_colors_in_use_and_the_near_pairs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = """
from sara_draw.grid.canvas import Canvas


def draw() -> Canvas:
    canvas = Canvas(3, 1)
    canvas.paint(0, 0, (200, 40, 40, 255))
    canvas.paint(1, 0, (200, 40, 40, 255))
    canvas.paint(2, 0, (204, 42, 40, 255))
    return canvas
"""
    assert main(["palette", str(write_scene(tmp_path, source)), "--near", "5"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == ["#c82828  2 px", "#cc2a28  1 px", "near: #c82828 #cc2a28"]


def test_lint_reports_and_fails_on_a_finding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = """
from sara_draw.grid.canvas import Canvas


def draw() -> Canvas:
    canvas = Canvas(3, 3)
    canvas.paint(1, 1, (200, 40, 40, 255))
    return canvas
"""
    assert main(["lint", str(write_scene(tmp_path, source))]) == 1
    assert "loose pixels: 1" in capsys.readouterr().out.splitlines()


def test_lint_reads_a_png_and_passes_a_clean_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    clean = Canvas(2, 1)
    clean.rect(0, 0, 2, 1, (200, 40, 40, 255))
    target = tmp_path / "clean.png"
    write_png(clean, target)
    assert main(["lint", str(target)]) == 0
    assert "loose pixels: 0" in capsys.readouterr().out.splitlines()


# Regression (audit A4, 01/11): lint exits 0 when clean and 1 on a finding, so a bad input
# must not look like either; it exits 2, like the other commands' scene errors.
CLEAN_SCENE = """
from sara_draw.grid.canvas import Canvas


def draw() -> Canvas:
    canvas = Canvas(2, 1)
    canvas.rect(0, 0, 2, 1, (200, 40, 40, 255))
    return canvas
"""


@pytest.mark.parametrize(
    "arguments",
    [
        ["--line", "#ff00ff"],
        ["--line", "#c82828", "--width", "0"],
        ["--near", "-1"],
    ],
    ids=["line color not in the picture", "width 0", "near below 0"],
)
def test_lint_with_a_bad_setting_exits_2(tmp_path: Path, arguments: list[str]) -> None:
    assert main(["lint", str(write_scene(tmp_path, CLEAN_SCENE)), *arguments]) == 2


def test_lint_names_the_format_of_a_line_color_it_cannot_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Regression (06/12): argparse answered "invalid parse_hex value: 'banana'".
    with pytest.raises(SystemExit) as stopped:
        _ = main(["lint", str(write_scene(tmp_path, CLEAN_SCENE)), "--line", "banana"])
    assert stopped.value.code == 2
    assert "hex='banana', expected #rrggbb" in capsys.readouterr().err


def test_lint_help_says_which_width_has_its_l_corners_counted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Review (06/12): above one pixel the "L corners" line is gone, and only the README said so.
    with pytest.raises(SystemExit) as stopped:
        _ = main(["lint", "--help"])
    assert stopped.value.code == 0
    assert "L corners are counted at 1 only" in " ".join(capsys.readouterr().out.split())


def test_lint_help_says_from_which_width_edge_bumps_are_counted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        _ = main(["lint", "--help"])
    assert "edge bumps from 2 on" in " ".join(capsys.readouterr().out.split())


def test_lint_with_a_width_reports_the_edge_bumps_of_a_png(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ink = (200, 40, 40, 255)
    bumped = Canvas(10, 3)
    bumped.rect(0, 1, 10, 2, ink)
    bumped.rect(4, 0, 2, 1, ink)
    target = tmp_path / "bumped.png"
    write_png(bumped, target)
    assert main(["lint", str(target), "--line", "#c82828", "--width", "2"]) == 1
    assert "edge bumps: 1" in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("command", ["lint", "render", "palette"])
def test_a_scene_that_does_not_run_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    assert main([command, str(write_scene(tmp_path, "def draw(:\n"))]) == 2
    assert "SyntaxError" in capsys.readouterr().err


def test_lint_reads_a_png_whatever_the_case_of_its_suffix(tmp_path: Path) -> None:
    clean = Canvas(2, 1)
    clean.rect(0, 0, 2, 1, (200, 40, 40, 255))
    target = tmp_path / "CLEAN.PNG"
    write_png(clean, target)
    assert main(["lint", str(target)]) == 0


def test_render_to_a_place_it_cannot_write_exits_2(tmp_path: Path) -> None:
    # Regression (audit M7, 01/11): the failed write left a traceback and exit 1.
    blocker = tmp_path / "a_file"
    _ = blocker.write_text("", encoding="utf-8")
    assert main(["render", str(write_scene(tmp_path)), "-o", str(blocker / "out.png")]) == 2


def _not_installed(name: str) -> str:
    """Stands in for importlib.metadata.version when the package runs from its source."""
    raise metadata.PackageNotFoundError(name)


def _no_loop(*_: object, **_settings: object) -> None:
    """Stands in for the watch loop, which would wait for ever."""


@pytest.mark.parametrize("name", ["missing.py", "folder"])
def test_watch_of_a_scene_that_is_not_a_file_exits_2(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    name: str,
) -> None:
    # Regression (use test, 06/12): it said "kept the last good picture" with no picture drawn,
    # and waited for the file to appear. The loop is replaced so that a wait ends the test.
    monkeypatch.setattr(cli, "run", _no_loop)
    (tmp_path / "folder").mkdir()
    missing = tmp_path / name
    assert main(["watch", str(missing), "--no-viewer"]) == 2
    assert str(missing) in capsys.readouterr().err


def test_version_names_the_installed_one(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_:
        _ = main(["--version"])
    assert exit_.value.code == 0
    assert capsys.readouterr().out == f"sara-draw {metadata.version('sara-draw')}\n"


def test_the_installed_command_is_sara_draw() -> None:
    # ADR-0011: one name for the distribution, the import and the command, with no ai-draw alias.
    commands = metadata.distribution("sara-draw").entry_points.select(group="console_scripts")
    assert {(command.name, command.value) for command in commands} == {
        ("sara-draw", "sara_draw.cli:main")
    }


def test_palette_with_a_negative_near_exits_2_before_listing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["palette", str(write_scene(tmp_path)), "--near", "-1"]) == 2
    output = capsys.readouterr()
    assert (output.out, "tolerance=-1" in output.err) == ("", True)


def test_lint_scale_reads_an_enlarged_png_at_its_drawn_size(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Use test, 06/12: a picture enlarged 4 times read as blocks, and a loose pixel was a block.
    picture = Canvas(5, 5)
    picture.paint(2, 2, (200, 40, 40, 255))
    target = tmp_path / "big.png"
    write_png(picture.enlarged(4), target)
    assert main(["lint", str(target), "--scale", "4"]) == 1
    assert "loose pixels: 1" in capsys.readouterr().out.splitlines()


def test_lint_scale_of_a_picture_that_is_not_enlarged_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    picture = Canvas(4, 4)
    picture.paint(1, 1, (200, 40, 40, 255))
    target = tmp_path / "small.png"
    write_png(picture, target)
    assert main(["lint", str(target), "--scale", "2"]) == 2
    assert "not one color" in capsys.readouterr().err


def test_a_command_runs_when_the_package_has_no_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Regression (review, 07/12): the version was read while the parser was built, and run from
    # its source without being installed every command failed with PackageNotFoundError.
    monkeypatch.setattr(metadata, "version", _not_installed)
    assert main(["render", str(write_scene(tmp_path))]) == 0


def test_version_says_when_the_package_is_not_installed(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(metadata, "version", _not_installed)
    with pytest.raises(SystemExit):
        _ = main(["--version"])
    assert capsys.readouterr().out == "sara-draw (not installed)\n"
