"""Trying unsaved changes and stand-in values, without saving."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.geekmagic.store import GeekMagicStore

from .conftest import Agent, call, html_view, requires_engine


async def test_render_view_tries_changes_without_saving(api: Agent, store: GeekMagicStore) -> None:
    view_id = await html_view(store)
    before = json.dumps(store.views[view_id])
    result = await call(
        api,
        "geekmagic__render_view",
        view=view_id,
        theme="night",
        set_widgets=[{"slot": 2, "type": "gauge", "entity_id": "sensor.humidity"}],
        edit_widgets=[{"slot": 0, "html_edits": [{"old": "t-hero", "new": "t-value"}]}],
        clear_slots=[1],
        states={"sensor.humidity": "unavailable"},
    )
    assert json.dumps(store.views[view_id]) == before
    assert result["theme"] == "night"
    # No label or text widget renders a Home Assistant template: no caveat
    assert result["draft"] == (
        "not saved: theme night; slot 1 cleared; slot 2 set; slot 0 edited; "
        "stand-in states for sensor.humidity"
    )
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems[1] == ["empty"]
    assert problems[2] == ["sensor.humidity is unavailable"]

    saved = await call(api, "geekmagic__render_view", view=view_id)
    assert "draft" not in saved
    labelled = await call(
        api,
        "geekmagic__render_view",
        view=view_id,
        edit_widgets=[{"slot": 1, "label": "{{ states('sensor.temp') }}"}],
        states={"sensor.temp": "1"},
    )
    assert labelled["draft"].endswith(
        "(Home Assistant templates in labels and text widgets read the real states)"
    )

    with pytest.raises(HomeAssistantError, match=r"Not rendered:\n- set_widgets\[0\]\.type"):
        await call(api, "geekmagic__render_view", view=view_id, set_widgets=[{"slot": 0}])
    with pytest.raises(HomeAssistantError, match=r"states\.sensor\.temp: a state is a string"):
        await call(api, "geekmagic__render_view", view=view_id, states={"sensor.temp": [1]})


@requires_engine
async def test_stand_in_states_reach_the_render(api: Agent, store: GeekMagicStore) -> None:
    """A worst case tried on the saved view, not on a scratch copy."""
    hero = (
        "<div class='cell'><div style='font-size: 50px; white-space: nowrap'>"
        "{{ state }}</div></div>"
    )
    view_id = await html_view(store, hero)
    fits = await call(api, "geekmagic__render_view", view=view_id)
    assert "problems" not in fits["slots"][0]
    # "-12.5 °C" only shrinks to fit; this doesn't fit even at the minimum
    long = await call(
        api,
        "geekmagic__render_view",
        view=view_id,
        states={"sensor.temp": "-12.5 °C, feels like -19 °C"},
    )
    (cut,) = long["slots"][0]["problems"]
    assert (
        cut == 'text doesn\'t fit even at 10px and is cut with "…": "-12.5 °C, feels like -19 °C"'
    )


async def test_unavailable_stand_ins_drop_readings(hass: HomeAssistant, api: Agent) -> None:
    """As in Home Assistant: an unavailable weather has no temperature left."""
    hass.states.async_set("weather.home", "sunny", {"temperature": 21, "friendly_name": "Home"})
    template = "{{ state_attr('weather.home', 'temperature') }}|{{ name }}|{{ state }}"
    down = await call(
        api, "geekmagic__eval_template", template=template, entity_id="weather.home",
        states={"weather.home": "unavailable"},
    )  # fmt: skip
    assert down["output"] == "None|Home|unavailable"
    removed = await call(
        api, "geekmagic__eval_template", template=template, entity_id="weather.home",
        states={"weather.home": {"attributes": {"temperature": None}}},
    )  # fmt: skip
    assert removed["output"] == "None|Home|sunny"


async def test_stand_in_histories(api: Agent, store: GeekMagicStore) -> None:
    """Charts and history() can be tried on a short, flat or missing history."""
    template = (
        "{% set h = history('sensor.temp') %}{{ h | length }}/{{ h.hours }}/{{ h.min }}/{{ h.max }}"
    )
    full = await call(
        api, "geekmagic__eval_template", template=template,
        histories={"sensor.temp": [3, 1, 2]},
    )  # fmt: skip
    assert full["output"] == "3/24.0/1.0/3.0"
    short = await call(
        api, "geekmagic__eval_template", template=template,
        histories={"sensor.temp": {"values": [5, 6], "hours": 7}},
    )  # fmt: skip
    assert short["output"] == "2/7.0/5.0/6.0"
    none = await call(
        api, "geekmagic__eval_template", template=template, histories={"sensor.temp": []}
    )
    assert none["output"] == "0/0.0/None/None"

    view_id = await html_view(store, template)
    draft = await call(
        api, "geekmagic__render_view", view=view_id, histories={"sensor.temp": [1, 2]}
    )
    assert draft["draft"] == "not saved: stand-in history for sensor.temp"
    with pytest.raises(HomeAssistantError, match=r"histories\.sensor\.temp\.hours: above 0"):
        await call(
            api, "geekmagic__render_view", view=view_id,
            histories={"sensor.temp": {"values": [1], "hours": 48}},
        )  # fmt: skip
    with pytest.raises(HomeAssistantError, match=r"histories\.sensor\.temp: histories: expected"):
        await call(api, "geekmagic__render_view", view=view_id, histories={"sensor.temp": ["a"]})


async def test_drafts_show_entities_that_only_stand_in(api: Agent, store: GeekMagicStore) -> None:
    """A stand-in state is enough to try a widget: its entity needn't exist yet."""
    view_id = await html_view(store)
    draft = await call(
        api, "geekmagic__render_view", view=view_id,
        set_widgets=[{"slot": 1, "type": "gauge", "entity_id": "sensor.not_yet"}],
        states={"sensor.not_yet": "42"},
    )  # fmt: skip
    assert draft["draft"].startswith("not saved:")
    with pytest.raises(HomeAssistantError, match=r"sensor\.not_yet does not exist"):
        await call(
            api, "geekmagic__set_widget", view=view_id, slot=1, type="gauge",
            entity_id="sensor.not_yet",
        )  # fmt: skip


def test_unavailable_stand_ins_hide_every_kind_of_picture() -> None:
    """Cameras, players, image entities and Image widget sources naming an entity."""
    from homeassistant.core import State

    from custom_components.geekmagic.ai.render import _drop_unavailable_pictures

    inputs = SimpleNamespace(
        camera_images={"camera.door": b"jpg"},
        media_images={"media_player.tv": b"art"},
        entity_images={"image.doorbell": object(), "image.garden": object()},
        source_images={"camera.door": object(), "https://example.com/a.png": object()},
    )
    stand_ins = {
        eid: State(eid, "unavailable")
        for eid in ("camera.door", "media_player.tv", "image.doorbell")
    }
    _drop_unavailable_pictures(inputs, stand_ins.get)  # ty: ignore[invalid-argument-type]
    assert inputs.camera_images == {}
    assert inputs.media_images == {}
    assert list(inputs.entity_images) == ["image.garden"]
    assert list(inputs.source_images) == ["https://example.com/a.png"]
