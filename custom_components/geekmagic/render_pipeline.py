"""Shared Home Assistant view-rendering pipeline.

One deep entry point (``async_render_view``) for rendering a view through the
device's own frame pipeline: engine readiness gate, view overrides, display
context, layout construction, async input gathering, and executor rendering
(still, problem-checked still, and/or animated GIF).

Used by both the panel preview (``websocket.ws_preview_render``) and the AI
tools (``ai/render.py:async_render``). ``view.py`` stays strictly HA-free.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.util import dt as dt_util

from .animation import frame_timing
from .const import MAX_IMAGE_SIZE
from .engine_probe import async_engine_ready
from .frame import FrameInputs, resolve_display_context
from .problems import Problem, render_checked
from .renderer import Renderer
from .runtime import PREVIEW_IMAGE_TIMEOUT, get_store
from .view import (
    apply_view_overrides,
    assemble_widget_states,
    build_layout,
    layout_widgets,
    render_animated,
    render_still,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant, State

    from .widgets.base import Widget


@dataclass
class RenderedView:
    """Output of rendering a view through the shared HA frame pipeline."""

    image_bytes: bytes
    content_type: str
    width: int
    height: int
    slots: list[list[int]]
    animatable: bool = False
    animated: bool = False
    too_large: bool = False
    gif_bytes: int | None = None
    max_bytes: int = MAX_IMAGE_SIZE
    problems: dict[int, list[Problem]] | None = None
    still_image: bytes | None = None
    gif: bytes | None = None
    loop_seconds: float = 0.0
    fps: int = 0
    frame_count: int = 0


async def async_render_view(
    hass: HomeAssistant,
    view: dict[str, Any],
    *,
    animate: bool = False,
    problems: bool = False,
    include_still: bool = False,
    overrides: Mapping[str, Any] | None = None,
    display_entry: ConfigEntry | None = None,
    get_state: Callable[[str], State | None] | None = None,
    prepare_inputs: Callable[[FrameInputs, list[Widget]], None] | None = None,
    image_timeout: float = PREVIEW_IMAGE_TIMEOUT,
) -> RenderedView:
    """Render ``view`` through the device's own frame pipeline.

    When ``include_still`` is False (the panel preview), an ``animate=True``
    request on an animatable view renders the GIF directly (falling back to its
    first frame as PNG if it exceeds ``MAX_IMAGE_SIZE``) and skips still
    problem checking.

    When ``include_still`` is True (the AI render tool), the still PNG (and its
    ``problems`` when ``problems=True``) is always rendered alongside the
    animation GIF and loop timing metadata for animatable views.
    """
    await async_engine_ready(hass)
    effective_view = apply_view_overrides(view, overrides) if overrides is not None else view
    display_ctx = resolve_display_context(hass, display_entry)
    store = get_store(hass)
    layout = build_layout(effective_view, font_settings=store.font_settings if store else None)
    widgets = layout_widgets(layout)
    animatable = layout.has_animated_widgets()
    slots = [list(slot.rect) for slot in layout.slots]

    inputs = FrameInputs(
        hass,
        fetch_timeout=image_timeout,
        quiet=True,
        display=display_ctx,
    )
    # Templates render last, in the event loop, with no await before
    # the executor job below.
    await inputs.async_gather(widgets)
    if prepare_inputs is not None:
        prepare_inputs(inputs, widgets)
    now = dt_util.now()

    def _render() -> RenderedView:
        renderer = Renderer()
        if get_state is None:
            widget_states = inputs.widget_states(layout)
        else:
            widget_states = assemble_widget_states(
                layout, get_state, inputs, now, display=display_ctx
            )

        still_png: bytes | None = None
        found: dict[int, list[Problem]] | None = None
        if include_still or not (animate and animatable):
            if problems:
                still_img, found = render_checked(renderer, layout, widget_states)
            else:
                still_img = render_still(renderer, layout, widget_states)
            still_png = renderer.to_png(still_img)

        if animate and animatable:
            loops = [
                seconds
                for slot in layout.slots
                if slot.widget is not None
                and slot.widget.is_animated()
                and (seconds := slot.widget.animation_seconds())
            ]
            timing = frame_timing(max(loops, default=None))
            animation = render_animated(renderer, layout, widget_states)
            if animation is not None:
                gif_len = len(animation.gif)
                if animation.fits_upload:
                    return RenderedView(
                        image_bytes=animation.gif,
                        content_type="image/gif",
                        width=renderer.width,
                        height=renderer.height,
                        slots=slots,
                        animatable=True,
                        animated=True,
                        too_large=False,
                        gif_bytes=gif_len,
                        max_bytes=MAX_IMAGE_SIZE,
                        problems=found,
                        still_image=still_png,
                        gif=animation.gif,
                        loop_seconds=timing.loop_seconds,
                        fps=timing.fps,
                        frame_count=timing.frame_count,
                    )
                fallback_png = still_png or renderer.to_png(animation.first_frame)
                return RenderedView(
                    image_bytes=fallback_png,
                    content_type="image/png",
                    width=renderer.width,
                    height=renderer.height,
                    slots=slots,
                    animatable=True,
                    animated=False,
                    too_large=True,
                    gif_bytes=gif_len,
                    max_bytes=MAX_IMAGE_SIZE,
                    problems=found,
                    still_image=still_png or fallback_png,
                    gif=animation.gif,
                    loop_seconds=timing.loop_seconds,
                    fps=timing.fps,
                    frame_count=timing.frame_count,
                )
            # Animation failed: render a still if we haven't already.
            if still_png is None:
                if problems:
                    still_img, found = render_checked(renderer, layout, widget_states)
                else:
                    still_img = render_still(renderer, layout, widget_states)
                still_png = renderer.to_png(still_img)
            return RenderedView(
                image_bytes=still_png,
                content_type="image/png",
                width=renderer.width,
                height=renderer.height,
                slots=slots,
                animatable=True,
                animated=False,
                too_large=False,
                gif_bytes=None,
                max_bytes=MAX_IMAGE_SIZE,
                problems=found,
                still_image=still_png,
                gif=None,
                loop_seconds=timing.loop_seconds,
                fps=timing.fps,
                frame_count=timing.frame_count,
            )

        assert still_png is not None
        return RenderedView(
            image_bytes=still_png,
            content_type="image/png",
            width=renderer.width,
            height=renderer.height,
            slots=slots,
            animatable=animatable,
            animated=False,
            too_large=False,
            gif_bytes=None,
            max_bytes=MAX_IMAGE_SIZE,
            problems=found,
            still_image=still_png,
        )

    return await hass.async_add_executor_job(_render)
