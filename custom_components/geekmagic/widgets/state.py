"""Widget state containers for pure render pattern.

These immutable dataclasses are injected into widget render() methods,
providing all state needed for rendering without side effects.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from PIL import Image

    from ..radar_tiles import RadarCell
    from .base import Widget

_LOGGER = logging.getLogger(__name__)


def empty_display_context() -> dict[str, str]:
    """Return an empty ``display`` template context (when not rendering for a display)."""
    return {
        "device_id": "",
        "name": "",
        "area_id": "",
        "area_name": "",
    }


@dataclass(frozen=True)
class EntityState:
    """Immutable snapshot of a Home Assistant entity state.

    Provides convenient properties for common attributes.
    """

    entity_id: str
    state: str
    attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def friendly_name(self) -> str:
        """Get friendly name or entity_id as fallback."""
        return self.attributes.get("friendly_name", self.entity_id)

    @property
    def unit(self) -> str:
        """Get unit of measurement."""
        return self.attributes.get("unit_of_measurement", "")

    @property
    def icon(self) -> str | None:
        """Get icon name."""
        return self.attributes.get("icon")

    @property
    def device_class(self) -> str | None:
        """Get device class."""
        return self.attributes.get("device_class")

    def get(self, key: str, default: Any = None) -> Any:
        """Get attribute value."""
        return self.attributes.get(key, default)

    def numeric(self, attribute: str | None = None, default: float = 0.0) -> float:
        """Coerce the state (or an attribute) to float, with a safe fallback.

        Widgets reach for this constantly — gauges, progress bars, sparkline
        sources — and used to each carry their own ``_extract_numeric``
        helper. Centralising it here keeps the conversion rule (any
        ValueError/TypeError → ``default``) in one place.
        """
        raw = self.attributes.get(attribute) if attribute else self.state
        if raw is None:
            return default
        try:
            return float(raw)  # type: ignore[arg-type]
        except (ValueError, TypeError):
            return default


@dataclass(frozen=True)
class WidgetState:
    """All state a widget needs to render, injected by coordinator.

    This enables pure functional rendering - given the same ctx and state,
    render() returns the same Component tree.

    Attributes:
        entity: Primary entity from config.entity_id
        entities: Additional entities for multi-entity widgets
        history: Pre-fetched history data for charts
        image: Pre-fetched camera image
        forecast: Pre-fetched weather forecast data
        forecasts / histories / pictures: What an HTML widget's template
            functions read, by entity id (and history window)
        radar: Rain Radar frames and basemap, cropped to the cell
        now: Current datetime with timezone
        templates: Rendered Jinja templates of this widget, source -> output
    """

    # Primary entity (from config.entity_id)
    entity: EntityState | None = None

    # Additional entities (for multi-entity widgets like weather)
    entities: dict[str, EntityState] = field(default_factory=dict)

    # Pre-fetched data
    history: list[float] = field(default_factory=list)
    candlestick_data: list[tuple[float, float, float, float]] = field(default_factory=list)
    image: Image.Image | None = field(default=None)
    forecast: list[dict[str, Any]] = field(default_factory=list)

    # HTML widget data functions, keyed by their literal arguments:
    # forecast(entity_id), history(entity_id, hours), and picture(entity_id)
    # as a data: URI already fitted to the cell
    forecasts: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    histories: dict[tuple[str, float], list[float]] = field(default_factory=dict)
    pictures: dict[str, str] = field(default_factory=dict)

    # Rain Radar widget: its snapshot cut to this cell (radar_tiles.RadarCell)
    radar: RadarCell | None = None

    # Current time (for clock widgets)
    now: datetime | None = None

    # Widget-authored Jinja templates (label, text content), rendered in
    # the event loop before the executor render. Keyed by template source;
    # a source without an entry (failed, or no hass to render it) is shown
    # raw. See ``Widget.template_sources``.
    templates: dict[str, str] = field(default_factory=dict)

    # The display rendering this frame (device_id, name, area_id, area_name).
    # Empty strings when rendering without a display (e.g. generic preview).
    display: dict[str, str] = field(default_factory=empty_display_context)

    # On-demand lookup for dynamically resolved entity IDs (e.g. HTML templates
    # calling states(var) where the entity ID is computed from display.area_id).
    lookup_entity: Callable[[str], EntityState | None] | None = field(
        default=None, repr=False, compare=False
    )

    def get_entity(self, entity_id: str) -> EntityState | None:
        """Get entity by ID, checking primary, pre-fetched entities, then live lookup."""
        if self.entity and self.entity.entity_id == entity_id:
            return self.entity
        if (found := self.entities.get(entity_id)) is not None:
            return found
        if self.lookup_entity is not None and isinstance(entity_id, str) and entity_id:
            return self.lookup_entity(entity_id)
        return None

    def has_history(self) -> bool:
        """Check if history data is available."""
        return len(self.history) >= 2


def snapshot_entity(get_state: Callable[[str], Any], entity_id: str) -> EntityState | None:
    """Snapshot one entity state from ``get_state`` (``hass.states.get`` or lookalike)."""
    ha_state = get_state(entity_id)
    if ha_state is None:
        return None
    return EntityState(
        entity_id=ha_state.entity_id,
        state=ha_state.state,
        attributes=dict(ha_state.attributes),
    )


def build_entity_states(
    get_state: Callable[[str], Any],
    widget: Widget,
) -> tuple[EntityState | None, dict[str, EntityState]]:
    """Snapshot a widget's entity dependencies as EntityStates.

    Returns the primary entity (from ``widget.config.entity_id``) and a
    mapping of every additional entity declared by
    ``widget.get_entities()``. ``get_state`` is ``hass.states.get`` (or
    any lookalike returning objects with ``entity_id``/``state``/
    ``attributes``); missing entities are skipped so widgets keep their
    graceful unknown/empty fallbacks.

    Shared by the coordinator's production render and the websocket
    preview so both resolve the same dependencies for a widget.
    """
    primary_id = widget.config.entity_id
    primary = snapshot_entity(get_state, primary_id) if primary_id else None
    additional: dict[str, EntityState] = {}
    # One widget with a broken entity list must not fail the whole frame:
    # an exception here would escape the coordinator's update and mark the
    # device offline (issue #183). The widget keeps what was resolved and
    # renders — or shows its own error cell — like any other cell.
    try:
        for eid in widget.get_entities():
            # A malformed id costs only itself, not the valid ids after it.
            if eid == "":
                continue
            if not isinstance(eid, str):
                _LOGGER.warning(
                    "Widget %s failed to resolve its entities: skipping malformed id %r",
                    type(widget).__name__,
                    eid,
                )
                continue
            if eid == primary_id or eid in additional:
                continue
            entity = snapshot_entity(get_state, eid)
            if entity is not None:
                additional[eid] = entity
    except Exception:
        _LOGGER.exception("Widget %s failed to resolve its entities", type(widget).__name__)
    return primary, additional
