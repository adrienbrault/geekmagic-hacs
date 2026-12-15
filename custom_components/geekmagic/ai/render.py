"""Rendering a view for the tools, and serving the images behind short links.

Through the device's own frame pipeline, as the panel's preview renders,
with what the image shows but nothing raised (text a cell cuts off) and,
for an animated view, its GIF and a sheet of its frames. The images are
kept for a few minutes under unguessable names, served without a login.
"""

from __future__ import annotations

import math
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from io import BytesIO
from typing import TYPE_CHECKING, Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers.http import KEY_HASS
from homeassistant.util.hass_dict import HassKey
from PIL import Image as PILImage

from ..const import DOMAIN
from ..render_pipeline import async_render_view
from .drafts import Draft, apply_histories

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from homeassistant.config_entries import ConfigEntry

    from ..frame import FrameInputs
    from ..problems import Problem
    from ..widgets.base import Widget


# Rendered images (stills, an animation's frames, its GIF), by unguessable
# file name ("<token>.png"), until they expire.
DATA_RENDERS: HassKey[dict[str, tuple[float, bytes]]] = HassKey(f"{DOMAIN}_llm_renders")
DATA_RENDER_VIEW: HassKey[bool] = HassKey(f"{DOMAIN}_llm_render_view")
RENDER_URL = "/api/geekmagic/render/{name}"
RENDER_TTL = timedelta(minutes=10)
MAX_RENDERS = 30
_RENDER_TYPES = {"png": "image/png", "gif": "image/gif"}
# An animated view's loop, as one still an agent can look at: this many
# frames spread over the loop, in a grid this many wide
SHEET_FRAMES = 8
_SHEET_COLUMNS = 4  # 5 past 8 frames
_SHEET_GAP_PX = 4


@dataclass
class Rendered:
    """A view's still, what its widgets could not draw, and its loop if it animates."""

    png: bytes
    problems: dict[int, list[Problem]]
    animated: bool = False
    loop_seconds: float = 0.0
    fps: int = 0
    frame_count: int = 0
    gif: bytes | None = None  # None while animated: a frame failed
    sheet: bytes | None = None
    sheet_frames: int = 0


async def async_render(
    hass: HomeAssistant,
    view: dict[str, Any],
    draft: Draft | None = None,
    sheet_frames: int = SHEET_FRAMES,
    *,
    display_entry: ConfigEntry | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> Rendered:
    """``view`` as a device showing it is sent: the still as a PNG, and its GIF.

    Through the device's own frame pipeline (``frame``), like the panel's
    preview (``websocket.ws_preview_render``), unless a draft's stand-in
    states, forecasts or histories replace some inputs. With it, by slot,
    what the widgets could not draw (a template error, a widget that
    failed), text that runs past its cell, and text an HTML cell's default
    fitting cuts with "…" even at its minimum. A view with animated
    widgets also gets the GIF a display with Animations on is sent, and
    a sheet of its frames.
    """

    def _prepare_inputs(inputs: FrameInputs, widgets: list[Widget]) -> None:
        if draft is None:
            return
        if draft.forecasts:
            inputs.weather_forecasts.update(draft.forecasts)
        if draft.histories:
            apply_histories(inputs, widgets, draft.histories)
        _drop_unavailable_pictures(inputs, draft.get_state)

    rendered_view = await async_render_view(
        hass,
        view,
        animate=True,
        problems=True,
        include_still=True,
        overrides=overrides,
        display_entry=display_entry,
        get_state=draft.get_state if draft is not None else None,
        prepare_inputs=_prepare_inputs if draft is not None else None,
    )
    rendered = Rendered(
        png=rendered_view.still_image or rendered_view.image_bytes,
        problems=rendered_view.problems or {},
        animated=rendered_view.animatable,
        loop_seconds=rendered_view.loop_seconds,
        fps=rendered_view.fps,
        frame_count=rendered_view.frame_count,
        gif=rendered_view.gif,
    )
    if rendered_view.gif is not None and rendered_view.fps > 0:
        gif_bytes = rendered_view.gif
        fps = rendered_view.fps

        def _build_sheet() -> tuple[int, bytes]:
            frames = gif_frames(gif_bytes, fps)
            count = min(sheet_frames, len(frames))
            return count, _frame_sheet(frames, count)

        rendered.sheet_frames, rendered.sheet = await hass.async_add_executor_job(_build_sheet)
    return rendered


def _drop_unavailable_pictures(
    inputs: FrameInputs, get_state: Callable[[str], State | None] | None
) -> None:
    """A picture whose entity is stood in as unavailable isn't shown, as with a real one.

    Cameras, players, ``image.*`` entities, and Image widget sources that
    name an entity (a URL source has no state, so it stays).
    """
    if get_state is None:
        return
    for images in (
        inputs.camera_images,
        inputs.media_images,
        inputs.entity_images,
        inputs.source_images,
    ):
        for entity_id in list(images):
            if (state := get_state(entity_id)) is not None and state.state == STATE_UNAVAILABLE:
                del images[entity_id]


def gif_frames(gif: bytes, fps: int) -> list[PILImage.Image]:
    """The loop's frames as the device plays them, one per tick, decoded from its GIF.

    The encoder merges identical consecutive frames into one longer frame
    (a radar holding its newest image); each is repeated for the ticks
    its duration spans (``Renderer.to_gif`` writes ``1000 / fps`` ms per
    tick), so frames spread over the loop are spread over its time.
    """
    tick_ms = max(20, round(1000 / fps))
    frames: list[PILImage.Image] = []
    with PILImage.open(BytesIO(gif)) as image:
        for index in range(getattr(image, "n_frames", 1)):
            image.seek(index)
            frame = image.convert("RGB")
            ticks = max(1, round(image.info.get("duration", tick_ms) / tick_ms))
            frames.extend([frame] * ticks)
    return frames


def _frame_sheet(frames: list[PILImage.Image], count: int) -> bytes:
    """``count`` of the GIF's frames, spread evenly over the loop, in one PNG grid."""
    count = max(1, min(count, len(frames)))
    picks = [frames[index * len(frames) // count] for index in range(count)]
    columns = min(_SHEET_COLUMNS if count <= SHEET_FRAMES else _SHEET_COLUMNS + 1, count)
    rows = math.ceil(count / columns)
    width, height = picks[0].size
    sheet = PILImage.new(
        "RGB",
        (
            columns * width + (columns - 1) * _SHEET_GAP_PX,
            rows * height + (rows - 1) * _SHEET_GAP_PX,
        ),
        (96, 96, 96),
    )
    for index, frame in enumerate(picks):
        row, column = divmod(index, columns)
        position = (column * (width + _SHEET_GAP_PX), row * (height + _SHEET_GAP_PX))
        sheet.paste(frame, position)
    buffer = BytesIO()
    sheet.save(buffer, format="PNG")
    return buffer.getvalue()


@callback
def async_publish_render(hass: HomeAssistant, image: bytes, ext: str = "png") -> str | None:
    """Keep ``image`` (a PNG, or a GIF) for ``RENDER_TTL`` and return a short link to it.

    The link is a capability, like the camera proxy's access tokens: an
    unguessable token (128 bits) that serves this one image, without an
    auth header, for ten minutes. Short, because an agent copies it into
    whatever fetches images for it (a signed path's JWT was ~300 more
    characters to copy exactly). None when the view isn't served (no
    HTTP at setup).
    """
    if not hass.data.get(DATA_RENDER_VIEW):
        return None
    renders = hass.data.setdefault(DATA_RENDERS, {})
    now = time.monotonic()
    for name in [n for n, (expires, _) in renders.items() if expires < now]:
        del renders[name]
    while len(renders) >= MAX_RENDERS:
        del renders[next(iter(renders))]
    name = f"{secrets.token_urlsafe(16)}.{ext}"
    renders[name] = (now + RENDER_TTL.total_seconds(), image)

    return f"{_base_url(hass)}{RENDER_URL.format(name=name)}"


def _base_url(hass: HomeAssistant) -> str:
    """The origin the caller used (MCP), else Home Assistant's configured URL."""
    from homeassistant.helpers.http import current_request  # noqa: PLC0415
    from homeassistant.helpers.network import NoURLAvailableError, get_url  # noqa: PLC0415

    if (request := current_request.get()) is not None:
        return str(request.url.origin())
    try:
        return get_url(hass)
    except NoURLAvailableError:
        return ""


class RenderImageView(HomeAssistantView):
    """Serves a render to whoever holds its link (``async_publish_render``)."""

    url = RENDER_URL
    name = "api:geekmagic:render"
    requires_auth = False

    async def get(self, request: web.Request, name: str) -> web.Response:
        """The image, or 404 once it expired."""
        hass = request.app[KEY_HASS]
        render = hass.data.get(DATA_RENDERS, {}).get(name)
        if render is None or render[0] < time.monotonic():
            return web.Response(status=404)
        return web.Response(
            body=render[1],
            content_type=_RENDER_TYPES[name.rpartition(".")[2]],
            headers={"Cache-Control": "no-store"},
        )
