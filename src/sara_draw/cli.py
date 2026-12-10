# SPDX-License-Identifier: GPL-3.0-only
"""The ``sara-draw`` command.

A scene is a Python file with a ``draw()`` that returns a ``Canvas``::

    sara-draw render scene.py --scale 10        # writes scene.png next to it
    sara-draw render scene.py -o out/big.png
    sara-draw watch scene.py --scale 8           # redraws on every save, shown in imv
    sara-draw palette scene.py --near 10         # colors in use, and the pairs this close
    sara-draw lint sprite.png --line '#221c28'   # pixel-art defects; exit 1 if any
    sara-draw lint big.png --scale 8             # a picture enlarged 8 times, at its drawn size
    sara-draw --version
"""

from __future__ import annotations

import argparse
import sys
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING

from sara_draw.errors import ColorError
from sara_draw.grid.palette import collect, near_pairs, parse_hex, to_hex
from sara_draw.io.live import INTERVAL, LiveSession, open_imv, run
from sara_draw.io.png import read_png, write_png
from sara_draw.io.scene import load_scene
from sara_draw.lint import lint

if TYPE_CHECKING:
    from collections.abc import Sequence

EXIT_SCENE_ERROR = 2


class _Arguments(argparse.Namespace):
    """The parsed command line, typed."""

    command: str = ""
    scene: Path = Path()
    output: Path | None = None
    scale: int = 1
    also: Sequence[Path] = ()
    no_viewer: bool = False
    once: bool = False
    near: int | None = None
    line: tuple[int, int, int, int] | None = None
    width: int = 1


def _line_color(text: str) -> tuple[int, int, int, int]:
    """Read ``--line``. argparse prints this error's text; of a ValueError, only the type's name."""
    try:
        return parse_hex(text)
    except ColorError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def _version() -> str:
    """The installed version; run from its source, the package has no metadata to read it from."""
    try:
        return metadata.version("sara-draw")
    except metadata.PackageNotFoundError:
        return "(not installed)"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sara-draw", description="Vector drawing to PNG.")
    version = f"%(prog)s {_version()}"
    _ = parser.add_argument("--version", action="version", version=version)
    commands = parser.add_subparsers(dest="command", required=True)
    render = commands.add_parser("render", help="draw a scene file to a PNG")
    watch = commands.add_parser("watch", help="redraw a scene every time it is saved")
    for command in (render, watch):
        _ = command.add_argument("scene", type=Path, help="Python file with draw() -> Canvas")
        _ = command.add_argument("-o", "--output", type=Path, help="PNG (default: scene.png)")
        _ = command.add_argument("--scale", type=int, default=1, help="enlarge each pixel N times")
    _ = watch.add_argument("--also", type=Path, action="append", default=[], help="watch too")
    _ = watch.add_argument("--no-viewer", action="store_true", help="do not open imv")
    _ = watch.add_argument("--once", action="store_true", help="draw once and exit")
    palette = commands.add_parser("palette", help="list a scene's colors and near pairs")
    _ = palette.add_argument("scene", type=Path, help="Python file with draw() -> Canvas")
    _ = palette.add_argument("--near", type=int, default=None, help="list pairs this close")
    lint = commands.add_parser("lint", help="count pixel-art defects in a scene or a PNG")
    _ = lint.add_argument("scene", type=Path, help="scene .py or picture .png")
    _ = lint.add_argument("--line", type=_line_color, default=None, help="line color, #rrggbb")
    width_help = "line width in pixels; L corners are counted at 1 only, edge bumps from 2 on"
    _ = lint.add_argument("--width", type=int, default=1, help=width_help)
    _ = lint.add_argument("--near", type=int, default=10, help="near colors tolerance")
    scale_help = "read a PNG enlarged N times at its drawn size"
    _ = lint.add_argument("--scale", type=int, default=1, help=scale_help)
    return parser


def _say(message: str) -> None:
    print(f"sara-draw: {message}", file=sys.stderr)  # noqa: T201  # motivo: CLI output for a human


def _bad_input(error: Exception) -> int:
    """Report a scene, setting or file the command cannot use; 0 and 1 mean other things."""
    _say(str(error))
    return EXIT_SCENE_ERROR


def _render(arguments: _Arguments) -> int:
    try:
        canvas = load_scene(arguments.scene).enlarged(arguments.scale)
        write_png(canvas, arguments.output or arguments.scene.with_suffix(".png"))
    except (ValueError, OSError) as error:
        return _bad_input(error)
    return 0


def _watch(arguments: _Arguments) -> int:
    # A scene that is not there yet would be waited for in silence, after one false message.
    if not arguments.scene.is_file():
        return _bad_input(FileNotFoundError(f"{arguments.scene}: no such scene file"))
    output = arguments.output or arguments.scene.with_suffix(".png")
    session = LiveSession(arguments.scene, output, scale=arguments.scale, also=arguments.also)
    if arguments.once:
        result = session.poll()
        drew = result is not None and result.drew
        _say(result.message if result is not None else "nothing to draw")
        return 0 if drew else EXIT_SCENE_ERROR
    viewer = None if arguments.no_viewer else open_imv
    run(session, viewer=viewer, interval=INTERVAL, keep_going=lambda: True, log=_say)
    return 0


def _palette(arguments: _Arguments) -> int:
    try:
        used = collect({arguments.scene.stem: load_scene(arguments.scene)})
        near = arguments.near
        pairs = [] if near is None else near_pairs([use.color for use in used], near)
    except (ValueError, OSError) as error:
        return _bad_input(error)
    for use in used:
        print(f"{to_hex(use.color)}  {use.pixels} px")  # noqa: T201  # motivo: the command's output
    for first, second in pairs:
        print(f"near: {to_hex(first)} {to_hex(second)}")  # noqa: T201  # motivo: the command's output
    return 0


def _lint(arguments: _Arguments) -> int:
    try:
        picture = arguments.scene
        canvas = read_png(picture) if picture.suffix.lower() == ".png" else load_scene(picture)
        canvas = canvas.reduced(arguments.scale)
        near = 10 if arguments.near is None else arguments.near
        findings = lint(canvas, line=arguments.line, width=arguments.width, near=near)
    except (ValueError, OSError) as error:
        # 0 is clean and 1 is a finding, so a bad input exits 2 (audit A4).
        return _bad_input(error)
    for finding in findings:
        detail = f" ({finding.detail})" if finding.detail else ""
        print(f"{finding.check}: {finding.count}{detail}")  # noqa: T201  # motivo: the command's output
    return 1 if any(finding.count for finding in findings) else 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point of ``sara-draw``; returns the exit code."""
    arguments = _parser().parse_args(argv, namespace=_Arguments())
    if arguments.command == "lint":
        return _lint(arguments)
    if arguments.command == "palette":
        return _palette(arguments)
    return _watch(arguments) if arguments.command == "watch" else _render(arguments)
