# SPDX-License-Identifier: GPL-3.0-only
"""RGBA pixel grid with the origin at the top-left corner.

Every write of one color OVERWRITES the pixel, transparent ones included: that is how a
hollow frame opens its middle. A whole picture goes on top by ``overlay``, which keeps what
is under its transparent pixels (ADR-0009); the pixel output has no antialiasing on purpose
(ADR-0001), so on pixel art that is a copy of the opaque pixels.

    >>> canvas = Canvas(70, 98)
    >>> canvas.rect(0, 0, 70, 98, (32, 26, 46, 255))
    >>> canvas.enlarged(4).width
    280
"""

from __future__ import annotations

import numbers
from typing import TYPE_CHECKING, cast

import numpy as np

from sara_draw.errors import CanvasError, ColorError, SettingError
from sara_draw.grid.arrays import every_nth, first_uneven_block, over

if TYPE_CHECKING:
    from numpy.typing import NDArray

Color = tuple[int, int, int, int]
"""Four integers from 0 to 255: r, g, b, a (not premultiplied)."""

CLEAR: Color = (0, 0, 0, 0)

_CHANNELS = 4
_MAX_CHANNEL = 255


def check_color(color: Color) -> Color:
    """Return ``color`` if it is a valid color; raise ValueError saying why otherwise."""
    channels = cast("tuple[object, ...]", color)  # motivo: untyped callers pass anything
    if len(channels) != _CHANNELS:
        message = f"color={color!r}, expected (r, g, b, a)"
        raise ColorError(message)
    for channel in channels:
        if not isinstance(channel, int) or not 0 <= channel <= _MAX_CHANNEL:
            message = f"color={color!r}: channel {channel!r}, expected an integer from 0 to 255"
            raise ColorError(message)
    return color


def check_pixel_color(color: Color) -> Color:
    """Return ``color`` if the pixel output may paint it: valid, and alpha 0 or 255.

    Pixel art has no half-transparent pixel (ADR-0001); alpha 0 still erases.

    >>> check_pixel_color((20, 20, 20, 255))
    (20, 20, 20, 255)
    """
    alpha = check_color(color)[3]
    if alpha not in {0, _MAX_CHANNEL}:
        message = f"color={color!r}: alpha {alpha!r}, expected 0 or 255 in pixel output"
        raise ColorError(message)
    return color


def _is_whole(number: float) -> bool:
    """Whether ``number`` has no fraction: 16 and 16.0 do not, 2.5 and NaN do."""
    return float(number).is_integer()


def _shown(value: object) -> str:
    """``repr(value)``, or its type when Python refuses to print a number past 4300 digits.

    >>> _shown(10**5000)
    '<int too long to print>'
    """
    try:
        return repr(value)
    except ValueError:
        return f"<{type(value).__name__} too long to print>"


def _whole_position(x: int, y: int) -> tuple[int, int]:
    """(x, y) as integers: 2.0 is 2, and 2.5, NaN or "1" are refused.

    An integer never goes through ``float``, which overflows past 1e308; a string, which
    ``float`` would read, is not a number.

    >>> _whole_position(2, 1.0)
    (2, 1)
    """
    for value in (x, y):
        if isinstance(value, numbers.Integral):
            continue
        # A Fraction knows if it is whole without float, which overflows past 1e308 too.
        whole = (
            value.denominator == 1
            if isinstance(value, numbers.Rational)
            else isinstance(value, numbers.Real) and _is_whole(value)
        )
        if not whole:
            message = f"position=({_shown(x)}, {_shown(y)}), expected integers"
            raise SettingError(message)
    return int(x), int(y)


class Canvas:
    """A ``height x width x 4`` array of ``uint8``, rows first, wrapped with drawing calls."""

    def __init__(self, width: int, height: int) -> None:
        """A transparent canvas of ``width`` by ``height`` pixels."""
        if width < 1 or height < 1 or not (_is_whole(width) and _is_whole(height)):
            message = f"size={width}x{height}, expected positive integers"
            raise CanvasError(message)
        # 16.0, from a division in an untyped caller, would reach numpy as a float.
        self._width: int = int(width)
        self._height: int = int(height)
        shape = (self._height, self._width, _CHANNELS)
        try:
            self.pixels: NDArray[np.uint8] = np.zeros(shape, dtype=np.uint8)
        except (ValueError, MemoryError) as error:
            # numpy's own errors would leave the family (audit P1, 06/12).
            message = f"size={width}x{height}, too large for memory"
            raise CanvasError(message) from error

    @staticmethod
    def from_pixels(pixels: NDArray[np.uint8]) -> Canvas:
        """A canvas holding a copy of ``pixels`` (rows, columns, RGBA)."""
        shape = cast("tuple[int, ...]", pixels.shape)  # motivo: numpy says tuple[Any, ...]
        if len(shape) != 3 or shape[2] != _CHANNELS:  # noqa: PLR2004  # motivo: rows, columns, channels
            message = f"pixels with shape {shape}, expected (height, width, 4)"
            raise CanvasError(message)
        canvas = Canvas(shape[1], shape[0])
        canvas.pixels[...] = pixels
        return canvas

    @property
    def width(self) -> int:
        """Columns."""
        return self._width

    @property
    def height(self) -> int:
        """Rows."""
        return self._height

    def _inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def color_at(self, x: int, y: int) -> Color | None:
        """The color of pixel (x, y), or None outside the canvas."""
        if not self._inside(x, y):
            return None
        # A slice keeps numpy's types where a plain index would give Any.
        r, g, b, a = self.pixels[y : y + 1, x : x + 1].tobytes()
        return r, g, b, a

    def paint(self, x: int, y: int, color: Color) -> None:
        """Set one pixel; outside the canvas it is ignored."""
        _ = check_color(color)
        if self._inside(x, y):
            self.pixels[y, x] = color

    def span(self, x: int, y: int, length: int, color: Color) -> None:
        """Horizontal run of ``length`` pixels from (x, y), clipped to the canvas."""
        _ = check_color(color)
        if not 0 <= y < self.height:
            return
        start, end = max(0, x), min(self.width, x + length)
        if start < end:
            self.pixels[y, start:end] = color

    def rect(self, x: int, y: int, width: int, height: int, color: Color) -> None:
        """Rectangle of ``width`` by ``height`` with its top-left corner at (x, y)."""
        for row in range(y, y + height):
            self.span(x, row, width, color)

    def overlay(self, picture: Canvas, x: int, y: int) -> None:
        """Draw ``picture`` with its top-left corner at (x, y), clipped to this canvas.

        Source-over on straight alpha (ADR-0009): a transparent pixel of ``picture`` leaves
        what is under it, an opaque one replaces it, and a half-transparent one mixes as the
        smooth output does. Unlike ``paint``, ``span`` and ``rect``, which overwrite, this is
        what puts a sprite on a background without erasing a box around it.

        >>> ground = Canvas(4, 4)
        >>> ground.overlay(Canvas(2, 2), 3, 3)
        """
        # Pixel art has no half-pixel place to put a picture; numpy would fail on the slice.
        x, y = _whole_position(x, y)
        left, top = max(0, x), max(0, y)
        right, bottom = min(self.width, x + picture.width), min(self.height, y + picture.height)
        if left >= right or top >= bottom:
            return
        source = picture.pixels[top - y : bottom - y, left - x : right - x]
        over(self.pixels[top:bottom, left:right], source)

    def enlarged(self, factor: int) -> Canvas:
        """Copy with every pixel repeated ``factor`` times on each axis (nearest neighbor)."""
        # numpy cuts 2.5 down to 2 without a word.
        if factor < 1 or not _is_whole(factor):
            message = f"factor={factor!r}, expected an integer >= 1"
            raise SettingError(message)
        try:
            whole = int(factor)
            return Canvas.from_pixels(self.pixels.repeat(whole, axis=0).repeat(whole, axis=1))
        except (ValueError, OverflowError, MemoryError) as error:
            message = f"factor={factor!r}, too large for memory at {self.width}x{self.height}"
            raise SettingError(message) from error

    def reduced(self, factor: int) -> Canvas:
        """The picture ``enlarged(factor)`` came from: one pixel for each block.

        A block of two colors, or a size that is not a whole number of blocks, is not an
        enlargement, and is refused rather than sampled: sampling would read a smooth or
        resized picture as pixel art it is not.

        >>> Canvas(4, 2).reduced(2).width
        2
        """
        if factor < 1 or not _is_whole(factor):
            message = f"factor={factor!r}, expected an integer >= 1"
            raise SettingError(message)
        whole = int(factor)
        if self.width % whole or self.height % whole:
            size = f"{self.width}x{self.height}"
            message = f"factor={factor!r}: size {size} is not a whole number of blocks"
            raise SettingError(message)
        uneven = first_uneven_block(self.pixels, whole)
        if uneven is not None:
            message = f"factor={factor!r}: the block at {uneven} is not one color"
            raise SettingError(message)
        return Canvas.from_pixels(every_nth(self.pixels, whole))

    def copy(self) -> Canvas:
        """An independent canvas with the same pixels."""
        return Canvas.from_pixels(self.pixels)

    def same_pixels(self, other: Canvas) -> bool:
        """Same size and exactly the same pixels."""
        same_size = (self.width, self.height) == (other.width, other.height)
        return same_size and self.pixels.tobytes() == other.pixels.tobytes()
