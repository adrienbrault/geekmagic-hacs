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


async def test_album_art_over_the_cap_is_refused(hass, fake_art, monkeypatch) -> None:
    """Art is streamed under the cap every other picture is held to."""
    monkeypatch.setattr(entity_images, "MAX_SOURCE_BYTES", 1024)
    fake_art(200, [b"x" * 600, b"x" * 600])

    with pytest.raises(PictureFetchError, match="larger than 1024 bytes") as exc_info:
        await async_fetch_media_art(hass, ART_URL)
    assert exc_info.value.__cause__ is None


async def test_album_art_under_the_cap_is_read(hass, fake_art, monkeypatch) -> None:
    """The cap costs a picture nothing when it fits."""
    monkeypatch.setattr(entity_images, "MAX_SOURCE_BYTES", 1024)
    fake_art(200, [b"x" * 600, b"x" * 200])

    assert await async_fetch_media_art(hass, ART_URL) == b"x" * 800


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


async def test_a_view_command_answers_when_the_integration_is_not_loaded(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """No bare ``hass.data[STORE_KEY]`` KeyError into the connection."""
    from custom_components.geekmagic.runtime import STORE_KEY
    from custom_components.geekmagic.websocket import async_register_websocket_commands

    async_register_websocket_commands(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "geekmagic/views/list"})
    msg = await client.receive_json()

    assert not msg["success"]
    assert msg["error"]["code"] == "integration_not_loaded"
    assert STORE_KEY not in hass.data


# ---------------------------------------------------------------------------
# websocket: layout/theme validation and assign_views deduplication/check
# ---------------------------------------------------------------------------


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


async def test_assign_views_tool_shows_new_view_deterministically(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Assigning a view and immediately showing it works without racing an options listener."""
    from unittest.mock import AsyncMock

    from custom_components.geekmagic.ai.tools.displays import AssignViewsTool
    from custom_components.geekmagic.runtime import STORE_KEY, get_coordinator

    entry = await setup_integration(hass, aioclient_mock, theme=3, options={"screens": []})
    store: GeekMagicStore = hass.data[STORE_KEY]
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


# ---------------------------------------------------------------------------
# Issue #375: custom request_refresh_debouncer (0.2s cooldown, immediate=True)
# ---------------------------------------------------------------------------


async def test_next_screen_debouncer_fires_immediately_and_coalesces(
    hass: HomeAssistant,
) -> None:
    """Presses >= 0.2s apart render immediately; rapid presses coalesce (issue #375)."""
    from unittest.mock import AsyncMock, MagicMock

    from custom_components.geekmagic.coordinator import GeekMagicCoordinator

    device = MagicMock()
    device.host = "10.0.0.1"
    options = {
        "refresh_interval": 60,
        "screens": [
            {"name": "S1", "layout": LAYOUT_GRID_2X2, "widgets": []},
            {"name": "S2", "layout": LAYOUT_GRID_2X2, "widgets": []},
            {"name": "S3", "layout": LAYOUT_GRID_2X2, "widgets": []},
        ],
    }
    coordinator = GeekMagicCoordinator(hass, device, options)
    refreshes: list[int] = []

    async def fake_update() -> dict[str, Any]:
        refreshes.append(coordinator.current_screen)
        return {"success": True}

    coordinator._async_update_data = AsyncMock(side_effect=fake_update)  # type: ignore[method-assign]

    try:
        # (a) First press fires immediately, second press 0.5s later also fires
        # immediately (no 10s default DataUpdateCoordinator cooldown!).
        await coordinator.async_next_screen()
        assert refreshes == [1]

        await asyncio.sleep(0.5)
        await coordinator.async_next_screen()
        assert refreshes == [1, 2]

        # (b) Rapid presses within 0.05s coalesce into one trailing refresh
        # after the 0.2s cooldown.
        await asyncio.sleep(0.05)
        await coordinator.async_next_screen()  # screen 0
        await asyncio.sleep(0.05)
        await coordinator.async_next_screen()  # screen 1
        assert refreshes == [1, 2]

        await asyncio.sleep(0.3)
        await hass.async_block_till_done()
        assert refreshes == [1, 2, 1]
    finally:
        await coordinator.async_shutdown()


async def test_next_screen_during_in_flight_render_and_upload_is_not_dropped(
    hass: HomeAssistant,
) -> None:
    """Presses landing mid-render or mid-upload must not wait for the next scheduled tick."""
    from unittest.mock import AsyncMock, MagicMock

    from custom_components.geekmagic.coordinator import GeekMagicCoordinator

    device = MagicMock()
    device.host = "10.0.0.1"
    device.is_builtin_theme = MagicMock(return_value=False)
    device.get_brightness = AsyncMock(return_value=50)
    device.get_state = AsyncMock(return_value=None)
    device.capabilities.supports_send_all_views = False

    options = {
        "refresh_interval": 60,
        "screens": [
            {"name": "S0", "layout": LAYOUT_GRID_2X2, "widgets": []},
            {"name": "S1", "layout": LAYOUT_GRID_2X2, "widgets": []},
            {"name": "S2", "layout": LAYOUT_GRID_2X2, "widgets": []},
        ],
    }
    coordinator = GeekMagicCoordinator(hass, device, options)

    pushed: list[bytes] = []
    render_started = asyncio.Event()
    allow_render = asyncio.Event()
    upload_started = asyncio.Event()
    allow_upload = asyncio.Event()

    async def fake_gather(screen: int) -> None:
        if screen == 1 and not render_started.is_set():
            render_started.set()
            await allow_render.wait()

    def fake_render(screen: int | None = None, _entity_count: int = 0):
        tag = f"screen-{screen}".encode()
        return tag, tag, "dashboard.jpg"

    async def fake_push(payload: bytes, *_args: Any, **_kwargs: Any) -> bool:
        pushed.append(payload)
        if payload == b"screen-2" and not upload_started.is_set():
            upload_started.set()
            await allow_upload.wait()
        return True

    coordinator._async_gather_inputs = AsyncMock(side_effect=fake_gather)  # type: ignore[method-assign]
    coordinator._render_display = MagicMock(side_effect=fake_render)  # type: ignore[method-assign]
    coordinator._async_push_frame = AsyncMock(side_effect=fake_push)  # type: ignore[method-assign]

    try:
        # Press 1 -> screen 1 starts rendering (holds Debouncer._execute_lock).
        task1 = hass.async_create_task(coordinator.async_next_screen())
        await asyncio.wait_for(render_started.wait(), timeout=2.0)

        # Press 2 lands WHILE screen 1 is still rendering (Debouncer aborts!).
        await coordinator.async_next_screen()  # screen 2
        allow_render.set()

        # Screen 1's superseded upload is skipped; screen 2 starts uploading.
        await asyncio.wait_for(upload_started.wait(), timeout=2.0)
        assert pushed == [b"screen-2"]

        # Press 3 lands WHILE screen 2 is uploading (Debouncer still locked!).
        await coordinator.async_next_screen()  # screen 0
        allow_upload.set()

        await asyncio.wait_for(task1, timeout=2.0)
        assert pushed == [b"screen-2", b"screen-0"]
    finally:
        await coordinator.async_shutdown()


async def test_notify_service_validates_schema(hass: HomeAssistant) -> None:
    """geekmagic.notify is registered in services.py with a Voluptuous schema."""
    import voluptuous as vol

    from custom_components.geekmagic.const import DOMAIN
    from custom_components.geekmagic.services import async_register_services

    async_register_services(hass)

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "notify", {"message": "No device"}, blocking=True)

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "notify",
            {"device_id": "dev1", "message": "Bad duration", "duration": -5},
            blocking=True,
        )
