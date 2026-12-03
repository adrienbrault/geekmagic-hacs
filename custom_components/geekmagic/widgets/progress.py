"""Progress widget for GeekMagic displays."""

from __future__ import annotations

from html import escape
from typing import TYPE_CHECKING, Any, ClassVar

from ..const import PLACEHOLDER_VALUE
from ..htmldoc import css_rgb, mdi_span
from ._card import chip_html
from ._gauge import (
    bar_html,
    caption_band,
    cell_box,
    char_em,
    fit_caption_sized,
    hero_font_css,
    hero_font_resolved_px,
    label_px,
    reading_of,
    track_css,
    value_unit_html,
)
from .base import Widget, WidgetConfig
from .helpers import calculate_percent, format_number, truncate_text

if TYPE_CHECKING:
    from ..htmldoc import CellContext
    from .state import WidgetState

# Progress bars are supporting evidence for the percent hero, not the
# subject (that's what the gauge widget is for), so they run slimmer
# than a bar gauge. Legacy thin/normal/thick option, re-tuned.
_BAR_HEIGHT_CSS: dict[str, str] = {
    "thin": "clamp(4px, 5vmin, 9px)",
    "normal": "clamp(6px, 8vmin, 14px)",
    "thick": "clamp(9px, 13vmin, 22px)",
}

# Below this the multi-progress rows would be thinner than their own
# type; extra items are dropped rather than crushed.
_MIN_ROW_PX = 13.0

# A multi-progress row label is the row's identity, so it shrinks to this
# floor instead of vanishing — one row of a stack has far less height to
# spend than a single-value cell.
_ROW_LABEL_MIN_PX = 9.0

# Pitch a labelled row needs: the label stacked over the bar/percent line
# with a hair of air between them. The title only displaces rows that
# keep at least this much.
_LABELLED_ROW_PX = 24.0


# Past this height/width ratio the bands are grouped rather than spread.
_TALL_RATIO = 1.4


def _percent(value: float | None, target: float) -> float:
    """Progress toward ``target`` as a share in 0..100.

    Clamped at both ends, like the gauge's ``calculate_percent``. The
    lower end is not cosmetic: a sensor below the start of the scale (a
    budget gone negative, a temperature delta) rendered ``width: -20%``.
    That is invalid CSS, so the declaration is dropped and the fill div
    stretches to the whole track — a negative reading painted a *full*
    bar while the hero beside it read "-20".

    A missing reading (``None``, see :func:`reading_of`) draws no
    progress rather than a zero.
    """
    if value is None or not target > 0:  # no reading, no target, or a bad one
        return 0.0
    return calculate_percent(value, 0.0, target)


class ProgressWidget(Widget):
    """Widget that displays progress with label."""

    WIDGET_TYPE: ClassVar[str] = "progress"
    SCHEMA: ClassVar[dict[str, Any]] = {
        "name": "Progress",
        "icon": "mdi:progress-check",
        "category": "values",
        "description": "Progress toward a target",
        "needs_entity": True,
        "entity_domains": None,  # Any entity with numeric state
        "options": [
            {"key": "target", "type": "number", "label": "Target Value", "default": 100},
            {"key": "unit", "type": "text", "label": "Unit"},
            {"key": "show_name", "type": "boolean", "label": "Show Name", "default": True},
            {"key": "show_target", "type": "boolean", "label": "Show Target", "default": True},
            {"key": "icon", "type": "icon", "label": "Icon"},
            {
                "key": "bar_height",
                "type": "select",
                "label": "Bar Height",
                "options": ["thin", "normal", "thick"],
                "default": "normal",
            },
        ],
    }

    def __init__(self, config: WidgetConfig) -> None:
        """Initialize the progress widget."""
        super().__init__(config)
        self.target = config.options.get("target", 100)
        self.unit = config.options.get("unit", "")
        self.show_name = config.options.get("show_name", True)
        self.show_target = config.options.get("show_target", True)
        self.icon = config.options.get("icon") or None
        self.bar_height_style = config.options.get("bar_height", "normal")

    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Render the widget: caption / percent hero / bar / value chip."""
        entity = state.entity
        # None for an entity that reports no reading (unavailable/unknown).
        # A widget with no entity configured keeps its 0: the bar is for a
        # goal nothing has counted toward yet, which is a real zero.
        value = reading_of(entity) if entity is not None else 0.0

        unit = self.unit
        if not unit and entity:
            unit = entity.unit or ""

        # An empty label drops the whole caption band (icon included),
        # matching the gauge family's show_name behavior.
        label = self.label_for(entity, state=state, fallback="Progress") if self.show_name else ""

        target = self.target or 100
        percent = _percent(value, target)

        rgb = self.config.color
        color = css_rgb(rgb) if rgb else ctx.level_accent()
        bar_height = _BAR_HEIGHT_CSS.get(self.bar_height_style, _BAR_HEIGHT_CSS["normal"])

        # The caption band carries the icon too, so ``hide-short`` would
        # cost a footer cell both its name and its tint. ``caption_band``
        # shrinks it to the 10px floor and decides visibility in Python.
        caption = caption_band(ctx, label, self.icon, color)
        # The percent is the hero and stays theme text — the tint lives
        # in the icon and the bar fill (one accent per cell).
        cap = ctx.extra.get("hero_px_cap")
        # A dead sensor's "--" takes no percent sign and no sibling size.
        digits, unit_suffix = (PLACEHOLDER_VALUE, "") if value is None else (f"{percent:.0f}", "%")
        hero_css, unit_css = hero_font_css(digits, unit_suffix, max_px=float(cap) if cap else None)
        hero = value_unit_html(digits, unit_suffix, hero_css=hero_css, unit_css=unit_css)
        bar = bar_html(percent, color=color, track=track_css(ctx, rgb), thickness=bar_height)
        chip = self._value_chip(ctx, value, target, unit)
        # A tall column would fling caption, value and bar to its ends;
        # they read as one gauge only when grouped, so tall cells centre
        # the bands with a modest gap instead of space-evenly.
        box_w, box_h = cell_box(ctx)
        style = ""
        if box_h > _TALL_RATIO * box_w:
            gap = max(6.0, min(0.08 * box_h, 22.0))
            style = f' style="justify-content: center; gap: {gap:.0f}px"'
        return f'<div class="cell"{style}>{caption}{hero}{bar}{chip}</div>'

    def hero_hint(self, ctx: CellContext, state: WidgetState) -> tuple[str, float] | None:
        """The percent's resolved size, for sibling harmony."""
        entity = state.entity
        value = reading_of(entity) if entity is not None else 0.0
        if value is None:
            # A missing reading has no size worth harmonising with.
            return None
        target = self.target or 100
        percent = _percent(value, target)
        return "num", hero_font_resolved_px(ctx, f"{percent:.0f}", "%")

    def _value_chip(self, ctx: CellContext, value: float | None, target: float, unit: str) -> str:
        """Raw progress as a pill: "4.2k of 10k steps".

        Degrades by dropping the least important part first (unit, then
        target) so the chip never spills out of a narrow cell. A missing
        reading shows "--" alone: "-- of 10k" claims a target nothing is
        counting toward.
        """
        amount = PLACEHOLDER_VALUE if value is None else format_number(value)
        variants = [amount]
        if self.show_target and value is not None:
            variants.insert(0, f"{amount} of {format_number(target)}")
        if unit and value is not None:
            variants.insert(0, f"{variants[0]} {unit}")

        px = max(10.0, min(0.11 * min(ctx.width, ctx.height), 16.0))
        avail_w, _ = cell_box(ctx)
        budget = (avail_w - 1.9 * px) / (px * char_em(ctx))
        text = next((v for v in variants if len(v) <= budget), "")
        if not text:
            text = truncate_text(variants[-1], max(3, int(budget)))
        return f'<div class="chips hide-small">{chip_html(text)}</div>'


class MultiProgressWidget(Widget):
    """Widget that displays multiple progress items."""

    WIDGET_TYPE: ClassVar[str] = "multi_progress"
    SCHEMA: ClassVar[dict[str, Any]] = {
        "name": "Multi Progress",
        "icon": "mdi:format-list-checks",
        "category": "values",
        "description": "Several progress bars, one per entity",
        "uses_label": False,
        "needs_entity": False,
        "options": [
            {"key": "title", "type": "text", "label": "Title"},
            {"key": "items", "type": "progress_items", "label": "Progress Items"},
        ],
    }

    def __init__(self, config: WidgetConfig) -> None:
        """Initialize the multi-progress widget."""
        super().__init__(config)
        self.items = config.options.get("items", [])
        self.title = config.options.get("title")

    def get_entities(self) -> list[str]:
        """Return list of entity IDs."""
        return [item.get("entity_id") for item in self.items if item.get("entity_id")]

    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Render progress rows that share the cell height evenly.

        Every row is ``flex: 1`` so the rhythm is even by construction —
        no dead space at the bottom, no rows crushed together at the top.
        """
        avail_w, avail_h = cell_box(ctx)
        lbl_px = label_px(ctx)

        # The title is the first thing to go, but it goes on the height it
        # costs the rows — not on the cell's short side, which stripped
        # the heading off every narrow column whatever its height. It
        # shrinks to the 10px floor before it is dropped.
        title_html = ""
        if self.title:
            title_text, title_px = fit_caption_sized(ctx, self.title, width_px=avail_w)
            count = max(1, len(self.items))
            if title_text and (avail_h - title_px * 1.8) / count >= _LABELLED_ROW_PX:
                size = f"font-size: {title_px:.1f}px; " if title_px < lbl_px - 0.25 else ""
                title_html = (
                    f'<div class="t-label" style="{size}flex: none; text-align: left">'
                    f"{escape(title_text)}</div>"
                )
                avail_h -= title_px * 1.8

        rows_fit = max(1, int(avail_h / _MIN_ROW_PX))
        items = self.items[:rows_fit]
        if not items:
            return f'<div class="cell" style="align-items: stretch">{title_html}</div>'

        row_h = avail_h / len(items)
        # Row type is list-sized, not hero-sized: several rows share the
        # cell, so it scales with the row rather than the cell.
        text_px = max(9.0, min(20.0, 0.11 * min(ctx.width, ctx.height), row_h * 0.44))
        label_px_row = max(_ROW_LABEL_MIN_PX, min(text_px * 0.78, 0.075 * ctx.width))
        bar_px = max(4.0, min(14.0, row_h * 0.22))
        # One column for every percent so the bars all end on the same
        # pixel — a ragged right edge is what makes stacked bars look
        # accidental.
        pct_w = 4.2 * text_px * char_em(ctx)
        # The raw value column only survives in cells the kit keeps it in.
        value_shown = ctx.width >= 130 and ctx.height >= 130
        # The label names the bar, so it answers to the ROW's pitch, not
        # the cell height: a short cell drops the raw value (above) and
        # keeps a 9px label rather than leaving a row of anonymous bars.
        labels_shown = row_h >= label_px_row + bar_px + 3.0

        text_css = f"font-size: {text_px:.1f}px; font-weight: 700; line-height: 1;"
        label_css = (
            f"font-size: {label_px_row:.1f}px; font-weight: 700; line-height: 1; "
            "letter-spacing: 0.1em; color: var(--text-tertiary); text-align: left;"
        )

        rows = [
            self._row_html(
                ctx,
                state,
                item,
                index,
                avail_w=avail_w,
                text_px=text_px,
                label_px_row=label_px_row,
                bar_px=bar_px,
                pct_w=pct_w,
                text_css=text_css,
                label_css=label_css,
                value_shown=value_shown,
                labels_shown=labels_shown,
            )
            for index, item in enumerate(items)
        ]
        # Rows are separated by more than their own label sits from its
        # bar, so each label + bar reads as one unit.
        gap = max(3.0, row_h * 0.14)
        return (
            f'<div class="cell" style="align-items: stretch; gap: {gap:.0f}px">'
            f"{title_html}{''.join(rows)}</div>"
        )

    def _row_html(
        self,
        ctx: CellContext,
        state: WidgetState,
        item: dict[str, Any],
        index: int,
        *,
        avail_w: float,
        text_px: float,
        label_px_row: float,
        bar_px: float,
        pct_w: float,
        text_css: str,
        label_css: str,
        value_shown: bool,
        labels_shown: bool,
    ) -> str:
        """One progress row: label + raw value over bar + percent."""
        entity_id = item.get("entity_id")
        entity = state.get_entity(entity_id) if entity_id else None
        # None for an entity that reports no reading (unavailable/unknown),
        # exactly like ProgressWidget. A row with no entity configured
        # keeps its 0: the bar is for a goal nothing has counted toward
        # yet, which is a real zero.
        value = reading_of(entity) if entity is not None else 0.0

        label = item.get("label", "")
        if entity and not label:
            label = entity.friendly_name
        label = label or entity_id or "Item"

        unit = item.get("unit", "")
        if entity and not unit:
            unit = entity.unit or ""

        target = item.get("target", 100)
        percent = _percent(value, target)

        rgb = item.get("color")
        if isinstance(rgb, list):
            rgb = tuple(rgb)
        if rgb is None and ctx.theme is not None:
            # Cycled per row so a stack of bars reads as a set: through the
            # level accents, which leave out error look-alikes, so that
            # neighbouring rows never land on the same substitute.
            rotation = ctx.theme.level_accent_colors
            rgb = rotation[index % len(rotation)]
        color = css_rgb(rgb) if rgb else "var(--primary)"

        # A dead sensor has no amount to show against its target: "0/100"
        # would claim nothing has been counted, which is a measurement.
        value_text = PLACEHOLDER_VALUE if value is None else f"{value:.0f}/{target:.0f}"
        if unit and value is not None:
            value_text += f" {unit}"

        icon = item.get("icon")
        # Row icons are sized to the row's own type, not the kit's cell
        # scale, or they tower over the label they belong to.
        icon_html = (
            mdi_span(icon, "icon", f"font-size: {label_px_row * 1.25:.1f}px; color: {color}")
            if icon
            else ""
        )

        label_row = ""
        if labels_shown:
            budget = avail_w - pct_w * 0.2
            if icon_html:
                budget -= label_px_row * 1.7
            if value_shown:
                budget -= len(value_text) * label_px_row * char_em(ctx) + 6
            # Row labels track at 0.1em, tighter than the kit's caps
            # label the char budget is calibrated for.
            per_char = label_px_row * char_em(ctx, caps=True) * 0.92
            label_text = truncate_text(label.upper(), max(3, int(budget / per_char)))
            # Label and raw value share one size so the line reads as a
            # pair; the percent below is the row's actual readout. The
            # raw value is what a short row gives up — the label names
            # the bar, ``5000/10000`` only restates the percent.
            raw = ""
            if value_shown:
                raw = (
                    f'<span style="font-size: {label_px_row:.1f}px; '
                    "font-weight: 600; line-height: 1; flex: none; "
                    f'color: var(--text-secondary)">{escape(value_text)}</span>'
                )
            # No hide-short wrapper: the row decided for itself that it
            # has the pitch for a label, and the kit's media rule would
            # blank the label and its icon in every cell under 100px.
            label_row = (
                '<div style="display: flex; align-items: center; gap: 5px">'
                f"{icon_html}"
                f'<span style="{label_css} flex: 1 1 0; min-width: 0">'
                f"{escape(label_text)}</span>"
                f"{raw}</div>"
            )

        bar = bar_html(percent, color=color, track=track_css(ctx, rgb), thickness=f"{bar_px:.1f}px")
        # The percent column is a reading too: "--" in the same slot keeps
        # the bars ending on one pixel instead of shifting the layout.
        percent_text = PLACEHOLDER_VALUE if value is None else f"{percent:.0f}%"
        bar_row = (
            '<div style="display: flex; align-items: center; gap: 6px">'
            f'<div style="flex: 1 1 0; min-width: 0; display: flex">{bar}</div>'
            f'<span style="{text_css} flex: none; width: {pct_w:.0f}px; text-align: right">'
            f"{percent_text}</span>"
            "</div>"
        )
        return (
            '<div style="flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; '
            f'justify-content: center; gap: {max(2.0, bar_px * 0.35):.0f}px">'
            f"{label_row}{bar_row}</div>"
        )
