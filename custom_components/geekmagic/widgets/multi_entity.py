"""Multi Entity widget: several entities with their values in one list cell.

The Status List layout, but each row shows the entity's value and unit
instead of On/Off: the Multi Progress idea without the bars. Rows use the
``status_entities`` editor (entity, label, icon per row). Title, names and
icons can each be switched off.
"""

from __future__ import annotations

import contextlib
import math
from dataclasses import dataclass, replace
from html import escape
from typing import TYPE_CHECKING, Any, ClassVar

from ..const import ABSENT_STATES, PLACEHOLDER_NAME, PLACEHOLDER_VALUE
from ..htmldoc import css_rgb, mdi_span
from ._cardfit import fit_caption_sized
from ._cellkit import cell_box_px, cell_padding, hairline_css, tint_css
from ._textfit import TextMetrics, metrics_for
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


@dataclass(frozen=True)
class _Reading(_Row):
    """A list row whose reading may be a number (``number``, without its unit)."""

    number: str | None = None


def _is_number(text: str) -> bool:
    try:
        return math.isfinite(float(text))
    except ValueError:
        return False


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
    # Readings shrink together to this size before any of them truncates.
    _VALUE_MIN_PX = 9.0
    # A reading that fits its row (without names) only below this share of
    # the size the row would give it is an outlier, fitted on its own. Text
    # gets cut, so it waits until half (the sibling floor Layout._hero_caps
    # uses); a number only shrinks by itself, so it goes at two thirds.
    _TEXT_OUTLIER_SHARE = 0.5
    _NUMBER_OUTLIER_SHARE = 2 / 3
    # The narrowest name budget worth showing beside a reading.
    _NAME_MIN_W = 28.0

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

    def _value_text(self, entity: EntityState | None) -> tuple[str, str | None]:
        """The reading with its unit, and the bare number when the state is one."""
        if entity is None or str(entity.state).lower() in ABSENT_STATES:
            return PLACEHOLDER_VALUE, None
        value = str(entity.state)
        if self.precision is not None:
            with contextlib.suppress(TypeError, ValueError):
                value = f"{float(value):.{self.precision}f}"
        elif len(value) <= 12 and value.isalpha():
            value = value.title()
        unit = entity.unit if self.show_unit else ""
        text = f"{value} {unit}" if unit and unit not in ("°C", "°F", "%") else f"{value}{unit}"
        return text, value if _is_number(value) else None

    def _readings(self, ctx: CellContext, state: WidgetState) -> list[_Reading]:
        """One row per configured entity (a placeholder row when there are none)."""
        rows: list[_Reading] = []
        placeholder = [StatusEntry(entity_id="", label=PLACEHOLDER_NAME)]
        for index, entry in enumerate(self.entities or placeholder):
            entity_id, label = entry.entity_id, entry.label
            entity = state.get_entity(entity_id) if entity_id else None
            if entity and not label:
                label = entity.friendly_name
            # Accent-cycled per row, like Multi Progress.
            rgb = ctx.theme.get_accent_color(index) if ctx.theme is not None else None
            color = css_rgb(rgb) if rgb else "var(--primary)"
            text, number = self._value_text(entity)
            rows.append(
                _Reading(
                    label=str(label or entity_id or PLACEHOLDER_NAME),
                    state_text=text,
                    icon=self._row_icon(entry, entity),
                    color=color,
                    fill=tint_css(rgb, ctx.theme, _PILL_FILL_ALPHA) if rgb else color,
                    number=number,
                )
            )
        return rows

    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Rows of [icon] [name] value; icon and name can each be switched off."""
        # Names and readings are plain spans, never the kit's caps label.
        tm = replace(metrics_for(ctx.theme), uppercase=False)
        rows = self._readings(ctx, state)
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

        lead_w = icon_col + gap if self.show_icon else 0.0
        # Name and value share what the lead leaves, less the gap between them.
        room = avail - lead_w - gap - 2.0
        # Without names a reading has the row past its lead to itself.
        alone = avail - lead_w
        show_name, value_px, value_w = self._fit_values(
            tm, rows, row_h=row_h, avail=avail, room=room, alone=alone
        )
        name_budget = room - value_w
        name_px = self._name_px(tm, list[_Row](rows), row_h, name_budget) if show_name else 0.0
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
            value, px = self._place(tm, row, value_px, value_w)
            # Without a name the reading is pushed to the right edge by its
            # own margin: a spacer would add a second gap to the row.
            push = self.show_icon and not show_name
            parts.append(self._value_html(value, px, push=push))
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

    def _fit_values(
        self,
        tm: TextMetrics,
        rows: list[_Reading],
        *,
        row_h: float,
        avail: float,
        room: float,
        alone: float,
    ) -> tuple[bool, float, float]:
        """Whether names show, the readings' shared size, and their column width.

        Readings shrink together, down to the floor, until they leave the
        names their share (``keep``); names go when the widest still leaves
        them less than a readable width. A reading too long for its row even
        without names, short of a share of the size the row would give it,
        is an outlier: it sizes nothing and is fitted on its own to the
        column the others leave it (``_place``), so one long reading costs
        no row its name nor shrinks the others to a whisper. Names still go
        if that column would leave a text outlier fewer than three
        characters, or force a number below the floor or into a cut.
        """
        alone_px = max(12.0, min(row_h * 0.66, 32.0))

        def fits_alone(row: _Reading) -> bool:
            share = self._TEXT_OUTLIER_SHARE if row.number is None else self._NUMBER_OUTLIER_SHARE
            px = max(self._VALUE_MIN_PX, alone_px * share)
            return tm.width(row.state_text, px, "bold") <= alone

        texts = [r.state_text for r in rows]
        fitting = [r.state_text for r in rows if fits_alone(r)]
        outliers = [r for r in rows if not fits_alone(r)]
        if self.show_name and fitting:
            keep = max(0.38 * avail, 32.0)
            px = self._shrink_to(tm, fitting, max(10.0, min(row_h * 0.50, 20.0)), room - keep)
            value_w = max(tm.width(t, px, "bold") for t in fitting)
            if outliers:
                value_w = max(value_w, room - keep)
            if room - value_w >= self._NAME_MIN_W and all(
                self._keeps_its_sense(tm, r, px, value_w) for r in outliers
            ):
                return True, px, value_w
        # Without names the value owns the row, so it may grow.
        return False, self._shrink_to(tm, fitting or texts, alone_px, alone), alone

    def _keeps_its_sense(self, tm: TextMetrics, row: _Reading, px: float, width: float) -> bool:
        """Whether an outlier still reads right in ``width``: a few letters, every digit."""
        if row.number is None:
            return tm.width(f"{row.state_text[:3]}…", px, "bold") <= width
        return tm.width(row.number, self._VALUE_MIN_PX, "bold") <= width

    def _place(self, tm: TextMetrics, row: _Reading, px: float, width: float) -> tuple[str, float]:
        """The row's reading and its size in a column ``width`` wide, at most ``px``.

        Text that does not fit is cut at the shared size. A number never
        loses a digit while anything else can give: it shrinks on its own
        (the other rows keep their size) down to the floor, there drops its
        unit, then may go one step below the floor, and is cut only past that.
        """
        text = row.state_text
        if tm.width(text, px, "bold") <= width:
            return text, px
        if row.number is None:
            return tm.truncate(text, px, width, "bold", min_chars=1), px
        own_px = self._shrink_to(tm, [text], px, width)
        if tm.width(text, own_px, "bold") <= width:
            return text, own_px
        floor = self._VALUE_MIN_PX
        fitted = tm.fit_font_size(row.number, width, floor, "bold", min_px=floor * 0.9)
        # Rounded down: the markup's one decimal must not round it past the column.
        number_px = math.floor(fitted * 10) / 10
        return tm.truncate(row.number, number_px, width, "bold", min_chars=1), number_px

    def _shrink_to(self, tm: TextMetrics, texts: list[str], px: float, width: float) -> float:
        """The largest step down from ``px`` at which every text fits ``width``."""
        while px > self._VALUE_MIN_PX and max(tm.width(t, px, "bold") for t in texts) > width:
            px = max(self._VALUE_MIN_PX, px * 0.9)
        return px

    @staticmethod
    def _value_html(value: str, px: float, *, push: bool = False) -> str:
        """The row's reading, set in theme text: the value is not a state tint."""
        margin = "margin-left: auto; " if push else ""
        return (
            f'<span style="flex: none; {margin}font-size: {px:.1f}px; font-weight: 700; '
            f'line-height: 1; color: var(--text-primary)">{escape(value)}</span>'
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
