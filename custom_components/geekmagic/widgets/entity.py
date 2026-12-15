"""Entity widget for GeekMagic displays."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from html import escape
from typing import TYPE_CHECKING, Any, ClassVar

from ..const import (
    ABSENT_STATES,
    PLACEHOLDER_NAME,
    PLACEHOLDER_VALUE,
)
from ..htmldoc import css_rgb, mdi_span
from ._card import Header, card_html, header_html
from ._cardfit import (
    HERO_LINE,
    HERO_SHARE_SOLO,
    HERO_SHARE_STACKED,
    HERO_TRACKING_EM,
    HeroFit,
    caption_visible,
    cell_box,
    fit_caption_sized,
    fit_hero,
    hero_block,
    label_px,
    suffix_scale_for,
    suffix_width_em,
)
from ._cellkit import cell_box_px, cell_padding
from ._textfit import metrics_for
from .base import Widget, WidgetConfig
from .helpers import (
    format_timestamp,
    parse_precision,
    resolve_entity_icon,
    resolve_threshold_color,
    translate_binary_state,
)

if TYPE_CHECKING:
    from datetime import tzinfo

    from ..htmldoc import CellContext
    from .state import EntityState, WidgetState

# The card's anatomy is the iOS widget's: one HEADER (a tinted icon
# beside — or, in narrow cells, above — the caption) and the value
# underneath, as large as the cell allows. See ``_card.header_html``.
_MAX_HERO_PX = 124.0
_MIN_HERO_PX = 12.0

# Raw states whose icon renders in the muted tone (nothing is happening).
# ``disarmed`` is the alarm panel's off state: an unprotected house must not
# read as an active one.
_MUTED_STATES = frozenset(
    {"off", "false", "0", "closed", "disarmed", "not_home", "away", "idle", "standby", "paused"}
)

# Below this content height even a compact caption row would crowd the
# value out entirely.
_COMPACT_MIN_H = 40.0

# Only wrap a value onto two lines in cells with room to spare.
_WRAP_MIN_CELL = 130

# Supported layout modes for EntityWidget.
_LAYOUTS = ("stacked", "inline")

# Minimum inline icon glyph size (matches _card._ICON_MIN_PX).
_INLINE_ICON_MIN_PX = 13.0


@dataclass(frozen=True)
class _Resolved:
    """Entity state resolved for rendering, shared by stacked and inline layouts."""

    value: str
    unit: str
    name: str
    icon: str | None
    missing: bool
    tint: str
    hero_color: str | None = None


@dataclass(frozen=True)
class _Plan:
    """Everything render_html needs, resolved once per cell."""

    value: str
    unit: str
    missing: bool
    header: Header
    gap: float
    hero: HeroFit
    hero_color: str | None = None


@dataclass(frozen=True)
class _InlinePlan:
    """Resolved geometry for the single-row inline layout."""

    value: str
    unit: str
    missing: bool
    tint: str
    icon: str | None
    icon_px: float
    icon_gap: float
    label: str
    label_px: float
    col_gap: float
    pad_x: float
    pad_y: float
    hero: HeroFit
    hero_color: str | None = None


def _get_entity_icon(entity_state) -> str | None:
    """The entity's icon for its current state, without the ``mdi:`` prefix.

    Same resolution as a Status row (device-class state icon, explicit
    ``icon``, domain state map) plus the domain's plain glyph as a last
    resort, so a card never loses its identity when the state is unknown.
    """
    if entity_state is None:
        return None
    domain = entity_state.entity_id.split(".", maxsplit=1)[0]
    icon = resolve_entity_icon(
        domain, entity_state.state, entity_state.device_class, entity_state.icon
    )
    # header_html renders through the MDI font: a non-MDI override paints nothing.
    return icon.removeprefix("mdi:") if icon and icon.startswith("mdi:") else None


class EntityWidget(Widget):
    """Widget that displays a Home Assistant entity state."""

    WIDGET_TYPE: ClassVar[str] = "entity"
    SCHEMA: ClassVar[dict[str, Any]] = {
        "name": "Entity",
        "icon": "mdi:numeric",
        "category": "values",
        "description": "Any entity's state, big and bold",
        "needs_entity": True,
        "entity_domains": None,  # All domains
        "options": [
            {
                "key": "layout",
                "type": "select",
                "label": "Layout",
                "options": list(_LAYOUTS),
                "default": "stacked",
            },
            {"key": "show_name", "type": "boolean", "label": "Show Name", "default": True},
            {"key": "show_unit", "type": "boolean", "label": "Show Unit", "default": True},
            {"key": "show_icon", "type": "boolean", "label": "Show Icon", "default": True},
            {
                "key": "icon",
                "type": "icon",
                "label": "Icon Override",
            },
            # State-specific glyphs (issue #15). "Off" is the muted set
            # (off / closed / away / idle …) that greys the icon; "on" is
            # every other live state.
            {
                "key": "on_icon",
                "type": "icon",
                "label": "On Icon",
            },
            {
                "key": "off_icon",
                "type": "icon",
                "label": "Off Icon",
            },
            {
                "key": "precision",
                "type": "number",
                "label": "Decimal Places",
                "min": 0,
                "max": 5,
            },
            {"key": "attribute", "type": "text", "label": "Entity Attribute"},
            {"key": "color_thresholds", "type": "thresholds", "label": "Color Thresholds"},
        ],
    }

    # Default timestamp format when the option is absent. EntityWidget
    # leaves values untouched ("default"); the DateTime subclass overrides
    # this so its whole purpose — reformatting a timestamp — works out of
    # the box.
    DEFAULT_TIMESTAMP_FORMAT: ClassVar[str] = "default"

    def __init__(self, config: WidgetConfig) -> None:
        """Initialize the entity widget."""
        super().__init__(config)
        layout = config.options.get("layout", "stacked")
        self.layout = layout if layout in _LAYOUTS else "stacked"
        self.show_name = config.options.get("show_name", True)
        self.show_unit = config.options.get("show_unit", True)
        self.show_icon = config.options.get("show_icon", True)
        self.icon = config.options.get("icon")  # Explicit icon override
        self.on_icon = config.options.get("on_icon")
        self.off_icon = config.options.get("off_icon")
        self.precision = parse_precision(config.options.get("precision"))  # Decimal places
        # Attribute to read value from (instead of state)
        self.attribute = config.options.get("attribute")
        # Color thresholds (issues #325, #219)
        self.color_thresholds = config.options.get("color_thresholds", [])
        # Timestamp display formatting (issue #167). Only the DateTime
        # widget surfaces these options; a plain entity leaves values
        # untouched via the "default" fallback.
        self.timestamp_format = config.options.get(
            "timestamp_format", self.DEFAULT_TIMESTAMP_FORMAT
        )
        self.timestamp_custom_format = config.options.get("timestamp_custom_format")

    def _state_icon(self, entity: EntityState | None) -> str | None:
        """The configured on/off icon for the entity's current state, if any.

        Uses the same verdict that mutes the icon's tint, so glyph and
        colour switch together. Absent states (no entity, unavailable,
        unknown) are neither on nor off.
        """
        if entity is None:
            return None
        raw_state = entity.state.lower()
        if raw_state in ABSENT_STATES:
            return None
        if raw_state in _MUTED_STATES:
            return self.off_icon or None
        return self.on_icon or None

    def _timestamp_tz(self) -> tzinfo | None:
        """Display timezone for formatted timestamps; None means HA's."""
        return None

    def _resolve(self, ctx: CellContext, state: WidgetState) -> _Resolved:
        """Resolve entity value, unit, caption, icon, and tint."""
        entity = state.entity

        raw_numeric: float | None = None
        if entity is None:
            value = PLACEHOLDER_VALUE
            unit = ""
            name = self.label_for(
                None, state=state, fallback=self.config.entity_id or PLACEHOLDER_NAME
            )
        else:
            # Get value from attribute or state
            if self.attribute:
                raw_value = entity.get(self.attribute)
                if raw_value is not None and not isinstance(raw_value, bool):
                    try:
                        parsed_num = float(raw_value)
                        if math.isfinite(parsed_num):
                            raw_numeric = parsed_num
                    except (TypeError, ValueError):
                        pass
                # Containers must not headline their Python repr —
                # lists join readably, mappings read as absent.
                if isinstance(raw_value, list | tuple):
                    value = ", ".join(map(str, raw_value)) or PLACEHOLDER_VALUE
                elif isinstance(raw_value, dict) or raw_value is None:
                    value = PLACEHOLDER_VALUE
                else:
                    value = str(raw_value)
            else:
                value = entity.state
                if value in ABSENT_STATES:
                    # Absence reads as absence — a quiet dimmed marker,
                    # not a truncated "Unavail…" headline.
                    value = PLACEHOLDER_VALUE
                else:
                    try:
                        parsed_num = float(value)
                        if math.isfinite(parsed_num):
                            raw_numeric = parsed_num
                    except (TypeError, ValueError):
                        pass
                    if entity.entity_id.startswith("binary_sensor."):
                        value = translate_binary_state(value, entity.device_class)
                    elif isinstance(value, str) and value.isalpha() and len(value) <= 16:
                        # Title-case short alpha flag states ('on'→'On', 'home'→'Home')
                        # to match binary-sensor 'Open'/'Closed' style.
                        value = value.title()
            # Reformat datetime values (issue #167). Only touches values
            # that actually parse as ISO timestamps, so ordinary states
            # and numbers pass through untouched.
            if self.timestamp_format != "default" and value != PLACEHOLDER_VALUE:
                formatted = format_timestamp(
                    value,
                    self.timestamp_format,
                    state.now,
                    self.timestamp_custom_format,
                    self._timestamp_tz(),
                )
                if formatted is not None:
                    value = formatted
            # Apply precision formatting if specified and value is numeric
            if self.precision is not None:
                try:
                    numeric_value = float(value)
                    formatted = f"{numeric_value:.{self.precision}f}"
                    # "1e-9" at precision 3 rounds to "0.000", which reads
                    # as zero — keep the original for tiny non-zero values.
                    if numeric_value == 0.0 or float(formatted) != 0.0:
                        value = formatted
                except (ValueError, TypeError):
                    pass  # Keep original value if not numeric
            unit = entity.unit if self.show_unit else ""
            name = self.label_for(entity, state=state)

        # Narrow columns: long word units (km/h, L/min) cost the digits
        # their size — drop them before the value has to shrink or
        # mangle. Short suffixes (°, %, °C, kWh, kVA, rpm) are cheap and
        # keep their meaning; a bare "22" in a footer cell reads as noise.
        if unit and len(unit) > 3 and ctx.width < 100:
            unit = ""

        # Determine icon to use: the state's own icon > the override >
        # HA's icon for the entity.
        icon = self._state_icon(entity) or self.icon
        if not icon and self.show_icon:
            icon = _get_entity_icon(entity)

        # "--" is the absence of a value, not a value: it reads as a
        # dimmed marker rather than a headline set in 100px dashes.
        missing = value == PLACEHOLDER_VALUE

        threshold_rgb = (
            resolve_threshold_color(raw_numeric, self.color_thresholds)
            if raw_numeric is not None
            else None
        )
        tint_rgb = threshold_rgb or self.config.color
        tint = css_rgb(tint_rgb) if tint_rgb else ctx.accent()
        # The icon carries the STATE from a distance: an entity that is
        # off / closed / away goes to the muted tone (iOS Home's grey
        # tile), so a glance across the room tells on from off before a
        # single word is legible.
        raw_state = entity.state.lower() if entity is not None else ""
        if not tint_rgb and (missing or raw_state in _MUTED_STATES):
            tint = "var(--muted)"
        hero_color: str | None = (
            "var(--text-tertiary)"
            if missing
            else (css_rgb(threshold_rgb) if threshold_rgb is not None else None)
        )

        return _Resolved(
            value=value,
            unit=unit,
            name=name,
            icon=icon,
            missing=missing,
            tint=tint,
            hero_color=hero_color,
        )

    def _plan(self, ctx: CellContext, state: WidgetState) -> _Plan:
        """Resolve value, identity, and the fitted hero for the stacked layout."""
        r = self._resolve(ctx, state)
        box_w, box_h = cell_box(ctx)
        bands_kept = caption_visible(ctx)
        # Short cells (hero-layout footers, ~65px) still owe the value
        # its identity — a bare "85" reads as noise. The header row
        # shrinks instead of disappearing.
        compact_identity = not bands_kept and box_h >= _COMPACT_MIN_H
        show_caption = bool(r.name) and self.show_name and (bands_kept or compact_identity)
        show_icon = bool(r.icon) and (bands_kept or compact_identity)
        header = header_html(
            ctx,
            r.name if show_caption else "",
            r.icon if show_icon else None,
            r.tint,
            width_px=box_w,
            # Compact cells manage the header's visibility themselves —
            # the kit's hide-short must not re-hide the row it shrank for.
            hide="hide-short" if bands_kept else "",
        )

        # Header and hero are one centred block: the gap between them
        # scales with the cell, and the hero gets everything else.
        gap = max(3.0, min(0.09 * box_h, 16.0)) if header else 0.0
        share = HERO_SHARE_STACKED if header else HERO_SHARE_SOLO
        free_h = box_h - header.band_px - gap

        max_hero = min(_MAX_HERO_PX, 0.34 * box_h) if r.missing else _MAX_HERO_PX
        # Sibling cells in the same layout may have agreed on a common
        # size (see Layout._hero_caps) — never exceed it.
        cap = ctx.extra.get("hero_px_cap")
        if cap:
            max_hero = min(max_hero, float(cap))

        hero = fit_hero(
            r.value,
            ctx,
            box_w,
            max(16.0, free_h * share),
            suffix=r.unit,
            suffix_scale=suffix_scale_for(r.unit),
            allow_wrap=min(ctx.width, ctx.height) >= _WRAP_MIN_CELL,
            max_px=max_hero,
            min_px=_MIN_HERO_PX,
        )
        return _Plan(
            value=r.value,
            unit=r.unit,
            missing=r.missing,
            header=header,
            gap=gap,
            hero=hero,
            hero_color=r.hero_color,
        )

    def _plan_inline(self, ctx: CellContext, state: WidgetState) -> _InlinePlan:
        """Resolve value, identity, and fitted hero for the single-row layout.

        Designed for wide/short cells (2-row, 3-row, hero footers) where
        stacking header over value starves the digits vertically. Icon and
        optional label anchor to the left; the value takes the full height
        on the right.
        """
        r = self._resolve(ctx, state)
        pad_x, pad_y = cell_padding(ctx)
        usable_w, usable_h = cell_box_px(ctx, pad_x, pad_y)

        show_icon = bool(r.icon)
        show_label = bool(r.name) and self.show_name

        max_hero = min(_MAX_HERO_PX, 0.34 * usable_h) if r.missing else _MAX_HERO_PX
        cap = ctx.extra.get("hero_px_cap")
        if cap:
            max_hero = min(max_hero, float(cap))

        col_gap = max(5.0, min(usable_w * 0.045, 14.0))
        hero_h = max(16.0, usable_h * 0.88)

        icon_px = 0.0
        icon_gap = 0.0
        fitted_label = ""
        fitted_label_px = 0.0

        if not show_icon and not show_label:
            col_gap = 0.0
            hero_w = usable_w
            hero_h = max(16.0, usable_h * HERO_SHARE_SOLO)
        elif show_icon and not show_label:
            # Icon-only left side: bold tinted glyph on the left, big value on the right.
            icon_px = max(_INLINE_ICON_MIN_PX, min(usable_h * 0.56, usable_w * 0.24, 56.0))
            hero_w = max(20.0, usable_w - icon_px * 1.1 - col_gap)
        else:
            # Label (with optional icon) on the left, hero on the right.
            # Reserve a fair share for the hero while letting short values
            # yield unused width to longer labels.
            avail = max(16.0, usable_w - col_gap)
            hero_metrics = replace(metrics_for(ctx.theme), uppercase=False)
            hero_em = hero_metrics.width(r.value, 1.0, "bold", HERO_TRACKING_EM) + suffix_width_em(
                r.unit, ctx, scale=suffix_scale_for(r.unit)
            )
            hero_nat_w = hero_em * min(max_hero, hero_h / HERO_LINE)

            left_max_w = max(avail - hero_nat_w, min(avail * 0.58, max(avail * 0.45, 56.0)))
            left_max_w = min(left_max_w, avail * 0.65)
            cap_top = max(10.0, min(label_px(ctx), usable_h * 0.32))

            if show_icon:
                # Geometric icon size so sibling rows keep uniform icons
                # regardless of label length.
                icon_px = max(_INLINE_ICON_MIN_PX, min(usable_h * 0.34, usable_w * 0.11, 28.0))
                icon_gap = max(4.0, min(icon_px * 0.28, 7.0))
                label_budget = max(0.0, left_max_w - icon_px * 1.1 - icon_gap)
                fitted_label, fitted_label_px = (
                    fit_caption_sized(r.name, ctx, label_budget, max_px=cap_top)
                    if label_budget > 0
                    else ("", 0.0)
                )
                if not fitted_label:
                    # Label couldn't keep 4 characters: fall back to prominent icon-only.
                    icon_px = max(_INLINE_ICON_MIN_PX, min(usable_h * 0.56, usable_w * 0.24, 56.0))
                    icon_gap = 0.0
                    left_actual_w = icon_px * 1.1
                else:
                    label_metrics = metrics_for(ctx.theme)
                    label_w = label_metrics.width(
                        fitted_label, fitted_label_px, "bold", label_metrics.label_tracking
                    )
                    left_actual_w = icon_px * 1.1 + icon_gap + label_w
            else:
                fitted_label, fitted_label_px = fit_caption_sized(
                    r.name, ctx, left_max_w, max_px=cap_top
                )
                if fitted_label:
                    label_metrics = metrics_for(ctx.theme)
                    left_actual_w = label_metrics.width(
                        fitted_label, fitted_label_px, "bold", label_metrics.label_tracking
                    )
                else:
                    col_gap = 0.0
                    left_actual_w = 0.0

            hero_w = max(20.0, usable_w - left_actual_w - col_gap)

        hero = fit_hero(
            r.value,
            ctx,
            hero_w,
            hero_h,
            suffix=r.unit,
            suffix_scale=suffix_scale_for(r.unit),
            allow_wrap=False,
            max_px=max_hero,
            min_px=_MIN_HERO_PX,
        )
        return _InlinePlan(
            value=r.value,
            unit=r.unit,
            missing=r.missing,
            tint=r.tint,
            icon=r.icon if show_icon else None,
            icon_px=icon_px,
            icon_gap=icon_gap,
            label=fitted_label,
            label_px=fitted_label_px,
            col_gap=col_gap,
            pad_x=pad_x,
            pad_y=pad_y,
            hero=hero,
            hero_color=r.hero_color,
        )

    def _render_inline(self, ctx: CellContext, state: WidgetState) -> str:
        """Render the single-row inline layout."""
        p = self._plan_inline(ctx, state)
        left_parts: list[str] = []
        if p.icon:
            left_parts.append(
                mdi_span(
                    p.icon,
                    "icon",
                    f"color: {p.tint}; font-size: {p.icon_px:.1f}px; flex: none",
                )
            )
        if p.label:
            left_parts.append(
                f'<div class="t-label" style="font-size: {p.label_px:.1f}px; '
                f'text-align: left; flex: none">{escape(p.label)}</div>'
            )

        left_html = ""
        if len(left_parts) == 2:
            left_html = (
                '<div style="display: flex; align-items: center; '
                f'gap: {p.icon_gap:.1f}px; flex: none">{"".join(left_parts)}</div>'
            )
        elif left_parts:
            left_html = left_parts[0]

        hero_style = "flex: none; text-align: right"
        if p.hero_color:
            hero_style += f"; color: {p.hero_color}"
        hero_html = hero_block(p.hero, suffix=p.unit, suffix_scale=suffix_scale_for(p.unit))
        hero_div = f'<div class="t-hero" style="{hero_style}">{hero_html}</div>'

        justify = "space-between" if left_html else "center"
        return (
            f'<div class="cell row" style="padding: {p.pad_y:.1f}px {p.pad_x:.1f}px; '
            f"justify-content: {justify}; align-items: center; gap: {p.col_gap:.1f}px; "
            f'text-align: left">{left_html}{hero_div}</div>'
        )

    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Render the entity widget."""
        if self.layout == "inline":
            return self._render_inline(ctx, state)
        p = self._plan(ctx, state)
        return card_html(
            header=p.header,
            hero=hero_block(p.hero, suffix=p.unit, suffix_scale=suffix_scale_for(p.unit)),
            hero_color=p.hero_color,
            hero_is_html=True,
            stack_gap_px=p.gap,
            ctx=ctx,
        )

    def hero_hint(self, ctx: CellContext, state: WidgetState) -> tuple[str, float] | None:
        """The size this cell's hero fits at, for sibling harmony.

        Numbers and words are harmonised separately: a grid of readings
        should share one size, and so should a row of "On" / "Off" /
        "Locked" — but a long word must not shrink the numbers beside it.
        """
        if self.layout == "inline":
            p = self._plan_inline(ctx, state)
            if p.missing or p.hero.wrapped:
                return None
            kind = "inline_num" if any(ch.isdigit() for ch in p.value) else "inline_word"
            return kind, p.hero.px
        p = self._plan(ctx, state)
        if p.missing or p.hero.wrapped:
            return None
        kind = "num" if any(ch.isdigit() for ch in p.value) else "word"
        return kind, p.hero.px
