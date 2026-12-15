"""Canvas and image encoding for the Blitz rendering pipeline.

All drawing happens in the Blitz engine (see ``htmldoc.py`` and
``layouts/base.py``); this module only provides the composite canvas
and JPEG/PNG encoding for the device upload.

The canvas is supersampled (``SUPERSAMPLE_SCALE``); Blitz renders each
pass at the matching device-pixel ratio, so the final downscale keeps
edges crisp.
"""

from __future__ import annotations

import math
from io import BytesIO
from typing import TYPE_CHECKING

from PIL import Image

from .const import (
    DEFAULT_JPEG_QUALITY,
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    SUPERSAMPLE_SCALE,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

# JPEG chroma subsampling, as Pillow names it: 0 is 4:4:4. Pillow's default
# 4:2:0 halves the colour resolution, which smears the edges of coloured text
# on a dark background; this costs about 20% more bytes.
JPEG_SUBSAMPLING = 0

# Palette entries an animation may reserve for colours that must survive
# quantization (``Renderer.to_gif(keep_colors=...)``)
MAX_KEEP_COLORS = 16


class Renderer:
    """Provides the composite canvas and encodes the final image."""

    def __init__(self) -> None:
        """Initialize the renderer."""
        self.width = DISPLAY_WIDTH
        self.height = DISPLAY_HEIGHT
        self._scale = SUPERSAMPLE_SCALE

    @property
    def scale(self) -> int:
        """Return the supersampling scale factor."""
        return self._scale

    def _downscale(self, img: Image.Image) -> Image.Image:
        """Downscale supersampled image to final resolution with anti-aliasing."""
        return img.resize((self.width, self.height), Image.Resampling.LANCZOS)

    def finalize(self, img: Image.Image) -> Image.Image:
        """Finalize rendering by downscaling supersampled image.

        Args:
            img: PIL Image at supersampled resolution

        Returns:
            Final anti-aliased image at display resolution
        """
        return self._downscale(img)

    def to_jpeg(
        self,
        img: Image.Image,
        quality: int = DEFAULT_JPEG_QUALITY,
        max_size: int | None = None,
        rotation: int = 0,
    ) -> bytes:
        """Convert image to JPEG bytes with optional size cap.

        Args:
            img: PIL Image
            quality: JPEG quality (0-100)
            max_size: Maximum size in bytes (reduces quality if exceeded)
            rotation: Rotation in degrees (0, 90, 180, 270)

        Returns:
            JPEG image bytes
        """
        from .const import MAX_IMAGE_SIZE

        if max_size is None:
            max_size = MAX_IMAGE_SIZE

        # Finalize (downscale) before export
        final_img = self.finalize(img)

        # Apply rotation if specified
        if rotation:
            final_img = final_img.rotate(-rotation, expand=False)

        # Try at requested quality first
        buffer = BytesIO()
        final_img.save(buffer, format="JPEG", quality=quality, subsampling=JPEG_SUBSAMPLING)
        result = buffer.getvalue()

        # Reduce quality if size exceeds max
        current_quality = quality
        while len(result) > max_size and current_quality > 20:
            current_quality -= 10
            buffer = BytesIO()
            final_img.save(
                buffer, format="JPEG", quality=current_quality, subsampling=JPEG_SUBSAMPLING
            )
            result = buffer.getvalue()

        return result

    def to_gif(
        self,
        frames: list[Image.Image],
        fps: int = 10,
        rotation: int = 0,
        keep_colors: Sequence[tuple[int, int, int]] = (),
    ) -> bytes:
        """Encode supersampled canvases as a looping animated GIF.

        Each frame is downscaled to display resolution and quantized to
        an adaptive palette without dithering (dither speckle shimmers
        between GIF frames and bloats the file).

        ``keep_colors`` (at most ``MAX_KEEP_COLORS``) get palette entries
        of their own: a small but meaningful feature, like the Rain
        Radar's home marker, would otherwise be outvoted by the frame's
        large areas and painted in a nearby tan. Without them the palette
        is exactly the adaptive one.
        """
        if not frames:
            raise ValueError("to_gif needs at least one frame")
        finals = []
        for frame in frames:
            final = self.finalize(frame)
            if rotation:
                final = final.rotate(-rotation, expand=False)
            finals.append(final)
        # One palette for the whole loop: per-frame adaptive palettes
        # bloat the file and shimmer between frames. Sample a handful of
        # frames spread across the loop so animated hues are represented.
        sample_idx = sorted({0, len(finals) // 3, 2 * len(finals) // 3, len(finals) - 1})
        sampler = Image.new("RGB", (self.width, self.height * len(sample_idx)))
        for row, idx in enumerate(sample_idx):
            sampler.paste(finals[idx], (0, row * self.height))
        keep = list(dict.fromkeys(tuple(c) for c in keep_colors))[:MAX_KEEP_COLORS]
        palette = sampler.quantize(colors=256 - len(keep), dither=Image.Dither.NONE)
        if keep:
            adaptive = (palette.getpalette() or [])[: 3 * (256 - len(keep))]
            entries = adaptive + [channel for color in keep for channel in color]
            palette = Image.new("P", (1, 1))
            palette.putpalette(entries)
        processed = [
            final.quantize(colors=256, palette=palette, dither=Image.Dither.NONE)
            for final in finals
        ]
        buffer = BytesIO()
        processed[0].save(
            buffer,
            format="GIF",
            save_all=True,
            append_images=processed[1:],
            duration=max(20, round(1000 / fps)),
            loop=0,
            optimize=True,
        )
        return buffer.getvalue()

    def to_png(self, img: Image.Image, rotation: int = 0) -> bytes:
        """Convert image to PNG bytes.

        Args:
            img: PIL Image
            rotation: Rotation in degrees (0, 90, 180, 270)

        Returns:
            PNG image bytes
        """
        # Finalize (downscale) before export
        final_img = self.finalize(img)

        # Apply rotation if specified
        if rotation:
            final_img = final_img.rotate(-rotation, expand=False)

        buffer = BytesIO()
        final_img.save(buffer, format="PNG")
        return buffer.getvalue()


def compose_overview(pngs: Sequence[bytes]) -> bytes:
    """Lay several screens out in one square PNG, in reading order.

    Square, because whatever shows a display's preview expects its shape.
    """
    if len(pngs) == 1:
        return pngs[0]
    gap = 8
    columns = math.ceil(math.sqrt(len(pngs)))
    rows = math.ceil(len(pngs) / columns)
    side = columns * DISPLAY_WIDTH + (columns - 1) * gap
    top = (side - rows * DISPLAY_HEIGHT - (rows - 1) * gap) // 2
    overview = Image.new("RGB", (side, side), (0, 0, 0))
    for index, png in enumerate(pngs):
        row, column = divmod(index, columns)
        with Image.open(BytesIO(png)) as screen:
            overview.paste(
                screen.convert("RGB"),
                (column * (DISPLAY_WIDTH + gap), top + row * (DISPLAY_HEIGHT + gap)),
            )
    buffer = BytesIO()
    overview.save(buffer, format="PNG")
    return buffer.getvalue()
