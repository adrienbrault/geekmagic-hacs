"""Multi Entity widget: several entities with their values in one list cell.

The Status List layout, but each row shows the entity's value and unit
instead of On/Off: the Multi Progress idea without the bars. Rows use the
``status_entities`` editor (entity, label, icon per row). Title, names and
icons can each be switched off.
"""

from __future__ import annotations

import contextlib
from html import escape
from typing import TYPE_CHECKING, Any, ClassVar

from ..const import ABSENT_STATES, PLACEHOLDER_NAME, PLACEHOLDER_VALUE
from ..htmldoc import css_rgb, mdi_span
from ._cardfit import fit_caption_sized
from ._cellkit import cell_box_px, cell_padding, hairline_css, tint_css
from ._textfit import metrics_for
from .base import WidgetConfig
from .status import (
    _PILL_FILL_ALPHA,
    StatusEntry,
    StatusListWidget,
    _Row,
)

if TYPE_CHECKING:
    from ..htmldoc import CellContext
    from .state import EntityState, WidgetState


class MultiEntityWidget(StatusListWidget):
    """A titled list of entities, each with its icon, name and value."""

    WIDGET_TYPE: ClassVar[str] = "multi_entity"
    SCHEMA: ClassVar[dict[str, Any]] = {
        "name": "Multi Entity",
        "icon": "mdi:format-list-text",
        "category": "values",
        "description": "Several entity values, one row per entity",
        "uses_label": False,
        "needs_entity": False,
        "options": [
            {"key": "show_title", "type": "boolean", "label": "Show Title", "default": True},
            {
                "key": "title",
                "type": "text",
                "label": "Title",
                "visible_when": {"show_title": [True]},
            },
            {"key": "entities", "type": "status_entities", "label": "Entities"},
            {"key": "show_name", "type": "boolean", "label": "Show Name", "default": True},
            {"key": "show_icon", "type": "boolean", "label": "Show Icon", "default": True},
            {"key": "show_unit", "type": "boolean", "label": "Show Unit", "default": True},
            {
                "key": "precision",
                "type": "number",
                "label": "Decimal Places",
                "min": 0,
                "max": 5,
            },
        ],
    }

    # Larger ceiling than Status List: the value is the point of the row.
    _ROW_MAX = 64.0

    def __init__(self, config: WidgetConfig) -> None:
        """Initialize the multi-entity widget."""
        super().__init__(config)
        self.show_unit = config.options.get("show_unit", True)
        self.show_name = config.options.get("show_name", True) is not False
        self.show_icon = config.options.get("show_icon", True) is not False
        if config.options.get("show_title", True) is False:
            self.title = None
        precision = config.options.get("precision")
        try:
            self.precision = int(precision) if precision not in (None, "") else None
        except (TypeError, ValueError):
            self.precision = None

    def _value_text(self, entity: EntityState | None) -> str:
        if entity is None or str(entity.state).lower() in ABSENT_STATES:
            return PLACEHOLDER_VALUE
        value = str(entity.state)
        if self.precision is not None:
            with contextlib.suppress(TypeError, ValueError):
                value = f"{float(value):.{self.precision}f}"
        elif len(value) <= 12 and value.isalpha():
            value = value.title()
        unit = entity.unit if self.show_unit else ""
        return f"{value} {unit}" if unit and unit not in ("°C", "°F", "%") else f"{value}{unit}"

    def _resolve_rows(self, ctx: CellContext, state: WidgetState) -> list[_Row]:
        rows: list[_Row] = []
        placeholder = [StatusEntry(entity_id="", label=PLACEHOLDER_NAME)]
        for index, entry in enumerate(self.entities or placeholder):
            entity_id, label = entry.entity_id, entry.label
            entity = state.get_entity(entity_id) if entity_id else None
            if entity and not label:
                label = entity.friendly_name
            # Accent-cycled per row, like Multi Progress.
            rgb = ctx.theme.get_accent_color(index) if ctx.theme is not None else None
            color = css_rgb(rgb) if rgb else "var(--primary)"
            rows.append(
                _Row(
                    label=str(label or entity_id or PLACEHOLDER_NAME),
                    state_text=self._value_text(entity),
                    icon=self._row_icon(entry, entity),
                    color=color,
                    fill=tint_css(rgb, ctx.theme, _PILL_FILL_ALPHA) if rgb else color,
                )
            )
        return rows

    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Rows of [icon] [name] value; icon and name can each be switched off."""
        tm = metrics_for(ctx.theme)
        rows = self._resolve_rows(ctx, state)
        pad_x, pad_y = cell_padding(ctx)
        avail, usable_h = cell_box_px(ctx, pad_x, pad_y)
        row_max = min(self._ROW_MAX, ctx.width * 0.30)

        title_text, title_px = (
            fit_caption_sized(self.title, ctx, avail) if self.title else ("", 0.0)
        )
        title_h = title_px * 1.9 if title_text else 0.0
        show_title = bool(title_text) and (usable_h - title_h) / len(rows) >= self._ROW_MIN
        rows_h = usable_h - (title_h if show_title else 0.0)
        if rows_h / len(rows) < self._ROW_MIN:
            rows = rows[: max(1, int(rows_h // self._ROW_MIN))]
        row_h = min(rows_h / len(rows), row_max)

        # Icons sized to the row's text, not the cell: a list icon that
        # towers over its name starves the name of width.
        icon_px = max(12.0, min(row_h * 0.55, 22.0)) if self.show_icon else 0.0
        icon_col = icon_px
        gap = max(4.0, min(row_h * 0.14, 8.0))

        show_name = self.show_name
        # Without names the value owns the row, so it may grow.
        if show_name:
            value_px = max(10.0, min(row_h * 0.50, 20.0))
        else:
            value_px = max(12.0, min(row_h * 0.66, 32.0))
        lead_w = icon_col + gap if self.show_icon else 0.0
        keep = max(0.38 * avail, 32.0) if show_name else 0.0
        while True:
            value_w = max(tm.width(r.state_text, value_px, "bold") for r in rows)
            name_budget = avail - lead_w - value_w - gap - 2.0
            if name_budget >= keep or value_px <= 9.0:
                break
            value_px = max(9.0, value_px * 0.9)
        # Too narrow for a readable name: drop it rather than overlap.
        if show_name and name_budget < 28.0:
            show_name = False
            value_px = max(12.0, min(row_h * 0.66, 32.0))
            while value_px > 9.0 and (
                max(tm.width(r.state_text, value_px, "bold") for r in rows) + lead_w > avail
            ):
                value_px = max(9.0, value_px * 0.9)
        name_px = self._name_px(tm, rows, row_h, name_budget) if show_name else 0.0
        hairline = hairline_css(ctx.theme)

        body = []
        for index, row in enumerate(rows):
            parts = []
            if self.show_icon:
                parts.append(self._lead_html(row, icon_px))
            if show_name:
                px = name_px
                if tm.width(row.label, px, "semibold") > name_budget:
                    px = tm.fit_font_size(row.label, name_budget, px, "semibold", min_px=px * 0.88)
                name = tm.truncate(row.label, px, name_budget, "semibold", min_chars=3)
                parts.append(
                    f'<span style="flex: 1; min-width: 0; font-size: {px:.1f}px; '
                    "font-weight: 600; line-height: 1.05; white-space: nowrap; "
                    f'color: var(--text-primary)">{escape(name)}</span>'
                )
            elif self.show_icon:
                parts.append('<span style="flex: 1"></span>')
            parts.append(self._value_html(row, value_px))
            justify = "center" if not (self.show_icon or show_name) else "flex-start"
            sep = f"border-top: 1px solid {hairline}; " if index > 0 else ""
            body.append(
                f'<div style="{sep}height: {row_h:.1f}px; flex: none; display: flex; '
                f'align-items: center; justify-content: {justify}; gap: {gap:.1f}px">'
                f"{''.join(parts)}</div>"
            )

        title_html = ""
        if show_title:
            title_html = (
                '<div class="t-label" style="text-align: left; flex: none; '
                f"font-size: {title_px:.1f}px; "
                f'padding-bottom: {title_px * 0.55:.1f}px">{escape(title_text)}</div>'
            )
        return (
            f'<div class="cell" style="padding: {pad_y:.1f}px {pad_x:.1f}px; '
            'align-items: stretch; justify-content: center; text-align: left">'
            f"{title_html}"
            '<div style="flex: none; display: flex; flex-direction: column">'
            f"{''.join(body)}</div></div>"
        )

    @staticmethod
    def _value_html(row: _Row, px: float) -> str:
        """The row's reading, set in theme text: the value is not a state tint."""
        return (
            f'<span style="flex: none; font-size: {px:.1f}px; font-weight: 700; '
            f'line-height: 1; color: var(--text-primary)">{escape(row.state_text)}</span>'
        )

    @staticmethod
    def _lead_html(row: _Row, icon_px: float) -> str:
        """Icon flush with the title's left edge.

        MDI glyphs carry ~1/12 em of side bearing, so the glyph is pulled
        left by that much to line its ink up with the title's first letter.
        """
        if row.icon:
            return mdi_span(
                row.icon,
                "icon",
                f"font-size: {icon_px:.1f}px; color: {row.color}; flex: none; "
                f"width: {icon_px:.1f}px; margin-left: {-icon_px / 12:.1f}px; "
                "text-align: left",
            )
        dot = max(6.0, icon_px * 0.45)
        return (
            f'<span style="flex: none; width: {dot:.1f}px; height: {dot:.1f}px; '
            f'border-radius: 50%; background: {row.color}"></span>'
        )
