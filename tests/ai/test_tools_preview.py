"""``geekmagic__eval_template``: a template's output, as text."""

from __future__ import annotations

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.geekmagic.store import GeekMagicStore

from .conftest import Agent, call, html_view


async def test_eval_template_shows_the_data(api: Agent, store: GeekMagicStore) -> None:
    result = await call(
        api,
        "geekmagic__eval_template",
        template="{{ name }}={{ state }}{{ unit }} {% for d in forecast('weather.home') %}"
        "{{ d.condition }}/{{ d.templow }}{% endfor %}",
        entity_id="sensor.temp",
        forecasts={"weather.home": [{"condition": "rainy", "temperature": 9, "templow": 2}]},
    )
    assert result["output"] == "Room=21.5°C rainy/2"
    assert "problems" not in result

    stand_in = await call(
        api, "geekmagic__eval_template", template="{{ states('sensor.temp') }}",
        states={"sensor.temp": {"state": "-3"}},
    )  # fmt: skip
    assert stand_in["output"] == "-3"

    picture = "<img src='data:image/png;base64,iVBORw0KGgo='>" + "x" * 5000
    capped = await call(api, "geekmagic__eval_template", template=picture)
    assert capped["output"].startswith("<img src='data:…'>")
    assert capped["output"].endswith(" more characters)")

    broken = await call(api, "geekmagic__eval_template", template="{{ 1 / 0 }}")
    assert broken["problems"] == ["template error: ZeroDivisionError: division by zero"]
    unknown = await call(api, "geekmagic__eval_template", template="{{ as_timestamp(now) }}")
    assert "as_timestamp" in unknown["problems"][0]
    syntax = await call(api, "geekmagic__eval_template", template="{{ oops")
    assert syntax["problems"][0].startswith("template syntax error")


async def test_eval_template_runs_in_a_views_cell(api: Agent, store: GeekMagicStore) -> None:
    """With view and slot: that cell's size, its template and its entity."""
    view_id = await html_view(store, "{{ name }} {{ state }}")
    result = await call(api, "geekmagic__eval_template", view=view_id, slot=0)
    assert result["output"] == "Room 21.5"
    width, height = (int(n) for n in result["cell"].split("x"))
    assert width < 130 and height < 130  # a quadrant, not the whole screen
    other = await call(api, "geekmagic__eval_template", view=view_id, slot=0, template="{{ unit }}")
    assert other["output"] == "°C"
    with pytest.raises(HomeAssistantError, match="that slot has no html template"):
        await call(api, "geekmagic__eval_template", view=view_id, slot=1)
    with pytest.raises(HomeAssistantError, match="slot: which slot of V to run in, 0 to 3"):
        await call(api, "geekmagic__eval_template", view=view_id)
    with pytest.raises(HomeAssistantError, match="slot: give view too"):
        await call(api, "geekmagic__eval_template", template="x", slot=0)
    with pytest.raises(HomeAssistantError, match="template: give one, or view and slot"):
        await call(api, "geekmagic__eval_template")
