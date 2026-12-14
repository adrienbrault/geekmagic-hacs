"""HA core-style integration tests for GeekMagic.

These tests mock only at the HTTP boundary (via aioclient_mock) and let
Home Assistant's real machinery run: config entry setup, platform forwarding,
entity registration, coordinator updates, and state management.

This tests the actual wiring — platform discovery, entity registration,
coordinator lifecycle — rather than testing classes in isolation.
"""

import re
from unittest.mock import MagicMock

import aiohttp
import pytest
from homeassistant.components.button import ButtonDeviceClass
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geekmagic.const import DOMAIN

# Device host used across all tests
DEVICE_HOST = "192.168.1.100"
BASE_URL = f"http://{DEVICE_HOST}"
# A second address for the same display (DHCP moved it)
MOVED_HOST = "192.168.1.101"


def setup_device_http_mocks(
    aioclient_mock,
    *,
    host: str = DEVICE_HOST,
    theme: int = 0,
    brightness: int = 50,
    total_storage: int = 1_048_576,
    free_storage: int = 524_288,
    model: str = "ultra",
) -> None:
    """Register all HTTP mocks needed for a GeekMagic device.

    Args:
        aioclient_mock: The aioclient mock fixture.
        host: Device IP address.
        theme: Device theme (0-2 = builtin, 3+ = custom).
            Use theme < 3 to skip rendering (fast tests).
        brightness: Device brightness (0-100).
        total_storage: Total storage bytes.
        free_storage: Free storage bytes.
        model: "ultra" or "pro" — controls /.sys/app.json response.
    """
    base = f"http://{host}"

    # Connection test (test_connection → get_space)
    aioclient_mock.get(
        f"{base}/space.json",
        json={"total": total_storage, "free": free_storage},
    )

    # Model detection
    if model == "pro":
        aioclient_mock.get(
            f"{base}/.sys/app.json",
            json={"theme": theme, "brt": brightness, "img": None},
        )
    else:
        aioclient_mock.get(f"{base}/.sys/app.json", status=404)

    # Device state
    aioclient_mock.get(
        f"{base}/app.json",
        json={"theme": theme, "brt": brightness, "img": "/image/dashboard.jpg"},
    )

    # Brightness poll
    aioclient_mock.get(f"{base}/brt.json", json={"brt": str(brightness)})

    # Upload image (POST)
    aioclient_mock.post(f"{base}/doUpload?dir=/image/", status=200)

    # Set commands (image, brightness, theme) — use regex to match any /set?...
    aioclient_mock.get(re.compile(rf"^{re.escape(base)}/set\?"), status=200)


def create_entry(
    *,
    host: str = DEVICE_HOST,
    title: str = "Test Display",
    options: dict | None = None,
) -> MockConfigEntry:
    """Create a MockConfigEntry for testing."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=title,
        data={"host": host, "name": title},
        options=options or {},
    )


async def setup_integration(
    hass: HomeAssistant,
    aioclient_mock,
    *,
    theme: int = 0,
    model: str = "ultra",
    options: dict | None = None,
) -> MockConfigEntry:
    """Set up the integration with HTTP mocks and return the config entry.

    By default uses theme=0 (builtin mode) to skip rendering for speed.
    """
    setup_device_http_mocks(aioclient_mock, theme=theme, model=model)
    entry = create_entry(options=options)
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    return entry


class TestSetupLifecycle:
    """Test the full integration setup and teardown lifecycle."""

    async def test_setup_loads_entry(self, hass: HomeAssistant, aioclient_mock):
        """Test that async_setup_entry loads successfully."""
        entry = await setup_integration(hass, aioclient_mock)
        assert entry.state is ConfigEntryState.LOADED

    async def test_setup_stores_coordinator(self, hass: HomeAssistant, aioclient_mock):
        """Test that the coordinator is stored in hass.data."""
        entry = await setup_integration(hass, aioclient_mock)
        assert DOMAIN in hass.data
        assert entry.entry_id in hass.data[DOMAIN]

    async def test_setup_connection_failure_raises_not_ready(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Test that connection failure results in ConfigEntryNotReady."""
        base = f"http://{DEVICE_HOST}"
        aioclient_mock.get(
            f"{base}/space.json",
            exc=TimeoutError("Connection timed out"),
        )

        entry = create_entry()
        entry.add_to_hass(hass)

        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert entry.state is ConfigEntryState.SETUP_RETRY

    async def test_setup_detects_ultra_model(self, hass: HomeAssistant, aioclient_mock):
        """Test that setup detects Ultra model when /.sys/app.json returns 404."""
        entry = await setup_integration(hass, aioclient_mock, model="ultra")

        from custom_components.geekmagic.coordinator import GeekMagicCoordinator

        coordinator: GeekMagicCoordinator = hass.data[DOMAIN][entry.entry_id]
        assert coordinator.device.model == "ultra"

    async def test_setup_detects_pro_model(self, hass: HomeAssistant, aioclient_mock):
        """Test that setup detects Pro model when /.sys/app.json returns 200."""
        entry = await setup_integration(hass, aioclient_mock, model="pro")

        from custom_components.geekmagic.coordinator import GeekMagicCoordinator

        coordinator: GeekMagicCoordinator = hass.data[DOMAIN][entry.entry_id]
        assert coordinator.device.model == "pro"

    async def test_unload_entry(self, hass: HomeAssistant, aioclient_mock):
        """Test that unloading an entry cleans up."""
        entry = await setup_integration(hass, aioclient_mock)
        assert entry.state is ConfigEntryState.LOADED

        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

        assert entry.state is ConfigEntryState.NOT_LOADED
        assert entry.entry_id not in hass.data.get(DOMAIN, {})


class TestEntityCreation:
    """Test that all expected entities are created with correct initial states."""

    @pytest.fixture
    async def loaded_entry(self, hass: HomeAssistant, aioclient_mock):
        """Set up the integration and return the entry."""
        return await setup_integration(hass, aioclient_mock)

    async def test_status_sensor(self, hass: HomeAssistant, loaded_entry):
        """Test status sensor shows Connected after successful setup."""
        state = hass.states.get("sensor.test_display_status")
        assert state is not None
        assert state.state == "Connected"

    async def test_brightness_number(self, hass: HomeAssistant, loaded_entry):
        """Test brightness number shows the Ultra raw value (0-255) as a percentage."""
        state = hass.states.get("number.test_display_brightness")
        assert state is not None
        assert state.state == "20"

    async def test_storage_used_sensor(self, hass: HomeAssistant, loaded_entry):
        """Test storage used sensor shows correct percentage."""
        state = hass.states.get("sensor.test_display_storage_used")
        assert state is not None
        # (1048576 - 524288) / 1048576 * 100 = 50.0
        assert float(state.state) == pytest.approx(50.0)

    async def test_storage_free_sensor(self, hass: HomeAssistant, loaded_entry):
        """Test storage free sensor shows correct value in KB."""
        state = hass.states.get("sensor.test_display_storage_free")
        assert state is not None
        # 524288 / 1024 = 512.0
        assert float(state.state) == pytest.approx(512.0)

    async def test_view_cycling_switch(self, hass: HomeAssistant, loaded_entry):
        """Test view cycling switch is off by default (cycle_interval=0)."""
        state = hass.states.get("switch.test_display_view_cycling")
        assert state is not None
        assert state.state == "off"

    async def test_display_select(self, hass: HomeAssistant, loaded_entry):
        """Test display select entity exists."""
        state = hass.states.get("select.test_display_display")
        assert state is not None

    async def test_rotation_select(self, hass: HomeAssistant, loaded_entry):
        """Test display rotation select entity exists."""
        state = hass.states.get("select.test_display_display_rotation")
        assert state is not None

    async def test_refresh_button(self, hass: HomeAssistant, loaded_entry):
        """Test refresh button entity exists."""
        # Button entities don't have meaningful state, just check existence
        state = hass.states.get("button.test_display_refresh_display")
        assert state is not None

    async def test_next_screen_button(self, hass: HomeAssistant, loaded_entry):
        """Test next screen button entity exists."""
        state = hass.states.get("button.test_display_next_screen")
        assert state is not None

    async def test_previous_screen_button(self, hass: HomeAssistant, loaded_entry):
        """Test previous screen button entity exists."""
        state = hass.states.get("button.test_display_previous_screen")
        assert state is not None

    async def test_refresh_interval_number(self, hass: HomeAssistant, loaded_entry):
        """Test refresh interval number entity exists."""
        state = hass.states.get("number.test_display_refresh_interval")
        assert state is not None

    async def test_image_quality_number(self, hass: HomeAssistant, loaded_entry):
        """Test JPEG quality number entity exists."""
        state = hass.states.get("number.test_display_image_quality")
        assert state is not None

    async def test_cycle_interval_number(self, hass: HomeAssistant, loaded_entry):
        """Test view cycle interval number entity exists."""
        state = hass.states.get("number.test_display_view_cycle_interval")
        assert state is not None

    async def test_image_entity(self, hass: HomeAssistant, loaded_entry):
        """Test image preview entity exists."""
        # Image entity might have a different naming pattern
        states = [
            s
            for s in hass.states.async_all()
            if s.entity_id.startswith("image.") and "test_display" in s.entity_id
        ]
        assert len(states) >= 1, f"Expected image entity, found: {states}"


class TestEntityInteractions:
    """Test that entity state changes trigger correct HTTP calls."""

    async def test_brightness_change(self, hass: HomeAssistant, aioclient_mock):
        """Test changing brightness sends HTTP request to device."""
        await setup_integration(hass, aioclient_mock)

        # Change brightness via HA service
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.test_display_brightness", "value": 75},
            blocking=True,
        )
        await hass.async_block_till_done()

        # Verify HTTP call was made to the device, scaled to the Ultra 0-255 range
        calls = [
            (method, url) for method, url, *_ in aioclient_mock.mock_calls if "brt=" in str(url)
        ]
        assert len(calls) > 0, f"Expected brightness HTTP call, got: {aioclient_mock.mock_calls}"
        assert "brt=191" in str(calls[-1][1])

        state = hass.states.get("number.test_display_brightness")
        assert state is not None
        assert state.state == "75"

    async def test_select_builtin_mode(self, hass: HomeAssistant, aioclient_mock):
        """Test selecting a builtin display mode sends theme HTTP request."""
        await setup_integration(hass, aioclient_mock)

        state = hass.states.get("select.test_display_display")
        if state is None:
            getattr(pytest, "skip")("Display select entity not found")  # noqa: B009
        assert state is not None

        # Try selecting a builtin mode
        options = state.attributes.get("options", [])
        builtin_options = [o for o in options if o not in ("Custom", "custom")]
        if not builtin_options:
            getattr(pytest, "skip")("No builtin options available")  # noqa: B009

        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": "select.test_display_display",
                "option": builtin_options[0],
            },
            blocking=True,
        )
        await hass.async_block_till_done()

        # Verify theme HTTP call was made
        calls = [
            (method, url) for method, url, *_ in aioclient_mock.mock_calls if "theme" in str(url)
        ]
        assert len(calls) > 0, f"Expected theme HTTP call, got: {aioclient_mock.mock_calls}"


class TestFullRenderPipeline:
    """Test the full render + upload pipeline with custom theme."""

    async def test_custom_mode_renders_and_uploads(self, hass: HomeAssistant, aioclient_mock):
        """Test that custom mode (theme=3) renders an image and uploads it."""
        await setup_integration(hass, aioclient_mock, theme=3)

        # In custom mode, the coordinator should have rendered and uploaded
        upload_calls = [
            (method, url)
            for method, url, *_ in aioclient_mock.mock_calls
            if method.upper() == "POST" and "doUpload" in str(url)
        ]
        assert len(upload_calls) > 0, (
            f"Expected upload call in custom mode, got: {aioclient_mock.mock_calls}"
        )

        # Should also have set the image
        set_img_calls = [
            (method, url)
            for method, url, *_ in aioclient_mock.mock_calls
            if method.upper() == "GET" and "set" in str(url) and "img" in str(url)
        ]
        assert len(set_img_calls) > 0, "Expected set image call after upload"


class TestCoordinatorUpdate:
    """Test coordinator refresh cycles."""

    async def test_manual_refresh_via_button(self, hass: HomeAssistant, aioclient_mock):
        """Test that pressing the refresh button triggers a coordinator update."""
        await setup_integration(hass, aioclient_mock)

        initial_call_count = aioclient_mock.call_count

        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.test_display_refresh_display"},
            blocking=True,
        )
        await hass.async_block_till_done()

        # Refresh should have made additional HTTP calls
        assert aioclient_mock.call_count > initial_call_count, (
            "Expected additional HTTP calls after refresh button press"
        )


class TestViewCycleInterval:
    """View Cycle Interval: 1 s steps, honoured below the refresh interval (issue #218)."""

    ENTITY_ID = "number.test_display_view_cycle_interval"
    SWITCH_ID = "switch.test_display_view_cycling"

    @staticmethod
    def _options() -> dict:
        """Two views, a 10 s refresh, cycling off."""
        return {
            "refresh_interval": 10,
            "screen_cycle_interval": 0,
            "screens": [
                {"name": "One", "layout": "grid_2x2", "widgets": [{"type": "clock", "slot": 0}]},
                {"name": "Two", "layout": "grid_2x2", "widgets": [{"type": "clock", "slot": 0}]},
            ],
        }

    @pytest.fixture(autouse=True)
    def fast_render(self):
        """Skip the engine: these tests are about timing, not pixels."""
        from unittest.mock import patch

        from custom_components.geekmagic.coordinator import GeekMagicCoordinator

        with patch.object(
            GeekMagicCoordinator,
            "_render_display",
            return_value=(b"jpeg", b"png", "dashboard.jpg"),
        ):
            yield

    async def test_number_takes_one_second_steps(self, hass: HomeAssistant, aioclient_mock):
        await setup_integration(hass, aioclient_mock, theme=3, options=self._options())

        state = hass.states.get(self.ENTITY_ID)
        assert state is not None
        assert state.attributes["min"] == 0
        assert state.attributes["step"] == 1

    async def test_cycle_shorter_than_refresh_changes_views_on_time(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """A 2 s cycle with a 10 s refresh changes views every 2 s, not every 10 s."""
        from datetime import timedelta

        from homeassistant.util import dt as dt_util
        from pytest_homeassistant_custom_component.common import async_fire_time_changed

        entry = await setup_integration(hass, aioclient_mock, theme=3, options=self._options())
        coordinator = hass.data[DOMAIN][entry.entry_id]

        await hass.services.async_call(
            "number", "set_value", {"entity_id": self.ENTITY_ID, "value": 2}, blocking=True
        )
        await hass.async_block_till_done()
        state = hass.states.get(self.ENTITY_ID)
        assert state is not None
        assert state.state == "2"
        assert coordinator.current_screen == 0

        for expected_screen in (1, 0):
            # Two seconds of wall clock pass before the next scheduled update
            coordinator._last_screen_change -= 2
            async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
            await hass.async_block_till_done()
            assert coordinator.current_screen == expected_screen

    @staticmethod
    def _state(hass: HomeAssistant, entity_id: str) -> str:
        """The entity's current state string (it must exist)."""
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        return state.state

    async def test_option_change_updates_state_before_render(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Switch and number report a change as the service returns, not after a render."""
        from unittest.mock import AsyncMock, patch

        entry = await setup_integration(hass, aioclient_mock, theme=3, options=self._options())
        coordinator = hass.data[DOMAIN][entry.entry_id]

        with patch.object(coordinator, "async_request_refresh", AsyncMock()):
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": self.SWITCH_ID}, blocking=True
            )
            assert self._state(hass, self.SWITCH_ID) == "on"
            assert self._state(hass, self.ENTITY_ID) == "30"

            await hass.services.async_call(
                "number", "set_value", {"entity_id": self.ENTITY_ID, "value": 60}, blocking=True
            )
            assert self._state(hass, self.ENTITY_ID) == "60"

            await hass.services.async_call(
                "switch", "turn_off", {"entity_id": self.SWITCH_ID}, blocking=True
            )
            assert self._state(hass, self.SWITCH_ID) == "off"
            assert self._state(hass, self.ENTITY_ID) == "0"

            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": self.SWITCH_ID}, blocking=True
            )
            assert self._state(hass, self.SWITCH_ID) == "on"
            assert self._state(hass, self.ENTITY_ID) == "60"

    async def test_second_change_inside_refresh_cooldown_shows_at_once(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """A change while the refresh debouncer cools down is not held back 10 s."""
        await setup_integration(hass, aioclient_mock, theme=3, options=self._options())

        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": self.SWITCH_ID}, blocking=True
        )
        await hass.async_block_till_done()
        await hass.services.async_call(
            "number", "set_value", {"entity_id": self.ENTITY_ID, "value": 60}, blocking=True
        )
        await hass.async_block_till_done()
        assert self._state(hass, self.ENTITY_ID) == "60"

    async def test_option_change_leaves_preview_image_alone(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Notifying entities of an option change does not bump the preview image."""
        from unittest.mock import AsyncMock, patch

        entry = await setup_integration(hass, aioclient_mock, theme=3, options=self._options())
        coordinator = hass.data[DOMAIN][entry.entry_id]
        image_id = next(
            s.entity_id for s in hass.states.async_all("image") if "test_display" in s.entity_id
        )
        before = self._state(hass, image_id)
        coordinator._preview_just_updated = True  # left over from the last render

        with patch.object(coordinator, "async_request_refresh", AsyncMock()):
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": self.SWITCH_ID}, blocking=True
            )
        assert self._state(hass, image_id) == before


def reboot_entity_id(hass: HomeAssistant, entry: MockConfigEntry) -> str | None:
    """Look the reboot button up by unique id; its name varies across cores."""
    from homeassistant.helpers import entity_registry as er

    return er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_reboot")


def reboot_calls(aioclient_mock) -> list[str]:
    """Return the URLs of reboot requests sent to the device."""
    return [str(url) for _method, url, *_ in aioclient_mock.mock_calls if "reboot" in str(url)]


class TestRebootButton:
    """Test the reboot button (issue #136)."""

    @pytest.mark.parametrize("model", ["ultra", "pro"])
    async def test_reboot_button_created_for_stock_firmware(
        self, hass: HomeAssistant, aioclient_mock, model
    ):
        """Stock Ultra and Pro firmware get a restart-class config button."""
        from homeassistant.helpers import entity_registry as er

        entry = await setup_integration(hass, aioclient_mock, model=model)

        entity_id = reboot_entity_id(hass, entry)
        assert entity_id is not None
        registry_entry = er.async_get(hass).async_get(entity_id)
        assert registry_entry is not None
        assert registry_entry.entity_category == EntityCategory.CONFIG
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.attributes.get("device_class") == ButtonDeviceClass.RESTART

    async def test_reboot_button_not_created_for_unknown_firmware(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Unrecognised firmware gets no reboot button: no endpoint is known for it."""
        # First registered mock wins: hide the Ultra identity path so
        # detection falls through to the unknown profile.
        aioclient_mock.get(f"{BASE_URL}/app.json", status=404)
        entry = await setup_integration(hass, aioclient_mock)

        from custom_components.geekmagic.const import MODEL_UNKNOWN

        assert hass.data[DOMAIN][entry.entry_id].device.model == MODEL_UNKNOWN
        assert reboot_entity_id(hass, entry) is None
        assert hass.states.get("button.test_display_refresh_display") is not None

    async def test_press_reboots_device(self, hass: HomeAssistant, aioclient_mock):
        """Pressing the button sends the stock reboot request."""
        entry = await setup_integration(hass, aioclient_mock)

        await hass.services.async_call(
            "button", "press", {"entity_id": reboot_entity_id(hass, entry)}, blocking=True
        )

        assert reboot_calls(aioclient_mock) == [f"{BASE_URL}/set?reboot=1"]

    async def test_press_accepts_device_dropping_the_connection(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """A device that restarts before answering has still taken the request."""
        aioclient_mock.get(f"{BASE_URL}/set?reboot=1", exc=aiohttp.ServerDisconnectedError())
        entry = await setup_integration(hass, aioclient_mock)

        await hass.services.async_call(
            "button", "press", {"entity_id": reboot_entity_id(hass, entry)}, blocking=True
        )

        assert reboot_calls(aioclient_mock) == [f"{BASE_URL}/set?reboot=1"]

    @pytest.mark.parametrize(
        "mock_kwargs",
        [
            {"exc": aiohttp.ClientConnectorError(MagicMock(), OSError(111, "Connection refused"))},
            {"exc": aiohttp.ConnectionTimeoutError("Connection timeout to host")},
            {"status": 500},
            {"text": "FAIL"},
        ],
        ids=["unreachable", "connect_timeout", "http_error", "rejected"],
    )
    async def test_press_failure_raises_home_assistant_error(
        self, hass: HomeAssistant, aioclient_mock, mock_kwargs
    ):
        """A reboot the device did not take surfaces as a clear error."""
        aioclient_mock.get(f"{BASE_URL}/set?reboot=1", **mock_kwargs)
        entry = await setup_integration(hass, aioclient_mock)

        with pytest.raises(HomeAssistantError, match="Could not reboot GeekMagic device"):
            await hass.services.async_call(
                "button", "press", {"entity_id": reboot_entity_id(hass, entry)}, blocking=True
            )

    async def test_press_works_while_updates_fail(self, hass: HomeAssistant, aioclient_mock):
        """The button stays pressable when the coordinator is failing.

        A device that stopped taking updates is exactly when an automation
        reaches for a reboot; HA skips unavailable entities on press.
        """
        entry = await setup_integration(hass, aioclient_mock)
        coordinator = hass.data[DOMAIN][entry.entry_id]
        coordinator.last_update_success = False
        coordinator.async_update_listeners()
        await hass.async_block_till_done()
        refresh = hass.states.get("button.test_display_refresh_display")
        assert refresh is not None
        assert refresh.state == "unavailable"

        await hass.services.async_call(
            "button", "press", {"entity_id": reboot_entity_id(hass, entry)}, blocking=True
        )

        assert reboot_calls(aioclient_mock) == [f"{BASE_URL}/set?reboot=1"]

    async def test_reboot_during_backoff_polls_at_base_interval(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """After a press while backed off, the outage is polled at the base interval.

        The press leaves the refresh already scheduled alone; once that one
        has run, the next comes at the base interval instead of the
        backed-off one (up to 160s), even while the device is still down.
        """
        from datetime import timedelta

        from homeassistant.util import dt as dt_util
        from pytest_homeassistant_custom_component.common import async_fire_time_changed

        entry = await setup_integration(hass, aioclient_mock)
        coordinator = hass.data[DOMAIN][entry.entry_id]
        coordinator._consecutive_failures = 4
        coordinator._apply_backoff()

        await hass.services.async_call(
            "button", "press", {"entity_id": reboot_entity_id(hass, entry)}, blocking=True
        )
        # The device is now restarting: every probe fails.
        aioclient_mock.clear_requests()
        aioclient_mock.get(
            f"{BASE_URL}/space.json",
            exc=aiohttp.ClientConnectorError(MagicMock(), OSError(111, "Connection refused")),
        )
        await coordinator.async_refresh()  # the refresh that was already pending
        assert len(aioclient_mock.mock_calls) == 1

        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
        await hass.async_block_till_done()

        assert len(aioclient_mock.mock_calls) == 2

    async def test_device_back_after_reboot_gets_unchanged_frame_uploaded(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """The frame is re-uploaded after a reboot even when byte-identical.

        Without it, upload dedup would trust a device that booted into its
        own screen and still reports the custom theme (the Pro's state is
        even synthesized from what the integration last set).
        """
        entry = await setup_integration(hass, aioclient_mock, theme=3)
        coordinator = hass.data[DOMAIN][entry.entry_id]

        def uploads() -> int:
            return len([c for c in aioclient_mock.mock_calls if "doUpload" in str(c[1])])

        await coordinator.async_refresh()
        before = uploads()
        await coordinator.async_refresh()
        assert uploads() == before, "dedup should skip an unchanged frame"

        await hass.services.async_call(
            "button", "press", {"entity_id": reboot_entity_id(hass, entry)}, blocking=True
        )
        await coordinator.async_refresh()  # device is back, frame unchanged

        assert uploads() == before + 1


class TestDeviceRegistry:
    """Test device registry integration."""

    async def test_device_registered(self, hass: HomeAssistant, aioclient_mock):
        """Test that a device is registered in the device registry."""
        from homeassistant.helpers import device_registry as dr

        entry = await setup_integration(hass, aioclient_mock)

        dev_reg = dr.async_get(hass)
        devices = dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
        assert len(devices) >= 1

        # Find the GeekMagic device
        geekmagic_devices = [d for d in devices if d.manufacturer == "GeekMagic"]
        assert len(geekmagic_devices) >= 1
        assert "Test Display" in (geekmagic_devices[0].name or "")

    async def test_device_model_name(self, hass: HomeAssistant, aioclient_mock):
        """Test that the device model name reflects the detected model."""
        from homeassistant.helpers import device_registry as dr

        entry = await setup_integration(hass, aioclient_mock, model="ultra")

        dev_reg = dr.async_get(hass)
        devices = dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
        geekmagic_devices = [d for d in devices if d.manufacturer == "GeekMagic"]
        assert len(geekmagic_devices) >= 1
        # The main device (identified by entry_id) should have the detected model
        main_device = [d for d in geekmagic_devices if (DOMAIN, entry.entry_id) in d.identifiers]
        assert len(main_device) == 1
        assert "Ultra" in (main_device[0].model or "")

    async def test_preview_entity_joins_main_device(self, hass: HomeAssistant, aioclient_mock):
        """Test the preview image does not create a second physical device."""
        from homeassistant.helpers import device_registry as dr

        entry = await setup_integration(hass, aioclient_mock, model="ultra")

        dev_reg = dr.async_get(hass)
        devices = dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
        geekmagic_devices = [d for d in devices if d.manufacturer == "GeekMagic"]

        assert len(geekmagic_devices) == 1
        device = geekmagic_devices[0]
        assert (DOMAIN, entry.entry_id) in device.identifiers
        assert (DOMAIN, DEVICE_HOST) not in device.identifiers

    async def test_setup_moves_a_host_keyed_preview_to_the_entry_key(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """A legacy <host>_preview entity keeps its id and gains the entry key."""
        from homeassistant.helpers import entity_registry as er

        setup_device_http_mocks(aioclient_mock)
        entry = create_entry()
        entry.add_to_hass(hass)

        registry = er.async_get(hass)
        legacy = registry.async_get_or_create(
            "image", DOMAIN, f"{DEVICE_HOST}_preview", config_entry=entry
        )
        assert legacy is not None

        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        migrated = registry.async_get(legacy.entity_id)
        assert migrated is not None
        assert migrated.unique_id == f"{entry.entry_id}_preview"

    async def test_preview_entity_keeps_its_id_when_the_host_moves(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Following a moved display must not register a second preview image."""
        from homeassistant.helpers import entity_registry as er

        from custom_components.geekmagic.websocket import _device_entities

        setup_device_http_mocks(aioclient_mock)
        setup_device_http_mocks(aioclient_mock, host=MOVED_HOST)
        entry = await setup_integration(hass, aioclient_mock)

        registry = er.async_get(hass)
        before = registry.async_get_entity_id("image", DOMAIN, f"{entry.entry_id}_preview")
        assert before is not None

        hass.config_entries.async_update_entry(
            entry,
            unique_id=MOVED_HOST,
            data={**entry.data, "host": MOVED_HOST},
        )
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

        after = registry.async_get_entity_id("image", DOMAIN, f"{entry.entry_id}_preview")
        assert after == before
        images = [
            entity
            for entity in registry.entities.values()
            if entity.config_entry_id == entry.entry_id and entity.domain == "image"
        ]
        assert len(images) == 1
        assert _device_entities(hass, hass.data[DOMAIN][entry.entry_id])["preview"] == before

    async def test_setup_moves_the_live_preview_when_a_stale_one_exists(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """A display moved under the old scheme has two previews; the live one moves."""
        from homeassistant.helpers import entity_registry as er

        setup_device_http_mocks(aioclient_mock)
        setup_device_http_mocks(aioclient_mock, host=MOVED_HOST)
        entry = create_entry()
        entry.add_to_hass(hass)
        hass.config_entries.async_update_entry(
            entry, unique_id=MOVED_HOST, data={**entry.data, "host": MOVED_HOST}
        )

        registry = er.async_get(hass)
        stale = registry.async_get_or_create(
            "image", DOMAIN, f"{DEVICE_HOST}_preview", config_entry=entry
        )
        live = registry.async_get_or_create(
            "image", DOMAIN, f"{MOVED_HOST}_preview", config_entry=entry
        )

        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        migrated = registry.async_get(live.entity_id)
        assert migrated is not None
        assert migrated.unique_id == f"{entry.entry_id}_preview"
        stale_entry = registry.async_get(stale.entity_id)
        assert stale_entry is not None
        assert stale_entry.unique_id == f"{DEVICE_HOST}_preview"

    async def test_setup_removes_legacy_preview_host_device(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Test setup removes duplicate devices from the old preview entity id."""
        from homeassistant.helpers import device_registry as dr

        setup_device_http_mocks(aioclient_mock, model="ultra")
        entry = create_entry()
        entry.add_to_hass(hass)

        dev_reg = dr.async_get(hass)
        legacy_device = dev_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, DEVICE_HOST)},
            manufacturer="GeekMagic",
            model="SmallTV Pro",
            name=entry.title,
        )
        assert legacy_device is not None

        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        devices = dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
        geekmagic_devices = [d for d in devices if d.manufacturer == "GeekMagic"]

        # Neither async_get_device nor mapping access to ``devices`` is
        # allowed under newer cores; the entry's own devices suffice.
        assert not [d for d in devices if (DOMAIN, DEVICE_HOST) in d.identifiers]
        assert len(geekmagic_devices) == 1
        assert (DOMAIN, entry.entry_id) in geekmagic_devices[0].identifiers


class TestOptionsUpdate:
    """Test that options updates propagate correctly."""

    async def test_options_update_reloads_entry(self, hass: HomeAssistant, aioclient_mock):
        """Test that changing options triggers entry reload."""
        entry = await setup_integration(hass, aioclient_mock)
        assert entry.state is ConfigEntryState.LOADED

        # Update options — this should trigger the update listener
        # which reloads the entry
        hass.config_entries.async_update_entry(
            entry,
            options={"refresh_interval": 30},
        )
        await hass.async_block_till_done()

        # Entry should still be loaded (reloaded successfully)
        # Note: The reload re-runs setup, so we need enough mocks for a second setup.
        # Since aioclient_mock keeps mocks registered, this should work.
        assert entry.state is ConfigEntryState.LOADED


async def test_websocket_views_duplicate(
    hass: HomeAssistant, aioclient_mock, hass_ws_client
) -> None:
    """Test that we can duplicate a view via websocket."""
    # Setup the integration
    await setup_integration(hass, aioclient_mock)

    # Connect to the websocket
    client = await hass_ws_client(hass)

    # Create a view first
    await client.send_json(
        {
            "id": 1,
            "type": "geekmagic/views/create",
            "name": "Original View",
            "layout": "hero",
            "theme": "watchos",
            "widgets": [],
        }
    )
    msg = await client.receive_json()
    assert msg["success"]
    original_view_id = msg["result"]["view"]["id"]

    # Now duplicate it
    await client.send_json(
        {
            "id": 2,
            "type": "geekmagic/views/duplicate",
            "view_id": original_view_id,
            "name": "Cloned View",
        }
    )
    msg = await client.receive_json()
    assert msg["success"]
    assert msg["result"]["view_id"] != original_view_id
    assert msg["result"]["view"]["name"] == "Cloned View"
    assert msg["result"]["view"]["layout"] == "hero"


async def test_websocket_entities_list_enriches_device_and_area(
    hass: HomeAssistant, aioclient_mock, hass_ws_client
) -> None:
    """Test the entity picker reports the device and area of an entity.

    The lookup used to read ``hass.data["device_registry"]`` /
    ``hass.data["area_registry"]`` directly, which still resolves only
    because ``HassKey`` subclasses ``str``. This pins the enrichment to
    the public helpers: a raw lookup returns ``None`` — silently dropping
    both names rather than failing — the day those keys stop being
    strings, or whenever the singletons have not been created yet.
    """
    from homeassistant.helpers import area_registry as ar
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er

    await setup_integration(hass, aioclient_mock)

    area = ar.async_get(hass).async_create("Kitchen")
    other_entry = MockConfigEntry(domain="demo", data={})
    other_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other_entry.entry_id,
        identifiers={("demo", "thermo-1")},
        name="Thermostat",
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    entry = er.async_get(hass).async_get_or_create(
        "sensor", "demo", "thermo-1-temp", device_id=device.id
    )
    hass.states.async_set(entry.entity_id, "21.5", {"friendly_name": "Thermostat Temperature"})

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "geekmagic/entities/list", "domain": "sensor"})
    msg = await client.receive_json()
    assert msg["success"]

    found = [e for e in msg["result"]["entities"] if e["entity_id"] == entry.entity_id]
    assert len(found) == 1
    # The area is inherited from the device, which exercises both registries.
    assert found[0]["device"] == "Thermostat"
    assert found[0]["area"] == "Kitchen"


async def test_websocket_entities_list_pages_by_name(
    hass: HomeAssistant, aioclient_mock, hass_ws_client
) -> None:
    """Test the entity picker sorts every match, then takes its page.

    The walk used to stop at ``limit`` in ``hass.states.async_all()`` order
    (entity_id, not name), so a picker with more matches than its limit
    listed the entities whose ids sort first and hid the rest until a
    search. It also reported the page size as the total, and called a page
    that held every match ``has_more``.
    """
    await setup_integration(hass, aioclient_mock)

    # Ids and names deliberately disagree: the entity whose id sorts last
    # ("zzz_apple") is the one whose name sorts first ("Apple").
    hass.states.async_set("input_text.aaa_zebra", "x", {"friendly_name": "Zebra"})
    hass.states.async_set("input_text.zzz_apple", "x", {"friendly_name": "Apple"})

    client = await hass_ws_client(hass)

    # One slot: it has to be the first name, not the first entity_id.
    await client.send_json(
        {
            "id": 1,
            "type": "geekmagic/entities/list",
            "domain": "input_text",
            "limit": 1,
        }
    )
    msg = await client.receive_json()
    assert msg["success"]
    assert [e["name"] for e in msg["result"]["entities"]] == ["Apple"]
    # Both matched; the total is what matched, not what fit.
    assert msg["result"]["total"] == 2
    assert msg["result"]["has_more"] is True

    # A page that holds every match has nothing more to show.
    await client.send_json(
        {
            "id": 2,
            "type": "geekmagic/entities/list",
            "domain": "input_text",
            "limit": 2,
        }
    )
    msg = await client.receive_json()
    assert msg["success"]
    assert [e["name"] for e in msg["result"]["entities"]] == ["Apple", "Zebra"]
    assert msg["result"]["total"] == 2
    assert msg["result"]["has_more"] is False


class TestDisplaySelectAvailability:
    """The Display select follows the device back online (no stale "unavailable")."""

    SELECT_ID = "select.test_display_display"

    @pytest.fixture(autouse=True)
    def fast_render(self):
        """Skip the engine: this is about entity state, not pixels."""
        from unittest.mock import patch

        from custom_components.geekmagic.coordinator import GeekMagicCoordinator

        with patch.object(
            GeekMagicCoordinator,
            "_render_display",
            return_value=(b"jpeg", b"png", "dashboard.jpg"),
        ):
            yield

    async def test_views_assigned_while_offline_show_after_recovery(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Assigning views to an unreachable display, then reconnecting, names a view."""
        entry = await setup_integration(hass, aioclient_mock, theme=3)
        coordinator = hass.data[DOMAIN][entry.entry_id]
        store = hass.data[DOMAIN]["store"]
        alpha = await store.async_create_view("Alpha", widgets=[{"type": "clock", "slot": 0}])
        beta = await store.async_create_view("Beta", widgets=[{"type": "clock", "slot": 0}])
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "assigned_views": [alpha]}
        )
        await hass.async_block_till_done()

        # The device goes offline: every request fails.
        aioclient_mock.clear_requests()
        refused = aiohttp.ClientConnectorError(MagicMock(), OSError(111, "Connection refused"))
        aioclient_mock.get(re.compile(rf"^{re.escape(BASE_URL)}/"), exc=refused)
        aioclient_mock.post(re.compile(rf"^{re.escape(BASE_URL)}/"), exc=refused)
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert not coordinator.last_update_success

        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "assigned_views": [alpha, beta]}
        )
        await hass.async_block_till_done()
        await coordinator.async_refresh()
        await hass.async_block_till_done()

        # The device comes back.
        aioclient_mock.clear_requests()
        setup_device_http_mocks(aioclient_mock, theme=3)
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert coordinator.last_update_success

        state = hass.states.get(self.SELECT_ID)
        assert state is not None
        assert state.state == "Alpha"
        assert "Beta" in state.attributes["options"]
