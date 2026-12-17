"""Font resolution, validation and rendering for shared theme settings."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from homeassistant.components import websocket_api

from custom_components.geekmagic import htmldoc
from custom_components.geekmagic.runtime import STORE_KEY
from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.typography import (
    FONT_OPTIONS,
    default_font_settings,
    font_stack,
    resolve_theme_font,
    validate_font_settings,
)
from custom_components.geekmagic.view import build_layout
from custom_components.geekmagic.websocket import ws_get_config, ws_set_font_settings
from custom_components.geekmagic.widgets._textfit import metrics_for
from custom_components.geekmagic.widgets.theme import THEMES


def test_default_settings_preserve_original_themes() -> None:
    """Existing installations retain their theme's original typography."""
    for theme in THEMES.values():
        assert resolve_theme_font(theme, default_font_settings()) is theme
        assert resolve_theme_font(theme, None) is theme


def test_theme_override_precedes_global_and_can_restore_theme_default() -> None:
    settings = {"global": "mono", "themes": {"retro": "serif", "night": "theme"}}
    original = THEMES["retro"]
    assert resolve_theme_font(original, settings).font_stack == font_stack("serif")
    assert original is THEMES["retro"]
    assert resolve_theme_font(THEMES["night"], settings) is THEMES["night"]
    assert resolve_theme_font(THEMES["watchos"], settings).font_stack == font_stack("mono")
    assert build_layout({"theme": "retro"}, font_settings=settings).theme.font_stack == font_stack(
        "serif"
    )


@pytest.mark.parametrize(
    "settings",
    [
        None,
        {},
        {"global": "unknown", "themes": {}},
        {"global": "nunito", "themes": {"missing": "mono"}},
        {"global": "nunito", "themes": {"retro": "invalid"}},
        {"global": "nunito", "themes": []},
        {"global": "nunito", "themes": {}, "css": "body {}"},
    ],
)
def test_invalid_settings_are_rejected(settings) -> None:
    with pytest.raises((TypeError, ValueError), match=r"Expected|Unknown"):
        validate_font_settings(settings)
    assert resolve_theme_font(THEMES["retro"], settings) is THEMES["retro"]


@pytest.mark.parametrize("font", FONT_OPTIONS)
def test_font_used_for_measurement_matches_rendered_stack(font: str) -> None:
    theme = resolve_theme_font(THEMES["watchos"], {"global": font, "themes": {}})
    assert metrics_for(theme).family == font
    assert FONT_OPTIONS[font] in htmldoc.build_cell_document("Text", theme)
    assert theme.rounded_font == (font == "nunito")


async def test_settings_persist_and_validate(hass) -> None:
    store = GeekMagicStore(hass)
    await store.async_load()
    assert store.font_settings == default_font_settings()
    settings = {"global": "mono", "themes": {"retro": "serif"}}
    assert await store.async_set_font_settings(settings)
    assert not await store.async_set_font_settings(settings)
    with pytest.raises(ValueError, match="Unknown global font"):
        await store.async_set_font_settings({"global": "bad", "themes": {}})
    restored = GeekMagicStore(hass)
    await restored.async_load()
    assert restored.font_settings == settings
    assert restored.font_settings is not settings


async def test_font_settings_websocket(hass, hass_ws_client, monkeypatch) -> None:
    store = GeekMagicStore(hass)
    await store.async_load()
    hass.data[STORE_KEY] = store
    websocket_api.async_register_command(hass, ws_get_config)
    websocket_api.async_register_command(hass, ws_set_font_settings)
    coordinator = AsyncMock()
    monkeypatch.setattr(
        "custom_components.geekmagic.websocket.iter_coordinators", lambda _hass: [coordinator]
    )
    client = await hass_ws_client(hass)
    await client.send_json(
        {"id": 1, "type": "geekmagic/fonts/set", "settings": {"global": "bad", "themes": {}}}
    )
    invalid = await client.receive_json()
    assert not invalid["success"]
    assert invalid["error"]["code"] == "invalid_format"
    coordinator.async_reload_views.assert_not_awaited()

    settings = {"global": "mono", "themes": {"retro": "serif"}}
    await client.send_json({"id": 2, "type": "geekmagic/fonts/set", "settings": settings})
    assert (await client.receive_json())["result"]["settings"] == settings
    coordinator.async_reload_views.assert_awaited_once_with(preserve_display_mode=True)
    await client.send_json({"id": 3, "type": "geekmagic/config"})
    config = (await client.receive_json())["result"]
    assert config["font_settings"] == settings
    assert config["fonts"] == FONT_OPTIONS
