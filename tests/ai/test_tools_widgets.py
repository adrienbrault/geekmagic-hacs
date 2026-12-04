"""Setting, editing and clearing widgets: what gets stored."""

from __future__ import annotations

from custom_components.geekmagic.store import GeekMagicStore

from .conftest import SHAPES, TEMPLATE, Agent, call, html_view


async def test_build_a_view(api: Agent, store: GeekMagicStore) -> None:
    created = await call(api, "geekmagic__create_view", name="Desk", layout="split_vertical")
    view_id = created["view_id"]
    assert created["theme"] == "watchos"  # the panel's default for new views
    assert [s["problems"] for s in created["slots"]] == [["empty"], ["empty"]]

    result = await call(
        api,
        "geekmagic__set_widget",
        view="desk",  # by name, case-insensitive
        slot=0,
        type="gauge",
        entity_id="sensor.temp",
        color="#FF8800",
        options={"style": "ring", "max": 40, "color_thresholds": SHAPES["thresholds"]},
    )
    await call(api, "geekmagic__set_widget", view=view_id, slot=1, type="clock")

    # Stored exactly as the panel stores it
    view = store.get_view(view_id)
    assert view is not None
    assert view["widgets"] == [
        {
            "type": "gauge",
            "slot": 0,
            "entity_id": "sensor.temp",
            "color": [255, 136, 0],
            "options": {"style": "ring", "max": 40, "color_thresholds": SHAPES["thresholds"]},
        },
        {"type": "clock", "slot": 1},
    ]
    assert "problems" not in result["slots"][0]
    assert result["slots"][0]["color"] == [255, 136, 0]
    assert result["slots"][0]["size"].count("x") == 1
    assert "options" not in result["slots"][0]  # the agent sent them: never echoed

    # Replace, then clear
    await call(api, "geekmagic__set_widget", view=view_id, slot=0, type="text", label="Hi")
    assert view["widgets"][0] == {"type": "text", "slot": 0, "label": "Hi"}
    cleared = await call(api, "geekmagic__clear_widget", view=view_id, slot=0)
    assert view["widgets"] == [{"type": "clock", "slot": 1}]
    assert cleared["slots"][0]["problems"] == ["empty"]


async def test_edit_widget_patches(api: Agent, store: GeekMagicStore) -> None:
    view_id = await html_view(store)
    await call(
        api,
        "geekmagic__edit_widget",
        view=view_id,
        slot=0,
        options={"animate": True},
        html_edits=[
            {"old": "t-hero", "new": "t-value"},
            {"old": "{{ unit }}", "new": " {{ unit }}"},
        ],
    )
    widget = store.views[view_id]["widgets"][0]
    assert widget["options"] == {
        "html": TEMPLATE.replace("t-hero", "t-value").replace("{{ unit }}", " {{ unit }}"),
        "entity_id": "sensor.temp",
        "animate": True,
    }

    # null removes an option, "" a label; options it doesn't touch stay as stored
    await call(api, "geekmagic__edit_widget", view=view_id, slot=0, options={"animate": None})
    assert "animate" not in store.views[view_id]["widgets"][0]["options"]
    await call(api, "geekmagic__edit_widget", view=view_id, slot=1, label="")
    assert store.views[view_id]["widgets"][1] == {
        "type": "clock",
        "slot": 1,
        "options": {"legacy": 1},
    }
