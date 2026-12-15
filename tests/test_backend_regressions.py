"""Regressions for the backend's lifecycle, caps and validation edges.

One test per fix, each aimed at the failure it prevents rather than at the
code shape: a raw HTTP fallback that can hang a refresh, album art buffered
without a cap, custom slots that overlap or outlive their layout, an
override that previews differently from what it saves, a duplicate that
shares a widget's options, and a store that answers a KeyError.
"""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
import pytest
from homeassistant.core import HomeAssistant

from custom_components.geekmagic import entity_images, transport
from custom_components.geekmagic.const import (
    CONF_LAYOUT,
    CONF_WIDGETS,
    DOMAIN,
    LAYOUT_CUSTOM,
    LAYOUT_GRID_2X2,
    THEME_WATCHOS,
)
from custom_components.geekmagic.entity_images import PictureFetchError, async_fetch_media_art
from custom_components.geekmagic.layouts.custom import validate_custom_slots
from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.transport import DeviceTransport
from custom_components.geekmagic.view import apply_view_overrides
from custom_components.geekmagic.widgets import WIDGET_TYPE_SCHEMAS, entity_in_options

from .test_ha_integration import setup_integration

ART_URL = "https://art.example.com/cover.png"


# ---------------------------------------------------------------------------
# transport.raw_http_get: a device that accepts and never answers
# ---------------------------------------------------------------------------


class _HangingWriter:
    """A socket writer whose ``drain`` never completes."""

    def __init__(self) -> None:
        self.closed = False

    def write(self, _data: bytes) -> None:
        """Accept the request, as a real writer does."""

    async def drain(self) -> None:
        await asyncio.sleep(3600)

    def close(self) -> None:
        self.closed = True

    async def wait_closed(self) -> None:  # pragma: no cover - never reached
        await asyncio.sleep(3600)


class _HangingReader:
    """A socket reader that never returns (never reached here)."""

    async def read(self) -> bytes:  # pragma: no cover - never reached
        await asyncio.sleep(3600)
        return b""


@pytest.mark.asyncio
async def test_raw_http_get_gives_up_on_a_silent_device(monkeypatch) -> None:
    """The fallback has no aiohttp timeout of its own, so it needs one."""
    writer = _HangingWriter()

    async def open_connection(_host: str, _port: int, local_addr: Any = None) -> Any:
        return _HangingReader(), writer

    monkeypatch.setattr(asyncio, "open_connection", open_connection)
    monkeypatch.setattr(transport, "TIMEOUT", aiohttp.ClientTimeout(total=0.05))

    with pytest.raises(TimeoutError):
        await DeviceTransport("http://10.0.0.1").raw_http_get("/app.json")

    # The socket is closed on the way out, not left open until GC.
    assert writer.closed


# ---------------------------------------------------------------------------
# entity_images.async_fetch_media_art: the picture byte cap
# ---------------------------------------------------------------------------


class _FakeContent:
    """An aiohttp payload that yields the chunks a test asks for."""

    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks

    async def iter_chunked(self, _size: int):  # pragma: no cover - generator
        for chunk in self._chunks:
            yield chunk


class _FakeResponse:
    def __init__(self, status: int, chunks: list[bytes]) -> None:
        self.status = status
        self.content = _FakeContent(chunks)


class _FakeGet:
    def __init__(self, response: _FakeResponse) -> None:
        self._response = response

    async def __aenter__(self) -> _FakeResponse:
        return self._response

    async def __aexit__(self, *_exc: object) -> bool:
        return False


class _FakeSession:
    def __init__(self, response: _FakeResponse) -> None:
        self._response = response

    def get(self, _url: str, timeout: Any = None) -> _FakeGet:
        return _FakeGet(self._response)


@pytest.fixture
def fake_art(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch):
    """Serve one album-art response through HA's managed session."""

    def serve(status: int, chunks: list[bytes]) -> None:
        monkeypatch.setattr(
            entity_images,
            "async_get_clientsession",
            lambda _hass: _FakeSession(_FakeResponse(status, chunks)),
        )

    return serve


@pytest.mark.asyncio
async def test_album_art_over_the_cap_is_refused(hass, fake_art, monkeypatch) -> None:
    """Art is streamed under the cap every other picture is held to."""
    monkeypatch.setattr(entity_images, "MAX_SOURCE_BYTES", 1024)
    fake_art(200, [b"x" * 600, b"x" * 600])

    with pytest.raises(PictureFetchError, match="larger than 1024 bytes") as exc_info:
        await async_fetch_media_art(hass, ART_URL)
    assert exc_info.value.__cause__ is None


@pytest.mark.asyncio
async def test_album_art_under_the_cap_is_read(hass, fake_art, monkeypatch) -> None:
    """The cap costs a picture nothing when it fits."""
    monkeypatch.setattr(entity_images, "MAX_SOURCE_BYTES", 1024)
    fake_art(200, [b"x" * 600, b"x" * 200])

    assert await async_fetch_media_art(hass, ART_URL) == b"x" * 800


@pytest.mark.asyncio
async def test_album_art_http_error_names_the_status(hass, fake_art) -> None:
    fake_art(404, [])

    with pytest.raises(PictureFetchError, match="HTTP 404"):
        await async_fetch_media_art(hass, ART_URL)


# ---------------------------------------------------------------------------
# custom_slots: overlap, and rects that outlive the custom layout
# ---------------------------------------------------------------------------


def test_overlapping_slots_are_refused() -> None:
    """Two cells over the same pixels draw one widget twice over the other."""
    errors: list[str] = []
    assert validate_custom_slots([[0.0, 0.0, 0.5, 1.0], [0.25, 0.0, 0.5, 1.0]], "", errors) is None
    assert any("overlap" in error for error in errors), errors


def test_slots_that_only_touch_are_allowed() -> None:
    """A shared edge is not shared area: the default 2x2 must stay valid."""
    errors: list[str] = []
    rects = [[0.0, 0.0, 0.5, 1.0], [0.5, 0.0, 0.5, 1.0]]
    assert validate_custom_slots(rects, "", errors) == rects
    assert errors == []


def test_diagonally_disjoint_slots_are_allowed() -> None:
    """Rects separated on both axes have negative shared_w and shared_h."""
    errors: list[str] = []
    rects = [[0.0, 0.0, 0.25, 0.25], [0.75, 0.75, 0.25, 0.25]]
    assert validate_custom_slots(rects, "", errors) == rects
    assert errors == []


def test_a_rect_past_the_canvas_is_refused() -> None:
    """Validation says what is accepted, so nothing is stored out of bounds."""
    errors: list[str] = []
    assert validate_custom_slots([[0.9, 0.0, 0.5, 1.0]], "", errors) is None
    assert any("past 1.0" in error for error in errors), errors


# ---------------------------------------------------------------------------
# store: duplicating a view shares nothing with the original
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_duplicate_view_copies_its_widgets(hass: HomeAssistant) -> None:
    """A shallow copy would leave both views editing one options dict."""
    store = GeekMagicStore(hass)
    original = await store.async_create_view(
        name="Original",
        layout=LAYOUT_CUSTOM,
        widgets=[{"type": "text", "slot": 0, "options": {"text": "before"}}],
        custom_slots=[[0.0, 0.0, 1.0, 1.0]],
    )
    copy_id = await store.async_duplicate_view(original, "Copy")
    assert copy_id is not None

    stored_copy = store.get_view(copy_id)
    assert stored_copy is not None
    stored_copy["widgets"][0]["options"]["text"] = "after"
    stored_copy["custom_slots"][0][2] = 0.25

    stored_original = store.get_view(original)
    assert stored_original is not None
    assert stored_original["widgets"][0]["options"]["text"] == "before"
    assert stored_original["custom_slots"][0][2] == 1.0


@pytest.mark.asyncio
async def test_a_preset_view_never_keeps_custom_slots(hass: HomeAssistant) -> None:
    """Rects mean something to the custom layout alone."""
    store = GeekMagicStore(hass)
    view_id = await store.async_create_view(
        name="Preset",
        layout=LAYOUT_GRID_2X2,
        custom_slots=[[0.0, 0.0, 0.5, 1.0]],
    )
    preset = store.get_view(view_id)
    assert preset is not None
    assert "custom_slots" not in preset

    custom = await store.async_create_view(
        name="Custom", layout=LAYOUT_CUSTOM, custom_slots=[[0.0, 0.0, 0.5, 1.0]]
    )
    kept = store.get_view(custom)
    assert kept is not None
    assert kept["custom_slots"] == [[0.0, 0.0, 0.5, 1.0]]

    # Back to a preset: the rects go, so a round trip cannot resurrect them.
    await store.async_update_view(custom, layout=LAYOUT_GRID_2X2)
    dropped = store.get_view(custom)
    assert dropped is not None
    assert "custom_slots" not in dropped


@pytest.mark.asyncio
async def test_new_views_default_to_the_watchos_theme(hass: HomeAssistant) -> None:
    """The panel, the AI tools and the store must agree on the default."""
    store = GeekMagicStore(hass)
    view_id = await store.async_create_view(name="Default")
    view = store.get_view(view_id)
    assert view is not None
    assert view["theme"] == THEME_WATCHOS


# ---------------------------------------------------------------------------
# view.apply_view_overrides: an override previews as it is saved
# ---------------------------------------------------------------------------


def test_an_override_is_stripped_like_the_saved_one() -> None:
    """``services.normalize_slot_overrides`` strips; the preview must too."""
    view = {
        CONF_LAYOUT: LAYOUT_GRID_2X2,
        CONF_WIDGETS: [{"type": "html", "slot": 0, "options": {"html": "<b>x</b>"}}],
    }
    overridden = apply_view_overrides(
        view, {"0": {"entity_id": "  sensor.temp  ", "label": "  Room "}}
    )
    widget = overridden[CONF_WIDGETS][0]
    assert widget["entity_id"] == "sensor.temp"
    assert widget["options"]["entity_id"] == "sensor.temp"
    assert widget["label"] == "Room"


@pytest.mark.parametrize(
    "widget_type", sorted(t for t in WIDGET_TYPE_SCHEMAS if entity_in_options(t))
)
def test_an_override_lands_where_the_schema_keeps_the_entity(widget_type: str) -> None:
    """Which widgets read ``options.entity_id`` is the schema's answer."""
    view = {
        CONF_LAYOUT: LAYOUT_GRID_2X2,
        CONF_WIDGETS: [{"type": widget_type, "slot": 0, "options": {}}],
    }
    widget = apply_view_overrides(view, {"0": {"entity_id": "sensor.temp"}})[CONF_WIDGETS][0]
    assert widget["entity_id"] == "sensor.temp"
    assert widget["options"]["entity_id"] == "sensor.temp"


def test_an_override_does_not_invent_an_option_a_widget_has_not() -> None:
    """A widget with no Entity option keeps its entity at the top level."""
    without_option = next(t for t in sorted(WIDGET_TYPE_SCHEMAS) if not entity_in_options(t))
    view = {
        CONF_LAYOUT: LAYOUT_GRID_2X2,
        CONF_WIDGETS: [{"type": without_option, "slot": 0, "options": {}}],
    }
    widget = apply_view_overrides(view, {"0": {"entity_id": "sensor.temp"}})[CONF_WIDGETS][0]
    assert widget["entity_id"] == "sensor.temp"
    assert widget["options"] == {}


# ---------------------------------------------------------------------------
# websocket: custom_slots are validated, and dropped off the custom layout
# ---------------------------------------------------------------------------


class _Panel:
    """The few view calls these tests make."""

    def __init__(self, client: Any) -> None:
        self.client = client

    async def call(self, **message: Any) -> dict:
        await self.client.send_json_auto_id(message)
        msg = await self.client.receive_json()
        assert msg["success"], msg
        return msg["result"]

    async def error(self, **message: Any) -> dict:
        await self.client.send_json_auto_id(message)
        msg = await self.client.receive_json()
        assert not msg["success"], msg
        return msg["error"]


@pytest.fixture
async def panel(hass: HomeAssistant, aioclient_mock, hass_ws_client) -> _Panel:
    await setup_integration(hass, aioclient_mock, theme=3, options={"screens": []})
    return _Panel(await hass_ws_client(hass))


TWO_RECTS = [[0.0, 0.0, 0.5, 1.0], [0.5, 0.0, 0.5, 1.0]]
OVERLAPPING = [[0.0, 0.0, 0.6, 1.0], [0.5, 0.0, 0.5, 1.0]]


@pytest.mark.asyncio
async def test_create_stores_the_custom_slots_it_was_given(panel: _Panel) -> None:
    view = (
        await panel.call(
            type="geekmagic/views/create",
            name="Custom",
            layout=LAYOUT_CUSTOM,
            custom_slots=TWO_RECTS,
            widgets=[],
        )
    )["view"]
    assert view["custom_slots"] == TWO_RECTS


@pytest.mark.asyncio
async def test_create_refuses_overlapping_custom_slots(panel: _Panel) -> None:
    error = await panel.error(
        type="geekmagic/views/create",
        name="Custom",
        layout=LAYOUT_CUSTOM,
        custom_slots=OVERLAPPING,
        widgets=[],
    )
    assert error["code"] == "invalid_format"
    assert "overlap" in error["message"]


@pytest.mark.asyncio
async def test_create_drops_custom_slots_on_a_preset_layout(panel: _Panel) -> None:
    view = (
        await panel.call(
            type="geekmagic/views/create",
            name="Preset",
            layout=LAYOUT_GRID_2X2,
            custom_slots=TWO_RECTS,
            widgets=[],
        )
    )["view"]
    assert "custom_slots" not in view


@pytest.mark.asyncio
async def test_update_drops_custom_slots_when_the_layout_changes(panel: _Panel) -> None:
    view_id = (
        await panel.call(
            type="geekmagic/views/create",
            name="Custom",
            layout=LAYOUT_CUSTOM,
            custom_slots=TWO_RECTS,
            widgets=[],
        )
    )["view_id"]

    view = (
        await panel.call(type="geekmagic/views/update", view_id=view_id, layout=LAYOUT_GRID_2X2)
    )["view"]
    assert "custom_slots" not in view

    # A preset layout takes no rects, valid or not: nothing to validate.
    view = (
        await panel.call(type="geekmagic/views/update", view_id=view_id, custom_slots=OVERLAPPING)
    )["view"]
    assert "custom_slots" not in view


@pytest.mark.asyncio
async def test_update_refuses_overlapping_custom_slots(panel: _Panel) -> None:
    view_id = (
        await panel.call(
            type="geekmagic/views/create",
            name="Custom",
            layout=LAYOUT_CUSTOM,
            custom_slots=TWO_RECTS,
            widgets=[],
        )
    )["view_id"]

    error = await panel.error(
        type="geekmagic/views/update", view_id=view_id, custom_slots=OVERLAPPING
    )
    assert error["code"] == "invalid_format"
    assert "overlap" in error["message"]


@pytest.mark.asyncio
async def test_a_view_command_answers_when_the_integration_is_not_loaded(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """No bare ``hass.data[DOMAIN]["store"]`` KeyError into the connection."""
    from custom_components.geekmagic.websocket import async_register_websocket_commands

    async_register_websocket_commands(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "geekmagic/views/list"})
    msg = await client.receive_json()

    assert not msg["success"]
    assert msg["error"]["code"] == "integration_not_loaded"
    assert DOMAIN not in hass.data or "store" not in hass.data[DOMAIN]


# ---------------------------------------------------------------------------
# websocket: layout/theme validation and assign_views deduplication/check
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_and_update_reject_invalid_layout_and_theme(panel: _Panel) -> None:
    """Unknown layout or theme ids fail with ``invalid_format`` on create and update."""
    bad_layout = await panel.error(
        type="geekmagic/views/create",
        name="Bad Layout",
        layout="not_a_layout",
        theme=THEME_WATCHOS,
        widgets=[],
    )
    assert bad_layout["code"] == "invalid_format"
    assert "layout:" in bad_layout["message"]

    bad_theme = await panel.error(
        type="geekmagic/views/create",
        name="Bad Theme",
        layout=LAYOUT_GRID_2X2,
        theme="not_a_theme",
        widgets=[],
    )
    assert bad_theme["code"] == "invalid_format"
    assert "theme:" in bad_theme["message"]

    view_id = (
        await panel.call(
            type="geekmagic/views/create",
            name="Valid",
            layout=LAYOUT_GRID_2X2,
            theme=THEME_WATCHOS,
            widgets=[],
        )
    )["view_id"]

    upd_layout = await panel.error(
        type="geekmagic/views/update", view_id=view_id, layout="not_a_layout"
    )
    assert upd_layout["code"] == "invalid_format"
    assert "layout:" in upd_layout["message"]

    upd_theme = await panel.error(
        type="geekmagic/views/update", view_id=view_id, theme="not_a_theme"
    )
    assert upd_theme["code"] == "invalid_format"
    assert "theme:" in upd_theme["message"]


@pytest.mark.asyncio
async def test_assign_views_deduplicates_and_rejects_unknown_ids(
    hass: HomeAssistant, aioclient_mock, hass_ws_client
) -> None:
    """``assign_views`` preserves order while deduplicating and refuses unknown view ids."""
    entry = await setup_integration(hass, aioclient_mock, theme=3, options={"screens": []})
    panel = _Panel(await hass_ws_client(hass))
    one = (await panel.call(type="geekmagic/views/create", name="One", widgets=[]))["view_id"]
    two = (await panel.call(type="geekmagic/views/create", name="Two", widgets=[]))["view_id"]

    await panel.call(
        type="geekmagic/devices/assign_views",
        entry_id=entry.entry_id,
        view_ids=[two, one, two, one],
    )
    assert entry.options["assigned_views"] == [two, one]

    err = await panel.error(
        type="geekmagic/devices/assign_views",
        entry_id=entry.entry_id,
        view_ids=[one, "view_does_not_exist"],
    )
    assert err["code"] == "not_found"
    assert "view_does_not_exist" in err["message"]
    # Failed assignment leaves the display's views unchanged.
    assert entry.options["assigned_views"] == [two, one]


# ---------------------------------------------------------------------------
# AI AssignViewsTool: deterministic show without asyncio.sleep(0)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_assign_views_tool_shows_new_view_deterministically(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Assigning a view and immediately showing it works without racing an options listener."""
    from unittest.mock import AsyncMock

    from custom_components.geekmagic.ai.tools.displays import AssignViewsTool
    from custom_components.geekmagic.runtime import get_coordinator

    entry = await setup_integration(hass, aioclient_mock, theme=3, options={"screens": []})
    store: GeekMagicStore = hass.data[DOMAIN]["store"]
    first = await store.async_create_view(name="First")
    second = await store.async_create_view(name="Second")
    coordinator = get_coordinator(hass, entry.entry_id)
    assert coordinator is not None
    # Avoid actual network refresh during show_view; we care about deterministic state transition.
    coordinator.async_refresh_display = AsyncMock()  # type: ignore[method-assign]

    result = await AssignViewsTool()._async_run(
        hass, {"display": entry.entry_id, "views": [first, second], "show": second}
    )

    assert result["current_view_id"] == second
    assert coordinator.current_view_id == second
    assert entry.options["assigned_views"] == [first, second]


# ---------------------------------------------------------------------------
# render_pipeline.async_render_view: shared by WS preview and AI render
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_render_pipeline_shared_by_ws_preview_and_ai_render(
    hass: HomeAssistant, aioclient_mock, hass_ws_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both WS preview and AI render delegate to ``render_pipeline.async_render_view``."""
    import base64

    from custom_components.geekmagic import render_pipeline
    from custom_components.geekmagic.ai import render as ai_render
    from custom_components.geekmagic.websocket import ws_preview_render

    await setup_integration(hass, aioclient_mock, theme=3, options={"screens": []})
    calls: list[dict[str, Any]] = []
    real_render = render_pipeline.async_render_view

    async def spy_render_view(*args: Any, **kwargs: Any) -> render_pipeline.RenderedView:
        calls.append(kwargs)
        return await real_render(*args, **kwargs)

    monkeypatch.setattr("custom_components.geekmagic.websocket.async_render_view", spy_render_view)
    monkeypatch.setattr("custom_components.geekmagic.ai.render.async_render_view", spy_render_view)

    view = {
        "layout": LAYOUT_GRID_2X2,
        "theme": THEME_WATCHOS,
        "widgets": [{"type": "text", "slot": 0, "options": {"text": "Hello"}}],
    }

    assert ws_preview_render is not None
    panel = _Panel(await hass_ws_client(hass))
    ws_result = await panel.call(type="geekmagic/preview/render", view_config=view)
    ai_result = await ai_render.async_render(hass, view)

    assert len(calls) == 2
    assert base64.b64decode(ws_result["image"]) == ai_result.png
