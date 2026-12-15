"""Tests for state-aware icons, on_icon/off_icon overrides, and lock on/off state."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.icons import MDI_CODEPOINTS, get_mdi_char
from custom_components.geekmagic.widgets import WIDGET_TYPE_SCHEMAS
from custom_components.geekmagic.widgets.base import Widget, WidgetConfig
from custom_components.geekmagic.widgets.entity import EntityWidget
from custom_components.geekmagic.widgets.helpers import (
    ON_STATES,
    get_domain_state_icon,
    resolve_entity_icon,
)
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.status import (
    StatusListWidget,
    StatusWidget,
    _entity_status_icon,
    _is_entity_on,
)
from scripts.mock_hass import MockHass, create_security_states

from .conftest import ctx_for

# ============================================================================
# State-aware icons: derived by the widget, never injected by the sample mock
# ============================================================================


def _glyph(icon: str) -> str:
    """The HTML entity an MDI icon paints as."""
    return f"&#x{MDI_CODEPOINTS[icon.removeprefix('mdi:')]};"


def _entity(mock: MockHass, entity_id: str) -> EntityState:
    """The entity as a widget would see it (attributes included)."""
    state = mock.states.get(entity_id)
    assert state is not None
    return EntityState(entity_id, state.state, dict(state.attributes))


def _render_entity(
    entity_id: str,
    state: str,
    attributes: dict | None = None,
    size: tuple[int, int] = (240, 240),
) -> str:
    """Render an Entity card for this state, as the device would."""
    widget = EntityWidget(WidgetConfig(widget_type="entity", slot=0, entity_id=entity_id))
    entity = EntityState(entity_id, state, attributes or {})
    return widget.render_html(ctx_for(*size), WidgetState(entity=entity))


class TestResolveEntityIcon:
    """Every domain HA gives state icons gets them here too."""

    @pytest.mark.parametrize(
        ("domain", "state", "expected"),
        [
            # lock — the original regression
            ("lock", "unlocked", "mdi:lock-open-variant"),
            ("lock", "locked", "mdi:lock"),
            ("lock", "jammed", "mdi:lock-alert"),
            # alarm: the state IS the meaning (`disarmed` is not `armed_home`)
            ("alarm_control_panel", "disarmed", "mdi:shield-off"),
            ("alarm_control_panel", "armed_home", "mdi:shield-home"),
            ("alarm_control_panel", "armed_away", "mdi:shield-lock"),
            ("alarm_control_panel", "triggered", "mdi:bell-ring"),
            # valve
            ("valve", "open", "mdi:valve-open"),
            ("valve", "closed", "mdi:valve-closed"),
            ("valve", "opening", "mdi:valve"),
            # update
            ("update", "on", "mdi:package-up"),
            ("update", "off", "mdi:package"),
            # presence
            ("person", "home", "mdi:account"),
            ("person", "not_home", "mdi:account-arrow-right"),
            ("device_tracker", "not_home", "mdi:account-arrow-right"),
            # weather / calendar / remote / camera
            ("weather", "rainy", "mdi:weather-rainy"),
            ("weather", "sunny", "mdi:weather-sunny"),
            ("calendar", "off", "mdi:calendar-blank"),
            ("calendar", "on", "mdi:calendar-check"),
            ("remote", "off", "mdi:remote-off"),
            ("camera", "off", "mdi:video-off"),
            # already-covered domains still work
            ("light", "off", "mdi:lightbulb-off"),
            ("cover", "closed", "mdi:card"),  # generic cover, HA core's own default
            ("media_player", "off", "mdi:cast-off"),
            ("script", "on", "mdi:script-text-play"),
            ("switch", "off", "mdi:toggle-switch-variant-off"),
        ],
    )
    def test_domain_state_icon(self, domain: str, state: str, expected: str) -> None:
        assert resolve_entity_icon(domain, state) == expected

    def test_binary_sensor_device_class_state_icon(self) -> None:
        """A tripped motion sensor is not painted with its resting glyph."""
        assert resolve_entity_icon("binary_sensor", "off", "motion") == "mdi:motion-sensor-off"
        assert resolve_entity_icon("binary_sensor", "on", "motion") == "mdi:motion-sensor"

    def test_binary_sensor_state_icon_beats_explicit_icon(self) -> None:
        """The device-class glyph is more specific than a hand-set icon."""
        assert (
            resolve_entity_icon("binary_sensor", "on", "door", icon="mdi:home") == "mdi:door-open"
        )

    def test_explicit_icon_wins_for_other_domains(self) -> None:
        """A hand-set icon is left alone — the state never overrides it."""
        assert resolve_entity_icon("lock", "unlocked", icon="mdi:garage") == "mdi:garage"

    def test_cover_device_class_uses_its_own_glyphs(self) -> None:
        """A garage door reads as a garage, closed or open."""
        assert resolve_entity_icon("cover", "closed", "garage") == "mdi:garage"
        assert resolve_entity_icon("cover", "open", "garage") == "mdi:garage-open"

    def test_sensor_device_class_glyph(self) -> None:
        """A sensor with no state map still gets its device-class glyph."""
        assert resolve_entity_icon("sensor", "21.5", "temperature") == "mdi:thermometer"

    def test_domain_without_state_map_keeps_its_default(self) -> None:
        """No state map for this domain leaves its plain glyph."""
        assert resolve_entity_icon("scene", "on") == "mdi:palette"

    def test_unknown_icon_for_status_rows(self) -> None:
        """Status rows pass domain_default=False: no glyph means no glyph."""
        assert resolve_entity_icon("scene", "on", domain_default=False) is None

    def test_domain_without_any_map_has_no_glyph(self) -> None:
        """A domain we know nothing about stays icon-less rather than wrong."""
        assert resolve_entity_icon("sun", "above_horizon") is None


class TestEntityWidgetPaintsStateIcons:
    """The Entity card derives the glyph itself (it used to paint none)."""

    def test_unlocked_lock_renders_the_open_padlock(self) -> None:
        fragment = _render_entity("lock.garage", "unlocked")
        assert _glyph("mdi:lock-open-variant") in fragment
        assert _glyph("mdi:lock") not in fragment

    def test_locked_lock_renders_the_closed_padlock(self) -> None:
        fragment = _render_entity("lock.front_door", "locked")
        assert _glyph("mdi:lock") in fragment
        assert _glyph("mdi:lock-open-variant") not in fragment

    @pytest.mark.parametrize(
        ("entity_id", "state", "icon"),
        [
            ("alarm_control_panel.home", "disarmed", "mdi:shield-off"),
            ("alarm_control_panel.home", "triggered", "mdi:bell-ring"),
            ("valve.irrigation", "closed", "mdi:valve-closed"),
            ("update.core", "on", "mdi:package-up"),
            ("person.ada", "not_home", "mdi:account-arrow-right"),
            ("weather.home", "rainy", "mdi:weather-rainy"),
            ("camera.front", "off", "mdi:video-off"),
            ("light.bedroom", "off", "mdi:lightbulb-off"),
            ("fan.ceiling", "on", "mdi:fan"),
        ],
    )
    def test_domain_glyph_is_painted(self, entity_id: str, state: str, icon: str) -> None:
        assert _glyph(icon) in _render_entity(entity_id, state)

    def test_explicit_icon_attribute_is_painted(self) -> None:
        fragment = _render_entity(
            "lock.garage", "unlocked", {"icon": "mdi:garage", "friendly_name": "Garage"}
        )
        assert _glyph("mdi:garage") in fragment
        assert _glyph("mdi:lock-open-variant") not in fragment

    def test_configured_off_icon_still_wins(self) -> None:
        """A user's on/off icon override outranks the derived glyph."""
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="lock.garage",
                options={"on_icon": "mdi:door-open", "off_icon": "mdi:door-closed"},
            )
        )
        entity = EntityState("lock.garage", "unlocked", {"friendly_name": "Garage"})
        fragment = widget.render_html(ctx_for(), WidgetState(entity=entity))
        assert _glyph("mdi:door-open") in fragment
        assert _glyph("mdi:lock-open-variant") not in fragment


class TestEntityTintFollowsState:
    """The glyph's colour carries the same verdict as its shape."""

    def test_disarmed_alarm_is_muted(self) -> None:
        """An unprotected house must not read as an active alarm."""
        assert "var(--muted)" in _render_entity("alarm_control_panel.home", "disarmed")

    def test_armed_alarm_keeps_the_accent(self) -> None:
        assert "var(--muted)" not in _render_entity("alarm_control_panel.home", "armed_away")


class TestStatusRowsResolveNewDomains:
    """The Status widget derives the same glyphs the Entity card does."""

    @pytest.mark.parametrize(
        ("entity_id", "state", "icon"),
        [
            ("alarm_control_panel.home", "disarmed", "mdi:shield-off"),
            ("alarm_control_panel.home", "triggered", "mdi:bell-ring"),
            ("valve.irrigation", "closed", "mdi:valve-closed"),
            ("valve.irrigation", "open", "mdi:valve-open"),
            ("update.core", "off", "mdi:package"),
            ("person.ada", "not_home", "mdi:account-arrow-right"),
            ("camera.front", "off", "mdi:video-off"),
            ("weather.home", "rainy", "mdi:weather-rainy"),
        ],
    )
    def test_row_icon(self, entity_id: str, state: str, icon: str) -> None:
        assert _entity_status_icon(EntityState(entity_id, state, {})) == icon


class TestMockDoesNotInjectIcons:
    """A real state object carries ``icon`` only when someone set it."""

    def test_no_icon_attribute_is_added(self) -> None:
        hass = MockHass()
        hass.states.set("lock.garage", "unlocked", {"friendly_name": "Garage"})
        state = hass.states.get("lock.garage")
        assert state is not None
        assert "icon" not in state.attributes

    def test_explicit_icon_is_kept(self) -> None:
        hass = MockHass()
        hass.states.set("lock.garage", "unlocked", {"icon": "mdi:garage"})
        state = hass.states.get("lock.garage")
        assert state is not None
        assert state.attributes["icon"] == "mdi:garage"


class TestSecuritySampleReadsLocksStateAware:
    """The sample's door list paints each lock with its own state glyph."""

    def test_unlocked_garage_keeps_its_open_padlock(self) -> None:
        """Locked doors keep the closed padlock; the open garage gets the open one."""
        hass = MockHass()
        create_security_states(hass)
        widget = StatusListWidget(
            WidgetConfig(
                widget_type="status_list",
                slot=0,
                options={
                    "title": "Doors",
                    "entities": [
                        ("lock.front_door", "Front Door"),
                        ("lock.back_door", "Back Door"),
                        ("lock.garage", "Garage"),
                    ],
                    "on_color": [255, 59, 48],
                    "off_color": [52, 199, 89],
                    "on_text": "OPEN",
                    "off_text": "LOCKED",
                },
            )
        )
        ctx = ctx_for(240, 110)
        state = WidgetState(
            entities={
                entity_id: _entity(hass, entity_id)
                for entity_id in ("lock.front_door", "lock.back_door", "lock.garage")
            }
        )

        rows = widget._resolve_rows(ctx, state)

        assert [row.icon for row in rows] == [
            "mdi:lock",
            "mdi:lock",
            "mdi:lock-open-variant",
        ]
        assert [row.state_text for row in rows] == ["LOCKED", "LOCKED", "OPEN"]


# ============================================================================
# State-specific icons: on_icon / off_icon (issue #15)
# ============================================================================

ON = "mdi:lightbulb-on"
# Not HA's own light-off glyph (mdi:lightbulb-off), so a fallback to the
# HA icon can never pass for the configured one.
OFF = "mdi:lightbulb-off-outline"
GENERIC = "mdi:star"

# Every Status layout carries the glyph: stack, strip, compact.
_STATUS_CELLS = [(240, 240), (228, 74), (74, 56)]


def _mdi_glyph(icon: str | None) -> str:
    """The HTML entity mdi_span emits for an icon."""
    assert icon
    return f"&#x{ord(get_mdi_char(icon)):X};"


def _light(state: str, **attrs: Any) -> EntityState:
    return EntityState(
        entity_id="light.lamp", state=state, attributes={"friendly_name": "Lamp", **attrs}
    )


def _render_on_off(
    cls: type[Widget], entity: EntityState | None, ctx: CellContext | None = None, **options
) -> str:
    widget = cls(
        WidgetConfig(
            widget_type=cls.WIDGET_TYPE,
            slot=0,
            entity_id="light.lamp",
            options=options,
        )
    )
    return widget.render_html(ctx or ctx_for(), WidgetState(entity=entity))


def test_icons_are_distinct() -> None:
    """Guard the fixtures: every glyph used here must be its own character."""
    ha_on = get_domain_state_icon("light", "on")
    ha_off = get_domain_state_icon("light", "off")
    assert ha_on
    assert ha_off
    glyphs = {_mdi_glyph(i) for i in (ON, OFF, GENERIC, ha_on, ha_off)}
    assert len(glyphs) == 5


@pytest.mark.parametrize("widget_type", ["status", "entity"])
def test_schema_exposes_icon_pickers(widget_type: str) -> None:
    options = {o["key"]: o for o in WIDGET_TYPE_SCHEMAS[widget_type]["options"]}
    assert options["on_icon"]["type"] == "icon"
    assert options["off_icon"]["type"] == "icon"
    # No default: an unset state icon must fall through to `icon`.
    assert "default" not in options["on_icon"]
    assert "default" not in options["off_icon"]


class TestStatusOnOffIcons:
    @pytest.mark.parametrize("size", _STATUS_CELLS)
    def test_on_state_uses_on_icon(self, size: tuple[int, int]) -> None:
        html = _render_on_off(StatusWidget, _light("on"), ctx_for(*size), on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(ON) in html
        assert _mdi_glyph(OFF) not in html

    @pytest.mark.parametrize("size", _STATUS_CELLS)
    def test_off_state_uses_off_icon(self, size: tuple[int, int]) -> None:
        html = _render_on_off(StatusWidget, _light("off"), ctx_for(*size), on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(OFF) in html
        assert _mdi_glyph(ON) not in html

    def test_icon_only_mode(self) -> None:
        html = _render_on_off(
            StatusWidget, _light("on"), on_icon=ON, off_icon=OFF, show_status_text=False
        )
        assert _mdi_glyph(ON) in html

    @pytest.mark.parametrize("state", ["open", "home", "up", "true"])
    def test_every_on_state_counts(self, state: str) -> None:
        html = _render_on_off(StatusWidget, _light(state), on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(ON) in html

    @pytest.mark.parametrize("state", ["unavailable", "unknown"])
    def test_unavailable_follows_the_off_verdict(self, state: str) -> None:
        """The widget already shows OFF in the off tint here; the glyph agrees."""
        html = _render_on_off(StatusWidget, _light(state), on_icon=ON, off_icon=OFF)
        assert ">OFF<" in html
        assert _mdi_glyph(OFF) in html

    def test_missing_entity_follows_the_off_verdict(self) -> None:
        html = _render_on_off(StatusWidget, None, on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(OFF) in html

    def test_state_icon_beats_generic_icon(self) -> None:
        html = _render_on_off(StatusWidget, _light("on"), icon=GENERIC, on_icon=ON)
        assert _mdi_glyph(ON) in html
        assert _mdi_glyph(GENERIC) not in html

    def test_unset_state_icon_falls_back_to_generic_icon(self) -> None:
        html = _render_on_off(StatusWidget, _light("off"), icon=GENERIC, on_icon=ON)
        assert _mdi_glyph(GENERIC) in html
        assert _mdi_glyph(ON) not in html

    def test_unset_state_icon_falls_back_to_ha_icon(self) -> None:
        html = _render_on_off(StatusWidget, _light("off"), on_icon=ON)
        assert _mdi_glyph(get_domain_state_icon("light", "off")) in html

    def test_cleared_picker_falls_back(self) -> None:
        """The icon picker stores "" when cleared — that is unset."""
        html = _render_on_off(StatusWidget, _light("on"), icon=GENERIC, on_icon="", off_icon="")
        assert _mdi_glyph(GENERIC) in html

    @pytest.mark.parametrize("state", ["on", "off", "unavailable"])
    @pytest.mark.parametrize("size", _STATUS_CELLS)
    @pytest.mark.parametrize("base", [{}, {"icon": GENERIC}])
    def test_existing_configs_render_identically(
        self, state: str, size: tuple[int, int], base: dict[str, Any]
    ) -> None:
        legacy = _render_on_off(StatusWidget, _light(state), ctx_for(*size), **base)
        unset = _render_on_off(
            StatusWidget, _light(state), ctx_for(*size), **base, on_icon=None, off_icon=""
        )
        assert legacy == unset


class TestEntityOnOffIcons:
    def test_on_state_uses_on_icon(self) -> None:
        html = _render_on_off(EntityWidget, _light("on"), on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(ON) in html
        assert _mdi_glyph(OFF) not in html

    @pytest.mark.parametrize("state", ["off", "closed", "away", "idle", "paused"])
    def test_muted_states_use_off_icon(self, state: str) -> None:
        """ "Off" is exactly the set that greys the icon."""
        html = _render_on_off(EntityWidget, _light(state), on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(OFF) in html
        assert _mdi_glyph(ON) not in html
        assert "var(--muted)" in html

    @pytest.mark.parametrize("state", ["playing", "heat", "42"])
    def test_other_live_states_use_on_icon(self, state: str) -> None:
        html = _render_on_off(EntityWidget, _light(state), on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(ON) in html

    @pytest.mark.parametrize("state", ["unavailable", "unknown"])
    def test_absent_states_are_neither_on_nor_off(self, state: str) -> None:
        html = _render_on_off(EntityWidget, _light(state), icon=GENERIC, on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(GENERIC) in html
        assert _mdi_glyph(ON) not in html
        assert _mdi_glyph(OFF) not in html

    def test_missing_entity_is_neither_on_nor_off(self) -> None:
        html = _render_on_off(EntityWidget, None, icon=GENERIC, on_icon=ON, off_icon=OFF)
        assert _mdi_glyph(GENERIC) in html
        assert _mdi_glyph(OFF) not in html

    def test_state_icon_beats_override(self) -> None:
        html = _render_on_off(EntityWidget, _light("off"), icon=GENERIC, off_icon=OFF)
        assert _mdi_glyph(OFF) in html
        assert _mdi_glyph(GENERIC) not in html

    def test_unset_state_icon_falls_back_to_override(self) -> None:
        html = _render_on_off(EntityWidget, _light("on"), icon=GENERIC, off_icon=OFF)
        assert _mdi_glyph(GENERIC) in html

    def test_unset_state_icon_falls_back_to_entity_icon(self) -> None:
        html = _render_on_off(EntityWidget, _light("on", icon="mdi:desk-lamp"), off_icon=OFF)
        assert _mdi_glyph("mdi:desk-lamp") in html

    def test_state_icon_shows_like_the_override_with_show_icon_off(self) -> None:
        """A configured glyph is explicit, exactly like ``icon``."""
        html = _render_on_off(EntityWidget, _light("on"), on_icon=ON, show_icon=False)
        assert _mdi_glyph(ON) in html

    @pytest.mark.parametrize("state", ["on", "off", "unavailable", "23.5"])
    @pytest.mark.parametrize("base", [{}, {"icon": GENERIC}, {"show_icon": False}])
    def test_existing_configs_render_identically(self, state: str, base: dict[str, Any]) -> None:
        entity = _light(state, icon="mdi:desk-lamp")
        legacy = _render_on_off(EntityWidget, entity, **base)
        unset = _render_on_off(EntityWidget, entity, **base, on_icon="", off_icon=None)
        assert legacy == unset


# ============================================================================
# Lock on/off state (locked = off, unlocked = on)
# ============================================================================

# A status list spends its height on rows, so the 74x56 cell drops the
# state text for every row (see ``_state_text`` callers) and cannot say it.
_LOCK_LIST_CELLS = [(240, 240), (228, 74)]


def _lock(state: str) -> EntityState:
    return EntityState(
        entity_id="lock.front_door",
        state=state,
        attributes={"friendly_name": "Front Door"},
    )


def _render_lock(widget: Widget, state: WidgetState, width: int = 240, height: int = 240) -> str:
    return widget.render_html(ctx_for(width, height), state)


def _tint(html: str) -> dict[str, Any]:
    """The colours a rendered cell asks for, for the tint assertion."""
    return {"success": "var(--success)" in html, "muted": "var(--muted)" in html}


class TestLockOnOffState:
    """A lock reads as off when it is locked, on when it is unlocked."""

    @pytest.mark.parametrize(
        ("state", "expected"),
        [("locked", False), ("unlocked", True), ("on", True), ("off", False), ("home", True)],
    )
    def test_on_states_match_home_assistant(self, state: str, expected: bool) -> None:
        """The shared table agrees with how Home Assistant reads each state."""
        entity = EntityState(entity_id="lock.front_door", state=state)
        assert _is_entity_on(entity) is expected

    def test_locked_is_not_an_on_state(self) -> None:
        """``locked`` is the resting state of a lock, so it is not in the table."""
        assert "locked" not in ON_STATES
        assert "unlocked" in ON_STATES

    @pytest.mark.parametrize(("width", "height"), _STATUS_CELLS)
    def test_status_widget_tells_a_locked_lock_from_an_unlocked_one(
        self, width: int, height: int
    ) -> None:
        """Every Status layout switches text and tint with the lock."""
        widget = StatusWidget(
            WidgetConfig(
                widget_type="status",
                slot=0,
                entity_id="lock.front_door",
                options={"on_text": "OPEN", "off_text": "SHUT"},
            )
        )

        shut = _render_lock(widget, WidgetState(entity=_lock("locked")), width, height)
        open_ = _render_lock(widget, WidgetState(entity=_lock("unlocked")), width, height)

        assert "SHUT" in shut
        assert "OPEN" not in shut
        assert "OPEN" in open_
        assert "SHUT" not in open_

    @pytest.mark.parametrize(("width", "height"), _LOCK_LIST_CELLS)
    def test_status_list_row_tells_a_locked_lock_from_an_unlocked_one(
        self, width: int, height: int
    ) -> None:
        """A lock in a status list gets its own row text, not always the on one."""
        widget = StatusListWidget(
            WidgetConfig(
                widget_type="status_list",
                slot=0,
                options={
                    "entities": [{"entity_id": "lock.front_door"}],
                    "on_text": "OPEN",
                    "off_text": "SHUT",
                },
            )
        )

        shut = _render_lock(
            widget, WidgetState(entities={"lock.front_door": _lock("locked")}), width, height
        )
        open_ = _render_lock(
            widget, WidgetState(entities={"lock.front_door": _lock("unlocked")}), width, height
        )

        assert "SHUT" in shut
        assert "OPEN" not in shut
        assert "OPEN" in open_
        assert "SHUT" not in open_

    def test_a_locked_lock_is_not_tinted_as_success(self) -> None:
        """The colour is the meaning here: a locked door must not read green."""
        widget = StatusWidget(
            WidgetConfig(
                widget_type="status",
                slot=0,
                entity_id="lock.front_door",
                options={"on_text": "OPEN", "off_text": "SHUT"},
            )
        )

        assert _tint(_render_lock(widget, WidgetState(entity=_lock("locked"))))["success"] is False
        assert _tint(_render_lock(widget, WidgetState(entity=_lock("unlocked"))))["success"] is True
