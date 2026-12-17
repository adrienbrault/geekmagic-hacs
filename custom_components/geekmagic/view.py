"""A view, built and painted: the Home-Assistant-free half of a frame.

``frame.py`` fetches what a frame reads from Home Assistant (pictures,
history, forecasts, templates); everything here works on what was
fetched, so tools without Home Assistant (the offline view renderer)
build, assemble and paint a view through the same code as the device:

- ``build_layout``: a view config to a layout with its theme and widgets
- ``assemble_widget_states``: each placed widget's ``WidgetState`` from
  entity states and a ``FrameData`` (``frame.FrameInputs`` is one)
- ``render_still``: the painted frame
- ``render_animated``: the looping GIF of a view with animated widgets

HA-free on purpose, like everything the engine self-test child reaches:
no ``homeassistant`` import, and the engine only through
``engine.get_engine()`` (never at import time).
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING, Any, Literal, Protocol

from PIL import Image as PILImage

from .animation import frame_timing
from .const import (
    CONF_CUSTOM_SLOTS,
    CONF_LAYOUT,
    CONF_SCREEN_THEME,
    CONF_WIDGETS,
    LAYOUT_CUSTOM,
    LAYOUT_FULLSCREEN,
    LAYOUT_GRID_2X2,
    LAYOUT_GRID_2X3,
    LAYOUT_GRID_3X2,
    LAYOUT_GRID_3X3,
    LAYOUT_HERO,
    LAYOUT_HERO_BL,
    LAYOUT_HERO_BR,
    LAYOUT_HERO_SIMPLE,
    LAYOUT_HERO_TL,
    LAYOUT_HERO_TR,
    LAYOUT_SIDEBAR_LEFT,
    LAYOUT_SIDEBAR_RIGHT,
    LAYOUT_SPLIT_H,
    LAYOUT_SPLIT_H_1_2,
    LAYOUT_SPLIT_H_2_1,
    LAYOUT_SPLIT_V,
    LAYOUT_THREE_COLUMN,
    LAYOUT_THREE_ROW,
    MAX_IMAGE_SIZE,
    SUPERSAMPLE_SCALE,
    THEME_WATCHOS,
)
from .htmldoc import image_data_uri
from .layouts.corner_hero import HeroCornerBL, HeroCornerBR, HeroCornerTL, HeroCornerTR
from .layouts.custom import CustomLayout
from .layouts.fullscreen import FullscreenLayout
from .layouts.grid import Grid2x2, Grid2x3, Grid3x2, Grid3x3
from .layouts.hero import HeroLayout
from .layouts.hero_simple import HeroSimpleLayout
from .layouts.sidebar import SidebarLeft, SidebarRight
from .layouts.split import (
    SplitHorizontal,
    SplitHorizontal1To2,
    SplitHorizontal2To1,
    SplitVertical,
    ThreeColumnLayout,
    ThreeRowLayout,
)
from .typography import resolve_theme_font
from .widgets import build_widget, entity_in_options, stored_slot
from .widgets.camera import CameraWidget
from .widgets.candlestick import CandlestickWidget
from .widgets.chart import ChartWidget
from .widgets.html import HtmlWidget
from .widgets.image import ImageWidget
from .widgets.media import MediaWidget
from .widgets.radar import RadarWidget
from .widgets.state import (
    WidgetState,
    build_entity_states,
    empty_display_context,
    snapshot_entity,
)
from .widgets.theme import get_theme
from .widgets.weather import WeatherWidget

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from PIL import Image

    from .layouts.base import Layout, Slot
    from .radar_tiles import RadarCell, RadarSnapshot
    from .renderer import Renderer
    from .widgets.base import Widget

LAYOUT_CLASSES: dict[str, type[Layout]] = {
    LAYOUT_GRID_2X2: Grid2x2,
    LAYOUT_GRID_2X3: Grid2x3,
    LAYOUT_GRID_3X2: Grid3x2,
    LAYOUT_GRID_3X3: Grid3x3,
    LAYOUT_HERO: HeroLayout,
    LAYOUT_SPLIT_H: SplitHorizontal,
    LAYOUT_SPLIT_V: SplitVertical,
    LAYOUT_SPLIT_H_1_2: SplitHorizontal1To2,
    LAYOUT_SPLIT_H_2_1: SplitHorizontal2To1,
    LAYOUT_THREE_COLUMN: ThreeColumnLayout,
    LAYOUT_THREE_ROW: ThreeRowLayout,
    LAYOUT_FULLSCREEN: FullscreenLayout,
    LAYOUT_HERO_SIMPLE: HeroSimpleLayout,
    LAYOUT_SIDEBAR_LEFT: SidebarLeft,
    LAYOUT_SIDEBAR_RIGHT: SidebarRight,
    LAYOUT_HERO_TL: HeroCornerTL,
    LAYOUT_HERO_TR: HeroCornerTR,
    LAYOUT_HERO_BL: HeroCornerBL,
    LAYOUT_HERO_BR: HeroCornerBR,
}

_LOGGER = logging.getLogger(__name__)

PictureKind = Literal["camera", "media"]


def apply_view_overrides(
    view_config: dict[str, Any],
    overrides: Mapping[str, Mapping[str, Any]] | None,
) -> dict[str, Any]:
    """Return ``view_config`` with per-display slot overrides applied.

    ``overrides`` maps stringified slot indices (``"0"``, ``"1"``, ...) to a
    mapping of ``entity_id`` and/or ``label``. Never mutates ``view_config``
    so shared store views stay untouched. Values are stripped exactly as
    ``services.normalize_slot_overrides`` does when the option is saved, so
    a preview and the persisted view agree on what an override says.
    """
    if not overrides:
        return view_config
    widgets = view_config.get(CONF_WIDGETS)
    if not isinstance(widgets, list):
        return view_config

    new_widgets: list[dict[str, Any]] = []
    changed = False
    for widget in widgets:
        if not isinstance(widget, dict):
            new_widgets.append(widget)
            continue
        slot = stored_slot(widget)
        slot_override = overrides.get(str(slot)) if slot is not None else None
        if not isinstance(slot_override, Mapping):
            new_widgets.append(widget)
            continue
        updated = dict(widget)
        entity_id = slot_override.get("entity_id")
        if isinstance(entity_id, str) and (entity_id := entity_id.strip()):
            updated["entity_id"] = entity_id
            raw_options = updated.get("options")
            if entity_in_options(updated.get("type")) or (
                isinstance(raw_options, dict) and "entity_id" in raw_options
            ):
                opts = dict(raw_options) if isinstance(raw_options, dict) else {}
                opts["entity_id"] = entity_id
                updated["options"] = opts
            changed = True
        label = slot_override.get("label")
        if isinstance(label, str) and (label := label.strip()):
            updated["label"] = label
            changed = True
        new_widgets.append(updated)

    if not changed:
        return view_config
    return {**view_config, CONF_WIDGETS: new_widgets}


def build_layout(
    view_config: dict[str, Any], *, font_settings: dict[str, Any] | None = None
) -> Layout:
    """Build a view's layout, theme and widgets.

    An unknown layout falls back to a 2x2 grid, a view without a theme gets
    the default one, a view without widgets shows a clock, and widgets
    beyond the layout's slots (or of an unknown type) are left out.
    """
    layout_type = view_config.get(CONF_LAYOUT, LAYOUT_GRID_2X2)
    if layout_type == LAYOUT_CUSTOM:
        layout: Layout = CustomLayout(custom_slots=view_config.get(CONF_CUSTOM_SLOTS))
    else:
        layout_class = LAYOUT_CLASSES.get(layout_type, Grid2x2)
        layout = layout_class()
    layout.theme = resolve_theme_font(
        get_theme(view_config.get(CONF_SCREEN_THEME, THEME_WATCHOS)), font_settings
    )

    widgets_config = view_config.get(CONF_WIDGETS, [])
    if not widgets_config:
        widgets_config = [{"type": "clock", "slot": 0}]

    for widget_config in widgets_config:
        slot = stored_slot(widget_config)
        # Unreadable, negative or beyond the layout: not shown (a negative
        # index would land in the LAST slot)
        if slot is None or not 0 <= slot < layout.get_slot_count():
            continue
        widget = build_widget(widget_config)
        if widget is not None:
            layout.set_widget(slot, widget)

    return layout


def layout_widgets(layout: Layout) -> list[Widget]:
    """The widgets placed in a layout, in slot order."""
    return [slot.widget for slot in layout.slots if slot.widget is not None]


def fit_picture(image: Image.Image, rect: tuple[int, int, int, int]) -> Image.Image:
    """A copy of ``image`` no larger than covering the cell ``rect`` needs.

    The cell renders at ``SUPERSAMPLE_SCALE``; the picture keeps enough
    pixels to fill it edge to edge (``object-fit: cover``) at that scale,
    so it never looks softer than a Camera widget's, and nothing more.
    Always a copy: the source may be shared with another widget's state.
    """
    x1, y1, x2, y2 = rect
    width = max(1, x2 - x1) * SUPERSAMPLE_SCALE
    height = max(1, y2 - y1) * SUPERSAMPLE_SCALE
    scale = max(width / image.width, height / image.height)
    if scale >= 1.0:
        return image.copy()
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image.resize(size, PILImage.Resampling.LANCZOS)


def render_still(
    renderer: Renderer,
    layout: Layout,
    widget_states: dict[int, WidgetState],
    problems: dict[int, list[str]] | None = None,
    cells: list[tuple[Slot, str, bool]] | None = None,
) -> Image.Image:
    """Paint a layout's still frame (blocking: run in the executor).

    ``problems`` collects, by slot, what a widget could not draw.
    ``cells``: documents already built by ``Layout.cell_documents``, for
    a caller that checks the same cells (``problems.render_checked``).
    """
    return layout.render_image(renderer, widget_states, problems, cells)


@dataclass(frozen=True)
class Animation:
    """A view's animation loop: its first frame and its GIF.

    ``first_frame`` is the supersampled canvas at t=0, the still a device
    gets when the GIF can't go out. The other frames live only in the GIF.
    """

    first_frame: Image.Image
    gif: bytes

    @property
    def fits_upload(self) -> bool:
        """Whether the GIF fits the device's upload budget.

        The frame cap bounds typical output but not the encoded byte size:
        high-entropy content can still blow it. Over budget, the first
        frame goes out as a still instead.
        """
        return len(self.gif) <= MAX_IMAGE_SIZE


@dataclass(frozen=True)
class AnimationMemo:
    """A layout's last animation loop and the exact input it came from."""

    key: tuple
    animation: Animation


def render_animated(
    renderer: Renderer,
    layout: Layout,
    widget_states: dict[int, WidgetState],
    rotation: int = 0,
) -> Animation | None:
    """Render a view's animation loop (blocking: run in the executor).

    None when the engine failed a frame: callers fall back to the still.
    Over the upload budget, the loop is drawn again from the cells'
    lighter states (``Widget.lighter_animation``: a radar's stepped
    frames) rather than giving the device a still.

    Memoized per layout (``Layout.animation_memo``, one loop each), on
    its exact input: a digest of the layers handed to the engine (every
    document, rect and glow pass, ``Layout.animation_layers``), the frame
    times, the canvas size and background, and the GIF's rate, rotation
    and kept colours. Renders are deterministic, so a view whose
    documents did not change (a radar between two snapshots) costs
    building them and one comparison, not every frame and the encoding
    again; anything drawn differently changes a document and renders
    anew. The lighter states are left out of the key: they are derived
    from the states the layers were built from
    (``Widget.lighter_animation``), so the primary digest covers them —
    and their layers are built only when a loop actually goes over the
    upload budget and needs the fallback. A failed render is not
    remembered.
    """
    # The loop is the longest any animated widget asks for (ambient
    # animations want 2-4s; a short loop would visibly jump).
    requested = [
        slot.widget.animation_seconds()
        for slot in layout.slots
        if slot.widget is not None and slot.widget.is_animated()
    ]
    timing = frame_timing(max((s for s in requested if s), default=None))
    layers = layout.animation_layers(renderer, widget_states)
    # Cheap: swaps states, builds no documents. The fallback's layers are
    # built below, and only when the loop is over budget.
    lighter = _lighter_states(layout, widget_states)
    keep_colors = layout.animation_key_colors()
    key = (
        _layers_digest(layers),
        timing.times,
        timing.fps,
        rotation,
        tuple(keep_colors),
        (layout.width, layout.height, layout.theme.background),
        (renderer.width, renderer.height, renderer.scale),
    )
    memo = layout.animation_memo
    if memo is not None and memo.key == key:
        return memo.animation
    times = list(timing.times)
    frames = layout.render_animation(renderer, widget_states, times, layers=layers)
    if not frames:
        return None
    gif = renderer.to_gif(frames, fps=timing.fps, rotation=rotation, keep_colors=keep_colors)
    if len(gif) > MAX_IMAGE_SIZE and lighter is not None:
        # Over the budget: the cells' lighter loops rather than a still
        _LOGGER.debug("Animated GIF is %d bytes: rendering the lighter loop", len(gif))
        fallback = layout.render_animation(
            renderer, lighter, times, layers=layout.animation_layers(renderer, lighter)
        )
        if fallback:
            frames = fallback
            gif = renderer.to_gif(
                frames, fps=timing.fps, rotation=rotation, keep_colors=keep_colors
            )
    animation = Animation(frames[0], gif)
    layout.animation_memo = AnimationMemo(key, animation)
    return animation


def _layers_digest(layers: list[dict]) -> str:
    """A stable digest of the layers handed to the engine.

    Every cell document carries its pictures as data: URIs, so keeping
    the layers themselves in a memo key would pin each animated layout's
    last loop's worth of base64 for as long as the integration lives —
    one of them per layout, never released. A digest is 64 characters.

    Every value is tagged with its type and containers are walked, so
    ``["ab"]`` and ``["a", "b"]`` cannot collide.
    """
    digest = hashlib.sha256()

    def feed(value: object) -> None:
        if isinstance(value, str):
            digest.update(b"s" + value.encode("utf-8", "replace"))
        elif isinstance(value, bytes):
            digest.update(b"b" + value)
        elif isinstance(value, dict):
            digest.update(b"d")
            for key, item in value.items():
                feed(key)
                feed(item)
        elif isinstance(value, list | tuple):
            digest.update(b"l" if isinstance(value, list) else b"t")
            for item in value:
                feed(item)
        else:
            digest.update(b"o" + repr(value).encode("ascii", "replace"))

    feed(layers)
    return digest.hexdigest()


def _lighter_states(
    layout: Layout, widget_states: dict[int, WidgetState]
) -> dict[int, WidgetState] | None:
    """The states with every animated cell that offers one on its lighter loop.

    None when no cell has one (nothing smaller to try).
    """
    swapped = {}
    for slot in layout.slots:
        state = widget_states.get(slot.index)
        if slot.widget is None or state is None or not slot.widget.is_animated():
            continue
        if (lighter := slot.widget.lighter_animation(state)) is not None:
            swapped[slot.index] = lighter
    return {**widget_states, **swapped} if swapped else None


class FrameData(Protocol):
    """What a frame's widgets read besides entity states, already fetched.

    ``frame.FrameInputs`` gathers it from Home Assistant; anything else
    (a states file) can provide the same shape.
    """

    @property
    def chart_history(self) -> Mapping[tuple[str, float], list[float]]:
        """(entity_id, hours) -> resampled history (charts, HTML ``history()``)."""
        ...

    @property
    def candlestick_data(
        self,
    ) -> Mapping[tuple[str, int, int], list[tuple[float, float, float, float]]]:
        """(entity_id, interval seconds, candle count) -> OHLC candles."""
        ...

    @property
    def weather_forecasts(self) -> Mapping[str, list[dict[str, Any]]]:
        """entity_id -> daily forecast (weather widgets, HTML ``forecast()``)."""
        ...

    @property
    def source_images(self) -> Mapping[str, Image.Image]:
        """Image widget source -> picture."""
        ...

    @property
    def radar(self) -> Mapping[Widget, RadarSnapshot]:
        """Rain Radar widget -> its location's snapshot (``radar_tiles``)."""
        ...

    @property
    def templates(self) -> Mapping[Widget, dict[str, str]]:
        """Widget -> its rendered label / text templates."""
        ...

    def picture(self, entity_id: str, kind: PictureKind) -> Image.Image | None:
        """An entity's picture: ``media`` is album art, ``camera`` anything else."""
        ...


def is_media_player(entity_id: str) -> bool:
    return entity_id.startswith("media_player.")


def assemble_widget_states(
    layout: Layout,
    get_state: Callable[[str], Any],
    data: FrameData,
    now: datetime,
    display: Mapping[str, str] | None = None,
) -> dict[int, WidgetState]:
    """Each placed widget's ``WidgetState`` (blocking: run in the executor).

    Entities come from ``get_state`` (``hass.states.get`` or a lookalike),
    everything else from ``data``. ``now`` is the frame's one instant,
    shared by every widget.
    """
    states: dict[int, WidgetState] = {}
    display_ctx = dict(display) if display is not None else empty_display_context()
    lookup = partial(snapshot_entity, get_state)

    for slot in layout.slots:
        widget = slot.widget
        if widget is None:
            continue

        # Snapshot primary + additional entity dependencies
        primary_entity, additional = build_entity_states(get_state, widget)
        entity_id = widget.config.entity_id

        history: list[float] = []
        if isinstance(widget, ChartWidget) and entity_id:
            history = data.chart_history.get((entity_id, widget.hours), [])

        candlestick_data: list[tuple[float, float, float, float]] = []
        if isinstance(widget, CandlestickWidget) and entity_id:
            candlestick_data = data.candlestick_data.get(
                (entity_id, widget.interval_seconds, widget.candle_count), []
            )

        image = None
        if isinstance(widget, CameraWidget) and entity_id:
            image = data.picture(entity_id, "camera")
        elif isinstance(widget, MediaWidget) and entity_id:
            image = data.picture(entity_id, "media")
        elif isinstance(widget, ImageWidget):
            image = data.source_images.get(widget.source)

        forecast: list[dict[str, Any]] = []
        if isinstance(widget, WeatherWidget) and entity_id:
            forecast = data.weather_forecasts.get(entity_id, [])

        radar: RadarCell | None = None
        if isinstance(widget, RadarWidget) and (snapshot := data.radar.get(widget)) is not None:
            radar = _radar_cell(snapshot, slot.rect, widget)

        html_data: dict[str, Any] = {}
        if isinstance(widget, HtmlWidget):
            html_data = _html_data(widget, slot.rect, data)

        states[slot.index] = WidgetState(
            entity=primary_entity,
            entities=additional,
            history=history,
            candlestick_data=candlestick_data,
            image=image,
            forecast=forecast,
            now=now,
            templates=data.templates.get(widget, {}),
            display=display_ctx,
            lookup_entity=lookup,
            radar=radar,
            **html_data,
        )

    return states


def _html_data(
    widget: HtmlWidget, rect: tuple[int, int, int, int], data: FrameData
) -> dict[str, Any]:
    """What an HTML widget's ``forecast()`` / ``history()`` / ``picture()`` read.

    Pictures become data: URIs here, in the executor, fitted to the
    cell (``fit_picture``) so the cell document stays small.
    """
    pictures: dict[str, str] = {}
    for entity_id in widget.picture_entities:
        kind: PictureKind = "media" if is_media_player(entity_id) else "camera"
        if (image := data.picture(entity_id, kind)) is not None:
            pictures[entity_id] = image_data_uri(fit_picture(image, rect))
    return {
        "forecasts": {
            entity_id: data.weather_forecasts[entity_id]
            for entity_id in widget.forecast_entities
            if entity_id in data.weather_forecasts
        },
        "histories": {
            series: data.chart_history[series]
            for series in widget.history_series
            if series in data.chart_history
        },
        "pictures": pictures,
    }


def _radar_cell(
    snapshot: RadarSnapshot, rect: tuple[int, int, int, int], widget: RadarWidget
) -> RadarCell | None:
    """The radar snapshot cut to a cell; None (the placeholder) if it can't be.

    Decoding (and the smooth animation's in-between moments) happens
    here, in the executor, once per snapshot, cell size and set of
    moments. A corrupt tile costs this cell only, never the frame.
    """
    x1, y1, x2, y2 = rect
    width, height = max(1, x2 - x1), max(1, y2 - y1)
    try:
        cell = snapshot.for_cell(width, height, widget.frame_times(snapshot.times))
        if not (widget.animate and widget.smooth and len(cell.frames) > 1):
            return cell
        stepped = snapshot.for_cell(width, height, widget.frame_times(snapshot.times, smooth=False))
        return replace(cell, smooth=True, fallback=stepped)
    except Exception:
        _LOGGER.exception("Could not prepare the rain radar images")
        return None
