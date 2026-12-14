"""Chart widget for GeekMagic displays.

Also hosts the small measurement + header primitives shared with the
candlestick widget: both draw an SVG plot under a caption/value header,
and both need to know how tall that plot box will be *before* the engine
lays it out.
"""

from __future__ import annotations

import contextlib
import math
from html import escape
from typing import TYPE_CHECKING, Any, ClassVar, NamedTuple

from ..history import Series, series_range
from ..htmldoc import css_rgb, svg_sparkline
from ._cardfit import fit_caption_sized
from ._textfit import TextMetrics, metrics_for
from .base import Widget, WidgetConfig

if TYPE_CHECKING:
    from ..htmldoc import CellContext
    from .state import WidgetState


# The range strip names the span the line covers instead of the chart's
# period when the history starts this far inside it (an entity added this
# morning): the line is stretched over the full width either way, and
# "24h" under seven hours of data would misread the time axis.
SHORT_SPAN_RATIO = 0.9


def _format_period(hours: float) -> str:
    """Format a chart period as a compact label (e.g. "24h", "15m")."""
    if hours <= 0:
        return ""
    if hours < 1:
        return f"{max(1, round(hours * 60))}m"
    return f"{round(hours)}h"


def _float_or_none(value: Any) -> float | None:
    """Coerce an optional option value to float; blanks/garbage become None."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def _is_binary_data(data: list[float]) -> bool:
    """Check if data is binary (all 0.0 or 1.0)."""
    if not data:
        return False
    return all(v in {0.0, 1.0} for v in data)


def _range_text(value: float) -> str:
    """Format a range bound: a decimal only where it still carries meaning."""
    return f"{value:.0f}" if abs(value) >= 100 else f"{value:.1f}"


def fit_px(low: float, value: float, high: float) -> float:
    """Python mirror of CSS ``clamp()`` — keeps layout maths and type in sync."""
    return max(low, min(value, high))


class PlotMetrics(NamedTuple):
    """Measured geometry of a chart cell, in CSS pixels.

    Blitz sizes an inline ``<svg>`` from its viewBox aspect ratio — a
    percentage height against a flex-sized parent does not resolve — so
    the plot box has to be measured in Python and handed to the SVG
    helpers as ``aspect``. Percentage *padding* is equally unusable: CSS
    resolves it against the cell width on both axes, which collapses
    wide/short cells. Hence px everywhere.
    """

    pad_x: int
    pad_y: int
    inner_w: float
    inner_h: float
    label_px: float
    value_px: float
    unit_px: float
    detail_px: float
    gap: float
    compact: bool


def plot_metrics(ctx: CellContext) -> PlotMetrics:
    """Measure a chart cell: insets, type sizes, and the band gap."""
    w, h = ctx.width, ctx.height
    pad_x = max(4, round(w * 0.055))
    pad_y = max(4, round(h * 0.05))
    # Mirrors of the kit's clamp() sizing for .t-label / .t-value.
    value_px = fit_px(13.0, min(0.17 * min(w, h), 0.115 * w), 31.0)
    return PlotMetrics(
        pad_x=pad_x,
        pad_y=pad_y,
        inner_w=max(24.0, w - 2.0 * pad_x),
        inner_h=max(24.0, h - 2.0 * pad_y),
        label_px=fit_px(12.0, min(0.12 * min(w, h), 0.09 * w), 18.0),
        value_px=value_px,
        unit_px=value_px * 0.64,
        detail_px=fit_px(10.0, min(0.115 * min(w, h), 0.085 * w), 17.0),
        gap=max(3.0, h * 0.035),
        compact=h < 100 or w < 100,
    )


def value_header(
    *,
    caption: str,
    value_html: str,
    value_width: float,
    m: PlotMetrics,
    tm: TextMetrics,
) -> tuple[str, float]:
    """Caption + value header, and the height it occupies.

    Wide cells set caption (left) and value (right) on one baseline.
    When the row can't hold both without crushing the caption — narrow
    chart columns — the header STACKS instead: the caption takes its
    own full-width line above the value, so "BITCOIN" renders whole
    where the shared row managed "BITC…". ``value_width`` is the
    caller's measured width of the value group; captions never overflow
    because Blitz draws no ellipsis and does not clip text.
    """
    upper = caption.upper() if caption else ""
    inline_caption_w = tm.width(upper, m.label_px, "bold", tm.label_tracking) if upper else 0.0
    stacked = bool(upper) and value_width + inline_caption_w + 8.0 > m.inner_w

    if stacked:
        # Full width to itself: shrink toward 10px to keep the whole
        # word, then truncate.
        px = tm.fit_font_size(
            upper, m.inner_w, m.label_px, "bold", tracking=tm.label_tracking, min_px=10.0
        )
        text = tm.truncate(upper, px, m.inner_w, "bold", tracking=tm.label_tracking, min_chars=3)
        header = (
            '<div class="hide-short">'
            f'<div class="t-label" style="font-size: {px:.1f}px; text-align: left; '
            f'padding-bottom: {px * 0.3:.0f}px">{escape(text)}</div>'
            '<div style="display: flex; align-items: baseline; '
            f'justify-content: flex-start">{value_html}</div></div>'
        )
        return header, px * 1.3 + m.value_px

    caption_html = ""
    available = m.inner_w - value_width - 8.0
    if upper:
        text = tm.truncate(upper, m.label_px, available, weight="bold", tracking=tm.label_tracking)
        # A caption cut down to a letter or two is noise, not a label —
        # give the row to the value instead.
        if text == upper or len(text) > 4:
            caption_html = f'<span class="t-label">{escape(text)}</span>'
    if not caption_html and not value_html:
        return "", 0.0
    # With no caption the value anchors the row on its own; left-aligned
    # it reads as a heading rather than a stranded number.
    justify = "space-between" if caption_html else "flex-start"
    # Hide classes live on a plain wrapper: an inline display would
    # defeat the kit's display:none media queries.
    header = (
        '<div class="hide-short hide-narrow">'
        '<div style="display: flex; align-items: baseline; '
        f'justify-content: {justify}; gap: 6px">'
        f"{caption_html}{value_html}</div></div>"
    )
    return header, max(m.value_px if value_html else 0.0, m.label_px if caption_html else 0.0)


def compact_header(
    caption: str,
    ctx: CellContext,
    m: PlotMetrics,
    tm: TextMetrics,
    *,
    value_text: str = "",
    value_color: str | None = None,
) -> tuple[str, float]:
    """Compact tile header: caption over a small tinted value.

    Compact plot cells shed the full value row, but a tile should still
    say BOTH what it tracks and where it stands — the caption shrinks
    to keep the whole word (shared ``fit_caption_sized`` policy) and
    the value renders one step below it, small and tinted, leaving the
    rest of the tile to the plot.
    """
    bands: list[str] = []
    height = 0.0
    if caption:
        text, px = fit_caption_sized(caption, ctx, m.inner_w)
        if text:
            bands.append(
                f'<div class="t-label" style="font-size: {px:.1f}px; text-align: center">'
                f"{escape(text)}</div>"
            )
            height += px * 1.15
    if value_text:
        vpx = tm.fit_font_size(value_text, m.inner_w, min(16.0, m.value_px), "bold", min_px=10.0)
        fitted = tm.truncate(value_text, vpx, m.inner_w, "bold", min_chars=2)
        color = f" color: {value_color};" if value_color else ""
        bands.append(
            f'<div style="font-size: {vpx:.1f}px; font-weight: 700; line-height: 1.05; '
            f'text-align: center; white-space: nowrap;{color}">{escape(fitted)}</div>'
        )
        height += vpx * 1.15
    if not bands:
        return "", 0.0
    return "".join(bands), height


def empty_plot(m: PlotMetrics, plot_h: float) -> str:
    """Placeholder occupying the plot box when there is nothing to draw."""
    return (
        '<div style="display: flex; align-items: center; justify-content: center; '
        f'height: {plot_h:.0f}px">'
        f'<span style="font-size: {m.value_px * 0.68:.1f}px; font-weight: 700; '
        'letter-spacing: 0.08em; line-height: 1; color: var(--text-tertiary)">'
        "No data</span></div>"
    )


class ChartWidget(Widget):
    """Widget that displays a sparkline chart from entity history."""

    WIDGET_TYPE: ClassVar[str] = "chart"
    SCHEMA: ClassVar[dict[str, Any]] = {
        "name": "Chart",
        "icon": "mdi:chart-line",
        "category": "history",
        "description": "A sparkline of recent history",
        "needs_entity": True,
        "entity_domains": None,  # Any entity with numeric state
        "options": [
            {
                "key": "period",
                "type": "select",
                "label": "Period",
                "options": [
                    "5 min",
                    "15 min",
                    "1 hour",
                    "3 hours",
                    "6 hours",
                    "12 hours",
                    "24 hours",
                ],
                "default": "24 hours",
            },
            {
                "key": "y_min",
                "type": "number",
                "label": "Y-Axis Min (optional)",
            },
            {
                "key": "y_max",
                "type": "number",
                "label": "Y-Axis Max (optional)",
            },
            {
                "key": "precision",
                "type": "number",
                "label": "Decimal Places",
                "min": 0,
                "max": 5,
            },
            {
                "key": "show_name",
                "type": "boolean",
                "label": "Show Name",
                "default": True,
            },
            {
                "key": "show_value",
                "type": "boolean",
                "label": "Show Current Value",
                "default": True,
            },
            {
                "key": "show_range",
                "type": "boolean",
                "label": "Show Min/Max Range",
                "default": True,
            },
            {"key": "fill", "type": "boolean", "label": "Fill Area", "default": True},
            {
                "key": "color_gradient",
                "type": "boolean",
                "label": "Value Gradient",
                "default": False,
            },
        ],
    }

    PERIOD_TO_HOURS: ClassVar[dict[str, float]] = {
        "5 min": 5 / 60,
        "15 min": 15 / 60,
        "1 hour": 1,
        "3 hours": 3,
        "6 hours": 6,
        "12 hours": 12,
        "24 hours": 24,
    }

    def __init__(self, config: WidgetConfig) -> None:
        """Initialize the chart widget."""
        super().__init__(config)
        period = config.options.get("period")
        if period and isinstance(period, str):
            self.hours = self.PERIOD_TO_HOURS.get(period, 24)
        elif period and isinstance(period, int | float):
            self.hours = period / 60
        else:
            # Legacy option; a malformed one falls back like a missing one
            self.hours = _float_or_none(config.options.get("hours")) or 24.0
        self.show_name = config.options.get("show_name", True)
        self.show_value = config.options.get("show_value", True)
        self.show_range = config.options.get("show_range", True)
        self.fill = config.options.get("fill", True)  # Default to filled area
        self.color_gradient = config.options.get("color_gradient", False)
        # Fixed Y-axis bounds (issue #139) — either may be set alone.
        self.y_min = _float_or_none(config.options.get("y_min"))
        self.y_max = _float_or_none(config.options.get("y_max"))
        # Optional decimal places for displayed value and min/max bounds (issue #219).
        self.precision = config.options.get("precision")

    def _decimals(self) -> int | None:
        """Configured decimal places clamped to 0..5, or None when unset/malformed."""
        if self.precision is None or isinstance(self.precision, bool):
            return None
        try:
            places = int(self.precision)
        except (TypeError, ValueError, OverflowError):
            return None
        return max(0, min(5, places))

    @staticmethod
    def _format_fixed(value: float, decimals: int) -> str:
        """Format ``value`` to ``decimals`` places, avoiding a signed zero."""
        text = f"{value:.{decimals}f}"
        if text.startswith("-") and float(text) == 0.0:
            return text[1:]
        return text

    def _format_value(self, value: float) -> str:
        """Format the current-value reading."""
        decimals = self._decimals()
        return self._format_fixed(value, 1 if decimals is None else decimals)

    def _format_bound(self, value: float) -> str:
        """Format a min/max range bound."""
        decimals = self._decimals()
        if decimals is not None:
            return self._format_fixed(value, decimals)
        return _range_text(value)

    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Render the chart: value header, sparkline, low/high range strip."""
        m = plot_metrics(ctx)
        tm = metrics_for(ctx.theme)

        entity = state.entity
        current_value = None
        unit = ""
        if entity is not None:
            with contextlib.suppress(ValueError, TypeError):
                reading = float(entity.state)
                # As _gauge.reading_of: inf/nan is no reading, and the
                # header would print "inf" over a dead sensor.
                if math.isfinite(reading):
                    current_value = reading
            unit = entity.unit or ""

        color = css_rgb(self.config.color) if self.config.color else ctx.accent()

        data = state.history
        has_data = state.has_history()
        binary = _is_binary_data(data)

        # A hidden name leaves the header to the value alone; with both
        # off, the whole header band goes and the plot takes its room.
        caption = self.label_for(entity, state=state) if self.show_name else ""
        header, header_h = "", 0.0
        footer, footer_h = "", 0.0
        if not m.compact:
            header, header_h = self._header(
                caption, m, tm, current_value=current_value, unit=unit, color=color
            )
            footer, footer_h = self._footer(
                data, self.show_range and has_data and not binary, m, tm, unit=unit
            )
        else:
            # Compact tiles keep the caption AND a small tinted value:
            # an unlabeled trace is a squiggle, and a labeled one with
            # no reading only says "something changed". The range rows
            # stay dropped.
            value_text = ""
            if self.show_value and current_value is not None:
                value_text = f"{self._format_value(current_value)}{unit}"
            header, header_h = compact_header(
                caption,
                ctx,
                m,
                tm,
                value_text=value_text,
                value_color=color,
            )

        bands = 1 + bool(header) + bool(footer)
        plot_h = max(16.0, m.inner_h - header_h - footer_h - m.gap * (bands - 1))
        # ``aspect`` drives the SVG's rendered height (width / aspect).
        # inner_w deliberately ignores theme chrome padding: the real box
        # can only be narrower, so the plot can only come out shorter
        # than budgeted — never tall enough to overflow the cell.
        aspect = m.inner_w / plot_h

        if has_data:
            stroke_w = fit_px(2.2, 2.0 + min(ctx.width, ctx.height) / 240.0 * 2.0, 4.0)
            spark = svg_sparkline(
                data,
                stroke=color,
                # A wash you can actually see from across the room — the
                # gradient still fades to nothing at the baseline.
                fill_opacity=0.50 if self.fill else 0.0,
                stroke_width=stroke_w,
                aspect=aspect,
                # Bezier smoothing overshoots on square binary traces.
                smooth=not binary,
                show_dot=True,
                y_min=self.y_min,
                y_max=self.y_max,
            )
            plot = f'<div style="width: 100%">{spark}</div>'
        else:
            plot = empty_plot(m, plot_h)

        justify = "center" if bands == 1 else "space-between"
        return (
            f'<div class="cell" style="align-items: stretch; justify-content: {justify}; '
            f'padding: {m.pad_y}px {m.pad_x}px">'
            f"{header}{plot}{footer}"
            "</div>"
        )

    def _header(
        self,
        caption: str,
        m: PlotMetrics,
        tm: TextMetrics,
        *,
        current_value: float | None,
        unit: str,
        color: str,
    ) -> tuple[str, float]:
        """Caption + current value; the value carries the chart's tint.

        Value and line then read as one visual unit — the gauge-family
        exception to the "hero stays text-primary" rule.
        """
        value_html = ""
        value_w = 0.0
        if self.show_value and current_value is not None:
            value_text = self._format_value(current_value)
            value_w = tm.width(value_text, m.value_px, "bold")
            unit_html = ""
            if unit:
                value_w += tm.width(unit, m.unit_px, "semibold")
                unit_html = (
                    f'<span class="t-unit" style="font-size: {m.unit_px:.1f}px; '
                    f'color: {color}">{escape(unit)}</span>'
                )
            value_html = (
                f'<span class="t-value" style="font-size: {m.value_px:.1f}px; color: {color}">'
                f"{escape(value_text)}{unit_html}</span>"
            )

        return value_header(caption=caption, value_html=value_html, value_width=value_w, m=m, tm=tm)

    def _strip_hours(self, data: list[float]) -> float:
        """The span the range strip names, in hours.

        The chart's period, or the span the history really covers when it
        starts well inside the period (``SHORT_SPAN_RATIO``). Only a
        ``Series`` knows its span; other data (samples, tests) is taken to
        cover the whole period.
        """
        span = data.hours if isinstance(data, Series) else 0.0
        return span if 0 < span < SHORT_SPAN_RATIO * self.hours else self.hours

    def _footer(
        self,
        data: list[float],
        enabled: bool,
        m: PlotMetrics,
        tm: TextMetrics,
        *,
        unit: str = "",
    ) -> tuple[str, float]:
        """Low / period / high strip — typographic, not arrow soup.

        ``L``/``H`` are tracked caps in the tertiary tone with the numbers
        a step larger in the secondary tone, and the period sits centered
        as a quiet tag. Units appear on the bounds when they fit without
        crowding out the letters or period; the unit, period tag, and
        letters drop out (in that order) when width is tight.

        The bounds are the series' true extremes, so a spike the averaged
        line flattens still reads as ``H``; the period is the span the line
        covers when that is clearly shorter (``_strip_hours``).
        """
        if not enabled:
            return "", 0.0
        low, high = series_range(data)
        lo_text, hi_text = self._format_bound(low), self._format_bound(high)
        num_w = tm.width(lo_text, m.detail_px, "bold") + tm.width(hi_text, m.detail_px, "bold")
        letter_w = 2.0 * (tm.width("L", m.label_px, "bold", tm.label_tracking) + m.detail_px * 0.42)
        period = _format_period(self._strip_hours(data))
        period_w = tm.width(period, m.label_px, "bold", tm.label_tracking) + 12.0

        show_letters = num_w + letter_w + 12.0 <= m.inner_w
        if num_w + 12.0 > m.inner_w:
            return "", 0.0
        show_period = bool(period) and (
            num_w + (letter_w if show_letters else 0.0) + period_w <= m.inner_w
        )

        # A touch under .t-label's own size so the letters and bound units
        # stay clearly subordinate to the numbers they annotate.
        letter_px = min(m.label_px, m.detail_px * 0.82)
        unit_w = 2.0 * tm.width(unit, letter_px, "semibold") if unit else 0.0
        used_w = num_w + (letter_w if show_letters else 0.0) + (period_w if show_period else 0.0)
        show_unit = bool(unit) and (used_w + unit_w + 12.0 <= m.inner_w)

        group = "display: flex; align-items: baseline; gap: 0.42em"
        num = (
            f"font-size: {m.detail_px:.1f}px; font-weight: 700; line-height: 1; "
            "letter-spacing: -0.01em; color: var(--text-secondary); white-space: nowrap"
        )
        unit_html = (
            f'<span class="t-unit" style="font-size: {letter_px:.1f}px; '
            f'color: var(--text-tertiary)">{escape(unit)}</span>'
            if show_unit
            else ""
        )

        def bound(letter: str, text: str) -> str:
            tag = (
                f'<span class="t-label" style="font-size: {letter_px:.1f}px">{letter}</span>'
                if show_letters
                else ""
            )
            return (
                f'<span style="{group}">{tag}'
                f'<span style="{num}">{escape(text)}{unit_html}</span></span>'
            )

        period_html = (
            f'<span class="t-label hide-small">{escape(period)}</span>' if show_period else ""
        )
        return (
            '<div class="hide-short hide-narrow">'
            '<div style="display: flex; align-items: baseline; '
            'justify-content: space-between; gap: 6px">'
            f"{bound('L', lo_text)}{period_html}{bound('H', hi_text)}"
            "</div></div>",
            max(m.detail_px, m.label_px),
        )
