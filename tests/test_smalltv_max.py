"""Tests for SmallTV-Max firmware profile, non-square rendering, and coordinator flow."""

from __future__ import annotations

from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest
from PIL import Image

from custom_components.geekmagic.const import (
    CONF_DISPLAY_ROTATION,
    CONF_ENABLE_ANIMATIONS,
    LAYOUT_GRID_2X2,
    LAYOUT_HERO,
    LAYOUT_SPLIT_H,
    MODEL_MAX,
)
from custom_components.geekmagic.coordinator import GeekMagicCoordinator
from custom_components.geekmagic.device import GeekMagicDevice, RenderedDashboardRequest
from custom_components.geekmagic.profiles import (
    MAX_BUILTIN_MODES,
    MAX_CUSTOM_THEME,
    MaxDeviceConfig,
    SmallTvMaxProfile,
    detect_firmware_profile,
)
from custom_components.geekmagic.renderer import Renderer
from custom_components.geekmagic.transport import DeviceTransport
from custom_components.geekmagic.view import build_layout


def _make_response(status: int = 200, json_data: dict | None = None, text: str = "") -> MagicMock:
    resp = MagicMock()
    resp.status = status
    if status >= 400:
        resp.raise_for_status = MagicMock(
            side_effect=aiohttp.ClientResponseError(
                request_info=MagicMock(),
                history=(),
                status=status,
                message=f"HTTP {status}",
            )
        )
    else:
        resp.raise_for_status = MagicMock()
    raw = text.encode() if text else b"{}"
    resp.read = AsyncMock(return_value=raw)
    resp.text = AsyncMock(return_value=text)
    if json_data is not None:
        resp.json = AsyncMock(return_value=json_data)
    else:
        resp.json = AsyncMock(side_effect=ValueError("not json"))
    resp.__aenter__ = AsyncMock(return_value=resp)
    resp.__aexit__ = AsyncMock(return_value=False)
    return resp


class TestSmallTvMaxDetection:
    """Tests for detecting SmallTV-Max via /api/system."""

    @pytest.mark.asyncio
    async def test_detects_smalltv_max_from_api_system(self):
        """Detection falls through /v.json 404 and reads /api/system metadata."""
        system_payload = {
            "api_version": 1,
            "width": 480,
            "height": 272,
            "rotation": 0,
            "frame_format": "jpeg",
            "frame_max_bytes": 262144,
            "model": "GeekMagic® SmallTV-Max",
            "fw_version": "V26.05.63",
            "nvs_total": 756,
            "nvs_free": 595,
        }
        session = MagicMock()

        def fake_get(url: str, **kwargs):
            if url.endswith("/v.json"):
                return _make_response(status=404)
            if url.endswith("/api/system"):
                return _make_response(status=200, json_data=system_payload)
            return _make_response(status=404)

        session.get = MagicMock(side_effect=fake_get)
        transport = DeviceTransport("10.0.0.50", session=session)

        profile = await detect_firmware_profile(transport)

        assert isinstance(profile, SmallTvMaxProfile)
        cap = profile.capabilities
        assert cap.profile_id == MODEL_MAX
        assert cap.display_name == "GeekMagic® SmallTV-Max"
        assert cap.firmware_version == "V26.05.63"
        assert cap.width == 480
        assert cap.height == 272
        assert cap.max_image_bytes == 262144
        assert cap.supports_rendered_dashboard is True
        assert cap.supports_reboot is True
        assert cap.supports_animations is False
        assert cap.writes_to_flash is False
        assert cap.respects_manual_screen_switch is True
        assert cap.display_mechanism == "frame_api"

    @pytest.mark.asyncio
    async def test_connection_test_auto_detects_max_on_space_404(self):
        """test_connection() handles 404 on /space.json by detecting SmallTV-Max."""
        system_payload = {
            "api_version": 1,
            "width": 480,
            "height": 272,
            "frame_max_bytes": 262144,
            "model": "GeekMagic® SmallTV-Max",
            "fw_version": "V26.05.63",
            "nvs_total": 756,
            "nvs_free": 595,
        }
        session = MagicMock()

        def fake_get(url: str, **kwargs):
            if url.endswith("/api/system"):
                return _make_response(status=200, json_data=system_payload)
            return _make_response(status=404)

        session.get = MagicMock(side_effect=fake_get)
        device = GeekMagicDevice("10.0.0.50", session=session)

        result = await device.test_connection()

        assert result.success is True
        assert device.model == MODEL_MAX
        assert device.capabilities.width == 480
        assert device.capabilities.height == 272

    @pytest.mark.asyncio
    async def test_connection_test_auto_detects_max_on_spa_html_200(self):
        """test_connection() handles 200 OK HTML (SPA fallback) on /space.json."""
        system_payload = {
            "api_version": 1,
            "width": 480,
            "height": 272,
            "frame_max_bytes": 262144,
            "model": "GeekMagic® SmallTV-Max",
            "fw_version": "V26.05.63",
            "nvs_total": 756,
            "nvs_free": 595,
        }
        session = MagicMock()

        def fake_get(url: str, **kwargs):
            if url.endswith("/api/system"):
                return _make_response(status=200, json_data=system_payload)
            return _make_response(status=200, text="<!doctype html><html></html>")

        session.get = MagicMock(side_effect=fake_get)
        device = GeekMagicDevice("10.0.0.50", session=session)

        result = await device.test_connection()

        assert result.success is True
        assert device.model == MODEL_MAX


class TestSmallTvMaxProfile:
    """Tests for SmallTvMaxProfile HTTP API operations."""

    @pytest.mark.asyncio
    async def test_get_state_maps_frame_and_builtin_screens(self):
        session = MagicMock()
        session.get = MagicMock(
            side_effect=[
                _make_response(
                    200,
                    {"screen": "frame", "brightness": 75, "has_frame": True},
                ),
                _make_response(
                    200,
                    {"screen": "pixel_clock", "brightness": 80, "has_frame": False},
                ),
                _make_response(
                    200,
                    {"screen": "future_stock_screen", "brightness": 50, "has_frame": False},
                ),
            ]
        )
        device = GeekMagicDevice("10.0.0.50", session=session, model=MODEL_MAX)

        st_frame = await device.get_state()
        assert st_frame.theme == MAX_CUSTOM_THEME
        assert device.is_custom_theme(st_frame.theme)
        assert st_frame.brightness == 75
        assert st_frame.current_image == "frame"

        st_clock = await device.get_state()
        assert st_clock.theme == MAX_BUILTIN_MODES["Pixel Clock"]
        assert device.is_builtin_theme(st_clock.theme)
        assert st_clock.brightness == 80
        assert st_clock.current_image is None

        st_unknown = await device.get_state()
        assert st_unknown.theme == -1
        assert device.is_builtin_theme(st_unknown.theme)

    @pytest.mark.asyncio
    async def test_display_rendered_dashboard_pushes_frame_without_switching_screen(self):
        session = MagicMock()
        session.post = MagicMock(return_value=_make_response(200, {"ok": True, "sequence": 1}))
        device = GeekMagicDevice("10.0.0.50", session=session, model=MODEL_MAX)

        jpeg = b"\xff\xd8\xff\xe0test\xff\xd9"
        await device.display_rendered_dashboard(
            RenderedDashboardRequest(image_data=jpeg, filename="dashboard.jpg")
        )

        assert session.post.call_count == 1
        url = session.post.call_args.args[0]
        kwargs = session.post.call_args.kwargs
        assert url == "http://10.0.0.50/api/frame"
        assert kwargs["data"] == jpeg
        assert kwargs["headers"]["Content-Type"] == "image/jpeg"

    @pytest.mark.asyncio
    async def test_upload_auto_enables_ha_screen_on_409_and_retries_ui_busy(self, monkeypatch):
        monkeypatch.setattr("asyncio.sleep", AsyncMock())
        session = MagicMock()
        session.post = MagicMock(
            side_effect=[
                _make_response(409, {"ok": False, "error": "screen_disabled"}),
                _make_response(200, {"ok": True, "enabled": True}),
                _make_response(503, {"ok": False, "error": "ui_busy"}),
                _make_response(200, {"ok": True, "sequence": 1}),
            ]
        )
        device = GeekMagicDevice("10.0.0.50", session=session, model=MODEL_MAX)

        await device.upload(b"\xff\xd8test\xff\xd9", "dashboard.jpg")

        urls = [call.args[0] for call in session.post.call_args_list]
        assert urls == [
            "http://10.0.0.50/api/frame",
            "http://10.0.0.50/api/ha",
            "http://10.0.0.50/api/frame",
            "http://10.0.0.50/api/frame",
        ]
        assert session.post.call_args_list[1].kwargs["json"] == {"enabled": True}

    @pytest.mark.asyncio
    async def test_set_brightness_uses_dedicated_endpoint(self):
        session = MagicMock()
        session.post = MagicMock(return_value=_make_response(200, {"ok": 1}))
        device = GeekMagicDevice("10.0.0.50", session=session, model=MODEL_MAX)

        await device.set_brightness(140)  # clamped to 100

        url = session.post.call_args.args[0]
        kwargs = session.post.call_args.kwargs
        assert url == "http://10.0.0.50/api/display/brightness"
        assert kwargs["data"] == {"brightness": "100", "commit": "1"}

    @pytest.mark.asyncio
    async def test_set_theme_custom_switches_to_frame_and_handles_409(self, monkeypatch):
        monkeypatch.setattr("asyncio.sleep", AsyncMock())
        session = MagicMock()
        session.post = MagicMock(
            side_effect=[
                _make_response(409, {"ok": False, "error": "screen_disabled"}),
                _make_response(200, {"ok": True, "enabled": True}),
                _make_response(200, {"ok": 1}),
            ]
        )
        device = GeekMagicDevice("10.0.0.50", session=session, model=MODEL_MAX)

        await device.set_theme_custom()

        urls = [call.args[0] for call in session.post.call_args_list]
        assert urls == [
            "http://10.0.0.50/api/screen/switch",
            "http://10.0.0.50/api/ha",
            "http://10.0.0.50/api/screen/switch",
        ]
        assert session.post.call_args_list[0].kwargs["data"] == {"screen": "frame"}

    @pytest.mark.asyncio
    async def test_reboot_uses_post_api_system_reboot_and_accepts_disconnect(self):
        session = MagicMock()
        session.post = MagicMock(side_effect=aiohttp.ServerDisconnectedError())
        device = GeekMagicDevice("10.0.0.50", session=session, model=MODEL_MAX)

        await device.reboot()

        assert session.post.call_args.args[0] == "http://10.0.0.50/api/system/reboot"


class TestNonSquareRendering:
    """Tests for 480x272 Renderer and Layout geometry."""

    def test_renderer_outputs_480x272_baseline_jpeg(self):
        renderer = Renderer(480, 272)
        img, _ = renderer.create_canvas()
        assert img.size == (960, 544)

        jpeg_bytes = renderer.to_jpeg(img, quality=92, max_size=262144)
        assert len(jpeg_bytes) <= 262144

        decoded = Image.open(BytesIO(jpeg_bytes))
        assert decoded.format == "JPEG"
        assert decoded.size == (480, 272)
        assert not decoded.info.get("progressive")

    @pytest.mark.parametrize("layout_type", [LAYOUT_GRID_2X2, LAYOUT_SPLIT_H, LAYOUT_HERO])
    def test_layouts_scale_slots_to_480x272(self, layout_type: str):
        layout = build_layout({"layout": layout_type, "widgets": []}, width=480, height=272)
        assert layout.width == 480
        assert layout.height == 272
        assert layout.slots
        max_x2 = max(slot.rect[2] for slot in layout.slots)
        max_y2 = max(slot.rect[3] for slot in layout.slots)
        assert max_x2 > 400
        assert max_y2 > 220
        for x1, y1, x2, y2 in (slot.rect for slot in layout.slots):
            assert 0 <= x1 < x2 <= 480
            assert 0 <= y1 < y2 <= 272


class TestCoordinatorSmallTvMax:
    """Tests for coordinator behavior with SmallTV-Max."""

    def test_coordinator_uses_profile_dimensions_and_guards_rotation(self, hass):
        device = GeekMagicDevice("10.0.0.50", model=MODEL_MAX)
        coordinator = GeekMagicCoordinator(
            hass=hass,
            device=device,
            options={
                CONF_DISPLAY_ROTATION: 90,
                CONF_ENABLE_ANIMATIONS: True,
            },
        )
        assert coordinator.renderer.width == 480
        assert coordinator.renderer.height == 272
        assert coordinator._supports_animations is False
        assert coordinator._max_image_bytes == 262144
        assert coordinator._respects_manual_screen_switch is True
        assert coordinator._layouts[0].width == 480
        assert coordinator._layouts[0].height == 272

    @pytest.mark.asyncio
    async def test_manual_knob_switch_pauses_and_resumes_ha_pushes(self, hass):
        """Turning the knob away from HA Screen pauses pushes; turning back resumes."""
        device = GeekMagicDevice("10.0.0.50", model=MODEL_MAX)
        device.get_brightness = AsyncMock(return_value=80)
        device.get_space = AsyncMock(return_value=MagicMock(total=756, free=595))
        device.set_theme_custom = AsyncMock()
        device.display_rendered_dashboard = AsyncMock()
        device.profile.get_max_config = AsyncMock(return_value=MaxDeviceConfig())

        coordinator = GeekMagicCoordinator(
            hass=hass,
            device=device,
            options={},
        )
        coordinator._custom_display_requested = False
        coordinator._render_display = MagicMock(
            return_value=(b"\xff\xd8\xff\xd9", b"png", "dashboard.jpg")
        )

        # 1. Device is on Pixel Clock (user turned knob away) -> sync to builtin, skip push
        device.get_state = AsyncMock(
            return_value=MagicMock(
                theme=MAX_BUILTIN_MODES["Pixel Clock"], brightness=80, current_image=None
            )
        )
        result = await coordinator._async_update_data()
        assert result["builtin_mode"] is True
        assert coordinator.display_mode == "builtin"
        assert coordinator.builtin_theme == MAX_BUILTIN_MODES["Pixel Clock"]
        device.display_rendered_dashboard.assert_not_called()
        device.set_theme_custom.assert_not_called()

        # 2. User turns knob back to HA Screen ("frame") -> resumes custom mode and pushes
        device.get_state = AsyncMock(
            return_value=MagicMock(theme=MAX_CUSTOM_THEME, brightness=80, current_image="frame")
        )
        result = await coordinator._async_update_data()
        assert result["success"] is True
        assert coordinator.display_mode == "custom"
        device.display_rendered_dashboard.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_max_config_endpoints_and_diagnostics(self):
        """SmallTvMaxProfile reads/writes startup screen, auto-sleep, OTA auto, buzzer."""
        session = MagicMock()
        session.get = MagicMock(
            side_effect=[
                _make_response(
                    200,
                    {
                        "screen": "frame",
                        "brightness": 80,
                        "asleep": True,
                        "has_frame": True,
                        "psram_free": 4096000,
                        "receive_ms": 20.0,
                        "decode_ms": 95.5,
                        "commit_ms": 0.5,
                    },
                ),
                _make_response(200, {"startup_screen": "frame"}),
                _make_response(200, {"auto_sleep": True, "brightness": 80}),
                _make_response(200, {"ok": True, "ota_auto": False}),
                _make_response(200, {"ok": 1, "profile": 2}),
                _make_response(
                    200,
                    {
                        "ok": 1,
                        "profiles": [
                            {"id": 0, "name": "Soft Click"},
                            {"id": 2, "name": "Long Click"},
                        ],
                    },
                ),
                # For set_auto_sleep readback
                _make_response(
                    200,
                    {
                        "brightness": 80,
                        "auto_sleep": True,
                        "sleep_start": "23:00",
                        "sleep_end": "07:00",
                        "sleep_brightness": 10,
                    },
                ),
                # For set_buzzer_profile
                _make_response(200, {"ok": 1, "name": "Long Click"}),
            ]
        )
        session.post = MagicMock(return_value=_make_response(200, {"ok": 1}))
        device = GeekMagicDevice("10.0.0.50", session=session, model=MODEL_MAX)
        assert isinstance(device.profile, SmallTvMaxProfile)

        state = await device.get_state()
        assert state.asleep is True
        assert state.psram_free == 4096000
        assert state.frame_total_ms == 116.0

        cfg = await device.profile.get_max_config()
        assert cfg.startup_screen == "frame"
        assert cfg.auto_sleep is True
        assert cfg.ota_auto is False
        assert cfg.buzzer_profile == 2
        assert cfg.buzzer_presets == {"Soft Click": 0, "Long Click": 2}

        await device.profile.set_startup_screen("pixel_clock")
        assert session.post.call_args_list[0].args[0] == "http://10.0.0.50/api/system/startup"
        assert session.post.call_args_list[0].kwargs["data"] == {"screen": "pixel_clock"}

        await device.profile.set_auto_sleep(False)
        assert session.post.call_args_list[1].args[0] == "http://10.0.0.50/api/display"
        assert session.post.call_args_list[1].kwargs["data"]["auto_sleep"] == "false"
        assert session.post.call_args_list[1].kwargs["data"]["sleep_start"] == "23:00"

        await device.profile.set_ota_auto(True)
        assert session.post.call_args_list[2].args[0] == "http://10.0.0.50/api/system/config"
        assert session.post.call_args_list[2].kwargs["data"] == {"ota_auto": "1"}

        await device.profile.set_buzzer_profile(2)
        assert (
            session.get.call_args_list[-1].args[0]
            == "http://10.0.0.50/api/buzzer/set?profile=2&preview=1&persist=1"
        )

    @pytest.mark.asyncio
    async def test_instant_updates_track_active_view_entities_on_ram_device(self, hass):
        """In-memory frame devices subscribe to active view entities and debounce refreshes."""
        device = GeekMagicDevice("10.0.0.50", model=MODEL_MAX)
        coordinator = GeekMagicCoordinator(
            hass=hass,
            device=device,
            options={
                "screens": [
                    {
                        "name": "Live",
                        "layout": LAYOUT_GRID_2X2,
                        "widgets": [
                            {"type": "entity", "slot": 0, "entity_id": "sensor.solar_power"},
                            {"type": "clock", "slot": 1},
                        ],
                    }
                ]
            },
        )
        assert coordinator._writes_to_flash is False
        assert coordinator._tracked_entities == frozenset({"sensor.solar_power"})
        assert coordinator._state_unsub is not None

        coordinator.async_request_refresh = AsyncMock()
        hass.states.async_set("sensor.solar_power", "2450")
        await hass.async_block_till_done()
        assert coordinator._instant_refresh_cancel is not None

        # Cleanup unsubscribes cleanly
        coordinator.async_cleanup_listeners()
        assert coordinator._state_unsub is None
        assert coordinator._instant_refresh_cancel is None
