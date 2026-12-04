"""HTML widget — user-authored HTML/CSS with Jinja templating.

The whole rendering pipeline is Blitz-based; this widget simply passes
the user's (Jinja-rendered) markup through as the cell fragment, behind
one default: text too wide for its box shrinks to fit
(``TEXT_FIT_STYLE``), which the template's own CSS can override. The
pipeline wraps it with the theme's CSS variables, the fluid kit, and
theme chrome, so user templates can use ``var(--text-primary)``,
``.cell`` / ``.t-hero`` / ``.hide-short`` etc. directly.

Templates read the same data as the built-in widgets (``forecast()``,
``history()``, ``picture()``) and draw with their helpers (``ring()``,
``sparkline()``, ``icon()``, ... from ``_htmlkit``). ``FrameInputs``
fetches the data ahead of the render for every call whose entity id (and
``hours``) is a quoted literal, and hands it over in ``WidgetState``.
"""

from __future__ import annotations

import logging
import re
from functools import cache
from html import escape
from typing import TYPE_CHECKING, Any, ClassVar

from jinja2 import TemplateSyntaxError, meta, nodes
from jinja2.sandbox import SandboxedEnvironment

from ..history import CHART_RESAMPLE_BUCKETS, Series, series_range
from ..htmldoc import TEXT_FIT_CSS, TEXT_FIT_MIN_PX, CellContext, mdi_span
from ._htmlkit import template_helpers
from .base import Widget, WidgetConfig
from .state import WidgetState
from .weather import _condition_label, _condition_visual, _parse_forecast_day_name

if TYPE_CHECKING:
    from collections.abc import Iterable

_LOGGER = logging.getLogger(__name__)

# Entity references inside the Jinja template, e.g. states('sensor.temp'),
# state_attr("climate.living", "current_temperature") or
# is_state('light.kitchen', 'on'). Used to declare entity dependencies so
# the coordinator pre-fetches them into WidgetState.
_ENTITY_REF_RE = re.compile(r"""\b(?:states|state_attr|is_state)\(\s*['"]([^'"]+)['"]""")

# Data functions, fetched ahead of the render when their arguments are
# literals: forecast('weather.home'), picture('camera.door'),
# history('sensor.power'), history('sensor.power', 6) and
# history('sensor.power', hours=0.5).
_FORECAST_REF_RE = re.compile(r"""\bforecast\(\s*['"]([^'"]+)['"]\s*\)""")
_PICTURE_REF_RE = re.compile(r"""\bpicture\(\s*['"]([^'"]+)['"]\s*\)""")
_HISTORY_REF_RE = re.compile(
    r"""\bhistory\(\s*['"]([^'"]+)['"]\s*"""
    r"""(?:,\s*(?:hours\s*=\s*)?(\d+(?:\.\d*)?|\.\d+)\s*)?\)"""
)

# history(): the window when no ``hours`` is given, and the longest one.
# The recorder is queried on every refresh, so the cap is the Chart
# widget's longest period.
HISTORY_DEFAULT_HOURS = 24.0
HISTORY_MAX_HOURS = 24.0
# Most points history() returns: the Chart widget's resampling (evenly
# spaced, time-weighted averages, oldest first; fewer when the entity's
# history starts inside the window).
HISTORY_POINTS = CHART_RESAMPLE_BUCKETS


def history_hours(value: Any) -> float | None:
    """A history() window as the float that keys its series; None if out of range."""
    try:
        hours = float(value)
    except (TypeError, ValueError):
        return None
    # NaN fails both comparisons
    if not 0 < hours <= HISTORY_MAX_HOURS:
        return None
    return hours


# Prefixed to every fragment: text fits by default (``TEXT_FIT_CSS``), and
# the template's own CSS comes later in the cell document, so it wins.
TEXT_FIT_STYLE = f"<style>{TEXT_FIT_CSS}</style>"


def _unique(items: Iterable[Any]) -> list[Any]:
    """``items`` without repeats, in first-seen order."""
    return list(dict.fromkeys(items))


def _forecast_days(days: list[dict[str, Any]], state: WidgetState) -> list[dict[str, Any]]:
    """Copies of forecast entries, plus what a template can't derive itself.

    ``day`` is the weekday (``Mon``) in Home Assistant's timezone, as the
    Weather widget shows it; ``label`` is its condition in words
    (``Partly Cloudy``); ``icon`` and ``color`` are the Weather widget's
    glyph and theme role for the entry's condition. The cached
    entries are shared by every display, so they are never handed out.
    """
    tz = state.now.tzinfo if state.now else None
    result = []
    for index, day in enumerate(days):
        if not isinstance(day, dict):
            continue
        # The Weather widget's visual: a day it can't depict (no condition,
        # unknown, a provider's own string) gets the muted no-data glyph
        condition = day.get("condition")
        icon, color = _condition_visual(condition)
        result.append(
            {
                **day,
                "day": _parse_forecast_day_name(day.get("datetime", ""), f"D{index + 1}", tz),
                "label": _condition_label(condition) if isinstance(condition, str) else "",
                "icon": "mdi:" + icon,
                "color": color,
            }
        )
    return result


def _build_template_context(
    state: WidgetState,
    primary_entity_id: str | None = None,
    ctx: CellContext | None = None,
) -> dict[str, Any]:
    """Build the Jinja context exposed to the user's HTML template.

    The convenience variables (``state``/``name``/``unit``/...) come from
    ``primary_entity_id`` when given (the widget's "Entity (template
    data)" selector, delivered by the coordinator in
    ``WidgetState.entities``), falling back to ``state.entity``. The
    drawing helpers resolve colours against ``ctx``'s theme.
    """

    def states(entity_id: str) -> str:
        entity = state.get_entity(entity_id)
        return entity.state if entity else "unknown"

    def state_attr(entity_id: str, attribute: str) -> Any:
        entity = state.get_entity(entity_id)
        return entity.get(attribute) if entity else None

    def is_state(entity_id: str, value: str) -> bool:
        return states(entity_id) == value

    def forecast(entity_id: str) -> list[dict[str, Any]]:
        return _forecast_days(state.forecasts.get(entity_id, []), state)

    def history(entity_id: str, hours: Any = HISTORY_DEFAULT_HOURS) -> Series:
        # A Series: the values plus .hours (the span they cover) and
        # .min / .max (the extremes recorded in the window)
        window = history_hours(hours)
        if window is None:
            return Series()
        values = state.histories.get((entity_id, window), [])
        if isinstance(values, Series):
            # A copy: the cached series is shared by every display
            return values.copy()
        if not values:
            return Series()
        # Only a resampled Series knows its span: a plain list (sample
        # data, tests) is taken to cover the window
        low, high = series_range(values)
        return Series(values, hours=window, min=low, max=high)

    def picture(entity_id: str) -> str:
        return state.pictures.get(entity_id, "")

    entity = state.get_entity(primary_entity_id) if primary_entity_id else None
    if entity is None:
        entity = state.entity
    return {
        "entity": entity,
        "state": entity.state if entity else "",
        "name": entity.friendly_name if entity else "",
        "unit": entity.unit if entity else "",
        "attributes": entity.attributes if entity else {},
        "now": state.now,
        "states": states,
        "state_attr": state_attr,
        "is_state": is_state,
        "forecast": forecast,
        "history": history,
        "picture": picture,
        **template_helpers(ctx or CellContext(width=240, height=240)),
    }


def _render_template(
    source: str,
    state: WidgetState,
    primary_entity_id: str | None = None,
    ctx: CellContext | None = None,
) -> str:
    """Render the user's Jinja template against widget state.

    Uses a sandboxed environment: templates come from the user's own HA
    config, but sandboxing is cheap insurance against accidental access
    to Python internals.
    """
    env = SandboxedEnvironment(autoescape=False)
    context = _build_template_context(state, primary_entity_id, ctx)
    return env.from_string(source).render(**context)


def template_error(err: Exception) -> str:
    """What went wrong with a template, in one line (the same before and at render)."""
    if isinstance(err, TemplateSyntaxError):
        return f"template syntax error on line {err.lineno}: {err.message}"
    return f"template error: {type(err).__name__}: {err}"


@cache
def template_names() -> frozenset[str]:
    """Every name a template can use: the context, the helpers, Jinja's globals."""
    env = SandboxedEnvironment(autoescape=False)
    return frozenset(_build_template_context(WidgetState())) | frozenset(env.globals)


def template_syntax_error(source: str) -> str | None:
    """Why ``source`` doesn't parse as a template, or None."""
    try:
        SandboxedEnvironment(autoescape=False).parse(source)
    except TemplateSyntaxError as err:
        return template_error(err)
    return None


def template_problems(source: str) -> list[str]:
    """What is wrong with a template before it renders.

    A syntax error, or names it uses that don't exist here (Jinja renders
    an unknown name as nothing, and calling one fails): often Home
    Assistant template extensions such as ``is_number``. A name the
    template assigns anywhere counts as known: Jinja calls one set inside
    an ``{% if %}`` undeclared, but it is the author's.
    """
    try:
        parsed = SandboxedEnvironment(autoescape=False).parse(source)
    except TemplateSyntaxError as err:
        return [template_error(err)]
    assigned = {node.name for node in parsed.find_all(nodes.Name) if node.ctx in ("store", "param")}
    unknown = sorted(meta.find_undeclared_variables(parsed) - assigned - template_names())
    if not unknown:
        return []
    return [
        f"the template uses names that don't exist here: {', '.join(unknown)} "
        "(see the html widget's template reference in the catalog)"
    ]


# For AI agents writing templates (geekmagic__get_catalog). docs/html-widget.md
# is the full guide for people; keep this in step with it and with
# _build_template_context / template_helpers (a test checks every name is here).
TEMPLATE_REFERENCE: dict[str, Any] = {
    "language": (
        "options.html is a Jinja2 template (sandboxed) that renders the cell's HTML: "
        "markup, with a <style> block or inline styles. It is not Home Assistant's "
        "template engine: its extensions (is_number, as_timestamp, relative_time, "
        "states.sensor.x, ...) don't exist here. Standard Jinja filters and tags do "
        "(float, int, round, abs, min, max, selectattr, truncate, {% set %}, {% for %})."
    ),
    "variables": {
        "state, name, unit, attributes": (
            "the widget's entity (its entity_id): its state (a string), friendly name, "
            "unit and attributes"
        ),
        "entity": "that entity as an object (entity.state, entity.attributes, ...); None if none",
        "now": "the current time (timezone-aware datetime)",
    },
    "functions": {
        "states('sensor.x')": "an entity's state, as a string ('unknown' if it doesn't exist)",
        "state_attr('sensor.x', 'attribute')": "one of its attributes (None if missing)",
        "is_state('sensor.x', 'on')": "whether its state is that value",
        "history('sensor.x', hours=24)": (
            "the Chart widget's series: up to 96 numbers, oldest first, each the "
            "time-weighted average of one equal slice of the window (no timestamps; "
            "fewer when the history starts inside the window). On/off reads 1.0/0.0. "
            "The list also has .hours (the span its numbers cover, under the window "
            "when the history starts inside it), .min and .max (the extremes recorded "
            "in the window: a spike shows in .max above every average). "
            "hours: above 0, up to 24 (default 24). [] if none"
        ),
        "forecast('weather.x')": (
            "the daily forecast: a list of dicts (datetime, condition, temperature, "
            "templow, precipitation_probability, ...), today first, each with day "
            "('Mon'), label ('Partly Cloudy'), icon ('mdi:weather-rainy') and color "
            "added. [] if none"
        ),
        "picture('camera.x')": (
            "a data: URI for <img src>: a camera snapshot, album art or entity picture. '' if none"
        ),
    },
    "helpers": {
        "ring(value, color=None, min=0, max=100, size=None)": "the Gauge widget's ring",
        "arc(value, color=None, min=0, max=100, size=None)": "the Gauge widget's 270° arc",
        "bar(value, color=None, min=0, max=100, vertical=False, thickness=None)": (
            "the Gauge widget's pill bar, filling its parent's width (height if vertical)"
        ),
        "sparkline(values, color=None, width=None, height=None, fill=True, dot=True, "
        "smooth=None, min=None, max=None)": (
            "the Chart widget's line, gradient fill and end dot, for history(); "
            "min/max pin the scale; fewer than 2 values draw nothing"
        ),
        "icon('mdi:thermometer', color=None, size=None)": "a Material Design Icons glyph",
        "color('warning')": "a theme colour as a CSS value, for your own SVG",
        "notes": (
            "Each returns HTML: output it with {{ }}. Colours are theme roles (primary, "
            "secondary, success, warning, error, info, muted, text-primary, "
            "text-secondary, text-tertiary, accent, accent-0...) or CSS colours. Sizes "
            "are px numbers or CSS lengths; without one, ring/arc/sparkline fill their "
            "parent's width, so give that parent one (see .cell). Values may be state "
            "strings ('unavailable' reads 0)."
        ),
    },
    "css": {
        "engine": (
            "Blitz, not a browser: flexbox, grid, gradients, transforms, border-radius, "
            "box-shadow, clip-path, inline SVG, media queries. Each cell is its own "
            "viewport, so vmin/vw scale with the cell. No JavaScript, no network: "
            "picture() for images. Text that can't wrap to fit its box (a nowrap line, "
            f"a word longer than the box) shrinks, down to {TEXT_FIT_MIN_PX}px, then ends "
            'in "…"; --text-shrink: none on an element (or :root, the whole cell) turns '
            "that off, and its text runs past the cell's edge. Absolutely "
            "positioned elements paint over in-flow ones whatever their order: give text "
            "that must stay on top position: relative and a z-index."
        ),
        "variables": (
            "var(--text-primary), var(--text-secondary), var(--text-tertiary), "
            "var(--primary), var(--success), var(--warning), var(--error), var(--info), "
            "var(--muted), var(--bg), var(--chip-bg), var(--hairline), var(--track), "
            "var(--accent-0)..., var(--radius): the theme's, so cells match it"
        ),
        "classes": {
            ".cell": (
                "flex column filling the cell, space-evenly, its children centred "
                "(align-items: center): a child is only as wide as its content, so give "
                "one that should span the cell width: 100% (add .row for a row)"
            ),
            ".t-hero": "the main value, bold, scaled to the cell",
            ".t-value": "a secondary emphasised value",
            ".t-unit": "a unit, in the secondary colour",
            ".t-label": (
                "a small bold caption in the secondary colour (not uppercased: use | upper)"
            ),
            "note": (
                "the .t-* classes keep their text on one line: it never wraps, it shrinks "
                'to fit, then ends in "…"'
            ),
            ".hide-short / .hide-narrow / .hide-small": (
                "hidden when the cell is under 100px tall / 100px wide / 130px either way"
            ),
        },
    },
    "animation": (
        "Set options.animate (and loop_seconds: 0.8-4, default 1.6) to render the "
        "template's CSS @keyframes as a looping GIF, 10 fps up to 2 s, 7 fps beyond. "
        "transform, opacity, colours and sizes of HTML elements animate; nothing inside "
        "an <svg> does (animate the element around it). A negative animation-delay "
        "starts a copy partway through, to stagger copies. Every animation's duration "
        "should divide loop_seconds (one loop length for the whole view), or it jumps "
        "where the GIF loops. A display plays it only with "
        "its Animations switch on and only if the GIF fits its 400 KB upload, else it "
        "shows the first frame: geekmagic__render_view reports both and shows the "
        "frames. Large areas that change every frame (moving gradients, noise) bloat "
        "the GIF."
    ),
    "rules": [
        "Write entity ids as quoted literals: only those are fetched for the render. "
        "states(some_variable) reads 'unknown', history(var) and forecast(var) are empty.",
        "States are strings: convert with | float(0) before maths or comparisons.",
        "var(--x) doesn't work in SVG fill/stroke attributes: use color('warning') or the helpers.",
        "Render and look: a broken template draws TEMPLATE ERROR, and "
        "geekmagic__render_view reports why.",
    ],
    "docs": "https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/html-widget.md",
}


def _placeholder(message: str, icon: str = "code-tags") -> str:
    """Placeholder fragment for empty or broken templates.

    ``.t-label`` is nowrap, so the whole caption on one line would shrink
    to fit a small cell — keep the words at the label size and let them
    wrap per-word instead (one nowrap span per word; the flex column
    stacks what doesn't fit on one line). A single word too wide for the
    cell still shrinks (``TEXT_FIT_CSS``).
    """
    words = "".join(
        f'<span style="white-space: nowrap">{escape(word)}</span>'
        for word in message.upper().split()
    )
    glyph = mdi_span(icon, "icon i-md", "color: var(--text-tertiary)")
    return (
        '<div class="cell" style="justify-content: center; gap: 2.5vmin">'
        f"{glyph}"
        '<div class="t-label" style="display: flex; flex-wrap: wrap; '
        f'justify-content: center; gap: 0.35em; max-width: 100%">{words}</div>'
        "</div>"
    )


class HtmlWidget(Widget):
    """Widget that renders arbitrary HTML/CSS.

    The ``html`` option is a Jinja template with access to:

    - ``state``, ``name``, ``unit``, ``attributes`` — the primary entity
    - ``states('sensor.x')``, ``state_attr('sensor.x', 'attr')``,
      ``is_state('sensor.x', 'on')`` — any entity referenced is
      pre-fetched by the coordinator automatically
    - ``now`` — timezone-aware current datetime
    - ``forecast('weather.x')``, ``history('sensor.x', hours=24)``,
      ``picture('camera.x')`` — the data the Weather, Chart and Camera /
      Media widgets draw, fetched ahead for literal arguments
    - ``ring()``, ``arc()``, ``bar()``, ``sparkline()``, ``icon()``,
      ``color()`` — the built-ins' drawing helpers (``_htmlkit``)

    Theme colours are available in CSS as ``var(--text-primary)``,
    ``var(--primary)``, ``var(--success)``, etc., and the fluid kit
    classes (``.cell``, ``.t-hero``, ``.hide-short``, ...) work out of
    the box.
    """

    WIDGET_TYPE: ClassVar[str] = "html"
    SCHEMA: ClassVar[dict[str, Any]] = {
        "name": "HTML",
        "icon": "mdi:language-html5",
        "category": "custom",
        "description": "Your own HTML and CSS, with templates",
        "uses_label": False,
        "needs_entity": False,
        "options": [
            {
                "key": "html",
                "type": "textarea",
                "label": "HTML Template",
                "placeholder": (
                    '<div class="cell"><div class="t-hero">{{ state }}{{ unit }}</div></div>'
                ),
            },
            {"key": "entity_id", "type": "entity", "label": "Entity (template data)"},
            {
                "key": "animate",
                "type": "boolean",
                "label": "Animate (render CSS animations as GIF)",
                "default": False,
            },
            {
                "key": "loop_seconds",
                "type": "number",
                "label": "Animation Loop (seconds)",
                "min": 0.8,
                "max": 4,
                "default": 1.6,
                "visible_when": {"animate": [True]},
            },
        ],
    }

    def __init__(self, config: WidgetConfig) -> None:
        """Initialize the HTML widget."""
        super().__init__(config)
        html = config.options.get("html", "")
        self.html = html if isinstance(html, str) else ""
        self.dynamic_entity_id = config.options.get("entity_id")
        self.animate = bool(config.options.get("animate", False))
        try:
            self.loop_seconds = float(config.options.get("loop_seconds") or 0) or None
        except (TypeError, ValueError):
            self.loop_seconds = None
        # What the template's data functions read, for FrameInputs to fetch
        self.forecast_entities: list[str] = _unique(_FORECAST_REF_RE.findall(self.html))
        self.picture_entities: list[str] = _unique(_PICTURE_REF_RE.findall(self.html))
        self.history_series: list[tuple[str, float]] = _unique(
            (entity_id, hours)
            for entity_id, raw_hours in _HISTORY_REF_RE.findall(self.html)
            if (hours := history_hours(raw_hours or HISTORY_DEFAULT_HOURS)) is not None
        )

    def is_animated(self) -> bool:
        """Animated when the user opted this widget in."""
        return self.animate

    def animation_seconds(self) -> float | None:
        """User-tuned loop length (slow ambient loops read best)."""
        return self.loop_seconds if self.animate else None

    def render_source(self, ctx: CellContext, state: WidgetState) -> str:
        """The template's output for ``state``; raises what ``render_html`` reports."""
        return _render_template(self.html, state, self.dynamic_entity_id, ctx)

    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Render the HTML widget fragment, behind ``TEXT_FIT_STYLE``."""
        if not self.html.strip():
            fragment = _placeholder("No HTML configured")
        else:
            try:
                fragment = self.render_source(ctx, state)
            except Exception as err:
                _LOGGER.exception("Invalid Jinja template in HTML widget")
                # For whoever renders to check (geekmagic__render_view)
                ctx.extra.setdefault("problems", []).append(template_error(err))
                fragment = _placeholder("Template error", icon="alert-circle-outline")
        return TEXT_FIT_STYLE + fragment

    def get_entities(self) -> list[str]:
        """Return entity IDs this widget depends on.

        Includes the configured entity plus every entity referenced via
        ``states()`` / ``state_attr()`` / ``is_state()`` or a data function
        in the template, so the coordinator pre-fetches them into
        ``WidgetState.entities``.
        """
        entities: list[str] = []
        if self.config.entity_id:
            entities.append(self.config.entity_id)
        if self.dynamic_entity_id and self.dynamic_entity_id not in entities:
            entities.append(self.dynamic_entity_id)
        referenced = [
            *_ENTITY_REF_RE.findall(self.html),
            *self.forecast_entities,
            *(entity_id for entity_id, _ in self.history_series),
            *self.picture_entities,
        ]
        for entity_id in referenced:
            if entity_id not in entities:
                entities.append(entity_id)
        return entities
