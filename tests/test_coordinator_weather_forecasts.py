"""Tests for the weather forecast pre-fetch on the coordinator.

weather.get_forecasts is an action, and HA 2026.11+ lists every action call
in its action history. Calling it on every render tick (every ~10s) flooded
that history (issue #224), so forecasts are cached per entity, in one cache
shared by every display and the panel preview.
"""

import asyncio
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.components import websocket_api
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import ServiceCall, SupportsResponse

from custom_components.geekmagic.const import (
    CONF_LAYOUT,
    CONF_REFRESH_INTERVAL,
    CONF_SCREEN_CYCLE_INTERVAL,
    CONF_SCREENS,
    CONF_WIDGETS,
    LAYOUT_FULLSCREEN,
    WEATHER_FORECAST_RETRY,
    WEATHER_FORECAST_TTL,
)
from custom_components.geekmagic.coordinator import GeekMagicCoordinator
from custom_components.geekmagic.websocket import ws_preview_render

WEATHER_ENTITY = "weather.home"
FORECAST = [{"datetime": "2026-11-14T12:00:00+00:00", "temperature": 12, "templow": 4}]


class FakeClock:
    """Stand-in for time.monotonic that tests advance by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    """Patch the coordinator's monotonic clock."""
    fake = FakeClock()
    with patch("custom_components.geekmagic.coordinator.time.monotonic", fake):
        yield fake


@pytest.fixture
def forecast_service(hass):
    """Register a fake weather.get_forecasts that records its calls."""
    calls: list[ServiceCall] = []
    behaviour = {"fail": False}

    async def handler(call: ServiceCall):
        calls.append(call)
        await asyncio.sleep(0)  # a real weather entity answers asynchronously
        if behaviour["fail"]:
            raise RuntimeError("forecast type not supported")
        return {WEATHER_ENTITY: {"forecast": FORECAST}}

    hass.services.async_register(
        "weather", "get_forecasts", handler, supports_response=SupportsResponse.ONLY
    )
    return calls, behaviour


def _coordinator(hass, **widget_options: bool) -> GeekMagicCoordinator:
    options = {
        CONF_REFRESH_INTERVAL: 10,
        CONF_SCREEN_CYCLE_INTERVAL: 0,
        CONF_SCREENS: [
            {
                "name": "Weather",
                CONF_LAYOUT: LAYOUT_FULLSCREEN,
                CONF_WIDGETS: [
                    {
                        "type": "weather",
                        "slot": 0,
                        "entity_id": WEATHER_ENTITY,
                        "options": widget_options,
                    },
                ],
            }
        ],
    }
    return GeekMagicCoordinator(hass, MagicMock(), options)


async def test_forecast_cached_between_renders(hass, clock, forecast_service):
    """Back-to-back renders make one action call and keep serving the forecast."""
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    coord = _coordinator(hass)

    await coord._async_gather_inputs(0)
    clock.now += 10  # next render tick
    await coord._async_gather_inputs(0)

    assert len(calls) == 1
    assert coord._inputs.weather_forecasts[WEATHER_ENTITY] == FORECAST


async def test_forecast_refetched_after_ttl(hass, clock, forecast_service):
    """Once the TTL elapses the forecast is fetched again."""
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    coord = _coordinator(hass)

    await coord._async_gather_inputs(0)
    clock.now += WEATHER_FORECAST_TTL
    await coord._async_gather_inputs(0)

    assert len(calls) == 2


async def test_failed_fetch_backs_off_and_keeps_last_forecast(hass, clock, forecast_service):
    """A failing action is not retried every tick, and the good forecast stays."""
    calls, behaviour = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    coord = _coordinator(hass)

    await coord._async_gather_inputs(0)
    clock.now += WEATHER_FORECAST_TTL
    behaviour["fail"] = True
    await coord._async_gather_inputs(0)  # fails
    clock.now += 10
    await coord._async_gather_inputs(0)  # within retry window: skipped

    assert len(calls) == 2
    assert coord._inputs.weather_forecasts[WEATHER_ENTITY] == FORECAST

    clock.now += WEATHER_FORECAST_RETRY
    behaviour["fail"] = False
    await coord._async_gather_inputs(0)
    assert len(calls) == 3


async def test_no_fetch_when_forecast_and_high_low_hidden(hass, clock, forecast_service):
    """A weather widget that reads no forecast never calls the action."""
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    coord = _coordinator(hass, show_forecast=False, show_high_low=False)

    await coord._async_gather_inputs(0)

    assert calls == []


async def test_high_low_alone_fetches_the_forecast(hass, clock, forecast_service):
    """Today's high/low come from the forecast, strip or not.

    A weather entity has no high/low attribute: gating the fetch on Show
    Forecast left a "today" cell (forecast off, high/low on) without the
    pair it was configured to show.
    """
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    coord = _coordinator(hass, show_forecast=False)

    await coord._async_gather_inputs(0)

    assert len(calls) == 1
    assert coord._inputs.weather_forecasts[WEATHER_ENTITY] == FORECAST


@pytest.mark.parametrize("initial_state", [None, STATE_UNAVAILABLE])
async def test_missing_entity_fetched_once_it_appears(hass, clock, forecast_service, initial_state):
    """No call while the entity is missing/unavailable; fetch as soon as it loads."""
    calls, _ = forecast_service
    if initial_state is not None:
        hass.states.async_set(WEATHER_ENTITY, initial_state)
    coord = _coordinator(hass)

    await coord._async_gather_inputs(0)
    assert calls == []

    hass.states.async_set(WEATHER_ENTITY, "sunny")
    clock.now += 10
    await coord._async_gather_inputs(0)
    assert len(calls) == 1


async def test_options_update_bypasses_cache(hass, clock, forecast_service):
    """A config change fetches the forecast again on the next render."""
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    coord = _coordinator(hass)

    await coord._async_gather_inputs(0)
    coord.update_options(coord.options)
    await coord._async_gather_inputs(0)

    assert len(calls) == 2


async def test_devices_share_one_fetch(hass, clock, forecast_service):
    """Two displays showing the same weather entity make one action call."""
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    first, second = _coordinator(hass), _coordinator(hass)

    await first._async_gather_inputs(0)
    await second._async_gather_inputs(0)

    assert len(calls) == 1
    assert second._inputs.weather_forecasts[WEATHER_ENTITY] == FORECAST


async def test_concurrent_requests_share_the_fetch(hass, clock, forecast_service):
    """Callers arriving while the forecast is fetched wait for it, not skip it."""
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    first, second = _coordinator(hass), _coordinator(hass)

    await asyncio.gather(first._async_gather_inputs(0), second._async_gather_inputs(0))

    assert len(calls) == 1
    assert first._inputs.weather_forecasts[WEATHER_ENTITY] == FORECAST
    assert second._inputs.weather_forecasts[WEATHER_ENTITY] == FORECAST


async def test_preview_reuses_the_cached_forecast(hass, hass_ws_client, forecast_service):
    """Editing a view re-renders its preview; that must not call the action each time."""
    calls, _ = forecast_service
    hass.states.async_set(WEATHER_ENTITY, "sunny")
    websocket_api.async_register_command(hass, ws_preview_render)
    client = await hass_ws_client(hass)
    view = {
        "layout": LAYOUT_FULLSCREEN,
        "widgets": [{"type": "weather", "slot": 0, "entity_id": WEATHER_ENTITY}],
    }

    for msg_id in (1, 2, 3):
        await client.send_json(
            {"id": msg_id, "type": "geekmagic/preview/render", "view_config": view}
        )
        assert (await client.receive_json())["success"]

    assert len(calls) == 1
