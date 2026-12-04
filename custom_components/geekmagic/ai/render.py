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
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey
from PIL import Image as PILImage

from ..animation import frame_timing
from ..cellcheck import cell_warnings
from ..const import DOMAIN
from ..engine_probe import async_engine_ready
from ..frame import FrameInputs
from ..htmldoc import TEXT_FIT_MIN_PX
from ..renderer import Renderer
from ..view import (
    assemble_widget_states,
    build_layout,
    layout_widgets,
    render_animated,
    render_still,
)
from ..websocket import PREVIEW_IMAGE_TIMEOUT
from .drafts import Draft, apply_histories

if TYPE_CHECKING:
    from collections.abc import Callable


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


# What each cellcheck warning means on the display
_WHERE = {
    "overflow": "runs past the side of the cell",
    "cut": "is cut off by the top or bottom of the cell",
    "ellipsis": f'doesn\'t fit even at {TEXT_FIT_MIN_PX}px and is cut with "…"',
}


@dataclass
class Rendered:
    """A view's still, what its widgets could not draw, and its loop if it animates."""

    png: bytes
    problems: dict[int, list[str]]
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
    await async_engine_ready(hass)
    layout = build_layout(view)
    widgets = layout_widgets(layout)
    inputs = FrameInputs(hass, fetch_timeout=PREVIEW_IMAGE_TIMEOUT, quiet=True)
    # Templates render last, in the event loop, with no await before
    # the executor job below.
    await inputs.async_gather(widgets)
    if draft is not None and draft.forecasts:
        inputs.weather_forecasts.update(draft.forecasts)
    if draft is not None and draft.histories:
        apply_histories(inputs, widgets, draft.histories)
    if draft is not None:
        _drop_unavailable_pictures(inputs, draft.get_state)
    get_state = draft.get_state if draft is not None else None
    now = dt_util.now()
    problems: dict[int, list[str]] = {}

    def _render() -> Rendered:
        renderer = Renderer()
        if get_state is None:
            states = inputs.widget_states(layout)
        else:
            states = assemble_widget_states(layout, get_state, inputs, now)
        png = renderer.to_png(render_still(renderer, layout, states, problems))
        # What the image shows but nothing raised: text the cell cuts
        for warning in cell_warnings(layout, states):
            texts = ", ".join(
                f'"{text}" by {px}px' if px else f'"{text}"'
                for text, px in zip(
                    warning.items,
                    warning.past_px or (0,) * len(warning.items),
                    strict=True,
                )
            )
            problems.setdefault(warning.slot, []).append(f"text {_WHERE[warning.kind]}: {texts}")
        rendered = Rendered(png, problems)
        if layout.has_animated_widgets():
            loops = [
                seconds
                for slot in layout.slots
                if slot.widget is not None
                and slot.widget.is_animated()
                and (seconds := slot.widget.animation_seconds())
            ]
            timing = frame_timing(max(loops, default=None))
            rendered.animated = True
            rendered.loop_seconds = timing.loop_seconds
            rendered.fps = timing.fps
            rendered.frame_count = timing.frame_count
            if (animation := render_animated(renderer, layout, states)) is not None:
                rendered.gif = animation.gif
                frames = gif_frames(animation.gif, timing.fps)
                rendered.sheet_frames = min(sheet_frames, len(frames))
                rendered.sheet = _frame_sheet(frames, rendered.sheet_frames)
        return rendered

    return await hass.async_add_executor_job(_render)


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
