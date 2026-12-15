"""Tests for GeekMagic config flow.

Uses aioclient_mock to mock HTTP responses at the boundary, letting the
real GeekMagicDevice client run inside the config flow.
"""

import json
import re
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geekmagic.config_flow import (
    GeekMagicConfigFlow,
    GeekMagicOptionsFlow,
)
from custom_components.geekmagic.const import (
    CONF_DISPLAY_ROTATION,
    CONF_JPEG_QUALITY,
    CONF_LAYOUT,
    CONF_MANAGE_PRO_ALBUM,
    CONF_MODEL_NAME,
    CONF_PROFILE_ID,
    CONF_REFRESH_INTERVAL,
    CONF_SCREEN_CYCLE_INTERVAL,
    CONF_SCREENS,
    CONF_WIDGETS,
    DEFAULT_DISPLAY_ROTATION,
    DEFAULT_JPEG_QUALITY,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
    DOMAIN,
    LAYOUT_GRID_2X2,
    MODEL_PRO,
)

# Base URL for mocked device
DEVICE_HOST = "192.168.1.100"
BASE_URL = f"http://{DEVICE_HOST}"


def _mock_device_success(aioclient_mock, host: str = DEVICE_HOST):
    """Mock HTTP endpoints for a successful device connection."""
    base = f"http://{host}"
    # test_connection calls get_space
    aioclient_mock.get(f"{base}/space.json", json={"total": 1048576, "free": 524288})
    # Model detection
    aioclient_mock.get(f"{base}/v.json", status=404)
    aioclient_mock.get(f"{base}/.sys/app.json", status=404)
    aioclient_mock.get(f"{base}/app.json", json={"theme": 0, "brt": 50, "img": None})
    # Brightness, upload, set commands (for full setup after entry creation)
    aioclient_mock.get(f"{base}/brt.json", json={"brt": "50"})
    aioclient_mock.post(f"{base}/doUpload?dir=/image/", status=200)
    aioclient_mock.get(re.compile(rf"^{re.escape(base)}/set\?"), status=200)


class TestConfigFlowImports:
    """Test that config flow can be imported without errors."""

    def test_import_config_flow(self):
        """Test config flow module imports successfully."""
        from custom_components.geekmagic import config_flow

        assert config_flow.GeekMagicConfigFlow is not None
        assert config_flow.GeekMagicOptionsFlow is not None

    def test_config_flow_class_attributes(self):
        """Test GeekMagicConfigFlow has required attributes."""
        assert hasattr(GeekMagicConfigFlow, "VERSION")
        assert hasattr(GeekMagicConfigFlow, "async_step_user")
        assert hasattr(GeekMagicConfigFlow, "async_step_reconfigure")
        assert hasattr(GeekMagicConfigFlow, "async_get_options_flow")

    def test_pro_album_warning_strings_are_available_for_config_and_options(self):
        """Test destructive Pro album checkbox has labels in both flows."""
        strings_path = (
            Path(__file__).resolve().parents[1] / "custom_components" / "geekmagic" / "strings.json"
        )
        strings = json.loads(strings_path.read_text())

        config_step = strings["config"]["step"]["pro_managed_album"]
        options_step = strings["options"]["step"]["pro_managed_album"]

        for step in (config_step, options_step):
            assert "delete existing pictures" in step["description"]
            assert "manually select the Picture app" in step["description"]
            assert CONF_MANAGE_PRO_ALBUM in step["data"]
            assert "keep one managed dashboard image" in step["data"][CONF_MANAGE_PRO_ALBUM]

        assert "confirm_required" in strings["options"]["error"]

    def test_english_translations_carry_every_string(self):
        """Test translations/en.json has every key strings.json defines.

        Home Assistant reads translations/en.json at runtime and strings.json
        only at build time. A key in one but not the other shows up as a raw
        key in the UI, which is what happened to the reconfigure errors and
        then to the whole options flow: its destructive Pro album warning
        lived only in strings.json, so the dialog rendered without it.
        """
        base = Path(__file__).resolve().parents[1] / "custom_components" / "geekmagic"
        strings = json.loads((base / "strings.json").read_text())
        english = json.loads((base / "translations" / "en.json").read_text())

        def leaf_paths(node: dict, prefix: str = "") -> set[str]:
            paths = set()
            for key, value in node.items():
                path = f"{prefix}.{key}" if prefix else key
                paths |= leaf_paths(value, path) if isinstance(value, dict) else {path}
            return paths

        missing = leaf_paths(strings) - leaf_paths(english)
        extra = leaf_paths(english) - leaf_paths(strings)
        assert not missing, f"translations/en.json is missing {sorted(missing)}"
        assert not extra, f"translations/en.json still has {sorted(extra)}"

    def test_every_translated_step_exists_in_its_flow(self):
        """Test strings.json only carries steps the flows can show.

        When a step is removed from the flow, its strings tend to stay behind
        (six old options steps did, 290 strings). Only steps the flow class
        defines itself count: HA's base classes define discovery steps
        (dhcp, zeroconf, ...) that this integration never uses.
        """
        base = Path(__file__).resolve().parents[1] / "custom_components" / "geekmagic"
        strings = json.loads((base / "strings.json").read_text())

        for section, flow in (("config", GeekMagicConfigFlow), ("options", GeekMagicOptionsFlow)):
            own_steps = {
                name.removeprefix("async_step_")
                for name in vars(flow)
                if name.startswith("async_step_")
            }
            dead = set(strings[section]["step"]) - own_steps
            assert not dead, f"{section} strings for steps the flow lacks: {sorted(dead)}"

    async def test_options_flow_steps_have_runtime_translations(
        self, hass: HomeAssistant, enable_custom_integrations
    ):
        """Test every options step HA shows has its text in the loaded file.

        The flow defines the steps; the frontend can only render a title,
        description and field label that the translation file actually has.
        """
        options = await async_get_translations(
            hass, "en", "options", integrations=[DOMAIN], config_flow=True
        )

        for step, fields in (
            ("init", ("action",)),
            ("pro_managed_album", (CONF_MANAGE_PRO_ALBUM,)),
            ("reset_defaults", ("confirm",)),
        ):
            prefix = f"component.{DOMAIN}.options.step.{step}"
            assert options.get(f"{prefix}.title"), f"{step} has no title"
            assert options.get(f"{prefix}.description"), f"{step} has no description"
            for field in fields:
                assert options.get(f"{prefix}.data.{field}"), f"{step}.{field} has no label"


class TestConfigFlowUser:
    """Test user config flow step with real device client via aioclient_mock."""

    async def test_user_flow_shows_form(self, hass: HomeAssistant):
        """Test that user flow shows the configuration form."""
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"
        data_schema = result["data_schema"]
        assert data_schema is not None
        assert "host" in data_schema.schema

    async def test_user_flow_connection_timeout(self, hass: HomeAssistant, aioclient_mock):
        """Test user flow shows timeout error when device times out."""
        aioclient_mock.get(
            f"{BASE_URL}/space.json",
            exc=TimeoutError("Connection timed out"),
        )

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": DEVICE_HOST, "name": "Test Display"},
        )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "timeout"}

    async def test_user_flow_connection_refused(self, hass: HomeAssistant, aioclient_mock):
        """Test user flow shows connection refused error."""
        aioclient_mock.get(
            f"{BASE_URL}/space.json",
            exc=OSError("Connection refused"),
        )

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": DEVICE_HOST, "name": "Test Display"},
        )

        assert result["type"] == FlowResultType.FORM
        # OSError is caught by the generic except → "unknown"
        errors = result["errors"]
        assert errors is not None
        assert errors["base"] in ("connection_refused", "unknown")

    async def test_user_flow_success(self, hass: HomeAssistant, aioclient_mock):
        """Test successful user flow creates entry with default options."""
        _mock_device_success(aioclient_mock)

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": DEVICE_HOST, "name": "Test Display"},
        )
        await hass.async_block_till_done()

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["title"] == "Test Display"
        assert result["data"]["host"] == DEVICE_HOST
        assert result["data"][CONF_PROFILE_ID] == "ultra"
        assert result["data"][CONF_MODEL_NAME] == "SmallTV Ultra"

        # Check default options were created
        assert CONF_SCREENS in result["options"]
        assert CONF_REFRESH_INTERVAL in result["options"]
        assert CONF_SCREEN_CYCLE_INTERVAL in result["options"]

    async def test_user_flow_success_with_url(self, hass: HomeAssistant, aioclient_mock):
        """Test successful user flow with URL input normalizes the host."""
        # The device client normalizes "http://192.168.1.100" → host="192.168.1.100"
        _mock_device_success(aioclient_mock)

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            # User enters URL with http://
            user_input={"host": f"http://{DEVICE_HOST}", "name": "Test Display"},
        )
        await hass.async_block_till_done()

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["title"] == "Test Display"
        # Data stores original user input
        assert result["data"]["host"] == f"http://{DEVICE_HOST}"

    async def test_user_flow_pro_requires_managed_album_confirmation(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Test Pro setup warns before enabling destructive managed album mode."""
        aioclient_mock.get(f"{BASE_URL}/space.json", json={"total": 1048576, "free": 524288})
        aioclient_mock.get(
            f"{BASE_URL}/v.json",
            json={"m": "GeekMagic SmallTV-PRO", "v": "V3.3.76EN"},
        )

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": DEVICE_HOST, "name": "Pro Display"},
        )

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "pro_managed_album"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={CONF_MANAGE_PRO_ALBUM: False},
        )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "confirm_required"}

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={CONF_MANAGE_PRO_ALBUM: True},
        )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["title"] == "Pro Display"
        assert result["data"][CONF_PROFILE_ID] == MODEL_PRO
        assert result["data"][CONF_MODEL_NAME] == "GeekMagic SmallTV-PRO"
        assert result["options"][CONF_MANAGE_PRO_ALBUM] is True

    async def test_user_flow_creates_full_integration(self, hass: HomeAssistant, aioclient_mock):
        """Test that successful config flow leads to a fully working integration."""
        _mock_device_success(aioclient_mock)

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": DEVICE_HOST, "name": "Test Display"},
        )
        await hass.async_block_till_done()

        assert result["type"] == FlowResultType.CREATE_ENTRY

        # Verify the integration actually set up (entities registered)
        state = hass.states.get("sensor.test_display_status")
        assert state is not None
        assert state.state == "Connected"


NEW_HOST = "192.168.1.201"


class TestConfigFlowReconfigure:
    """Test following a device that changed address."""

    @staticmethod
    def _entry(hass: HomeAssistant) -> MockConfigEntry:
        """An entry that looks like a real one: unique_id is the host."""
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Test Display",
            unique_id=DEVICE_HOST,
            data={
                "host": DEVICE_HOST,
                "name": "Test Display",
                CONF_PROFILE_ID: "ultra",
                CONF_MODEL_NAME: "SmallTV Ultra",
            },
            options={
                CONF_REFRESH_INTERVAL: DEFAULT_REFRESH_INTERVAL,
                "assigned_views": ["view_abc"],
            },
        )
        entry.add_to_hass(hass)
        return entry

    async def test_reconfigure_form_is_prefilled_with_current_host(self, hass: HomeAssistant):
        """Test the form suggests the address the entry currently uses."""
        entry = self._entry(hass)

        result = await entry.start_reconfigure_flow(hass)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reconfigure"
        assert result["data_schema"] is not None
        suggested = {
            key.schema: key.description["suggested_value"]
            for key in result["data_schema"].schema
            if key.description
        }
        assert suggested["host"] == DEVICE_HOST

    async def test_reconfigure_moves_host_and_keeps_options(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Test a successful move rewrites host without disturbing the entry."""
        _mock_device_success(aioclient_mock, host=NEW_HOST)
        entry = self._entry(hass)
        entry_id = entry.entry_id

        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": NEW_HOST, "name": "Test Display"},
        )
        await hass.async_block_till_done()

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "reconfigure_successful"

        # Same entry, so entities and their IDs survive.
        assert entry.entry_id == entry_id
        assert entry.data["host"] == NEW_HOST
        # The unique ID is the host and has to travel with it, or the next setup
        # attempt collides with the stale one.
        assert entry.unique_id == NEW_HOST
        assert entry.options["assigned_views"] == ["view_abc"]

    async def test_reconfigure_connection_failure_leaves_host_alone(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Test an unreachable new address is reported, not stored."""
        aioclient_mock.get(
            f"http://{NEW_HOST}/space.json",
            exc=TimeoutError("Connection timed out"),
        )
        entry = self._entry(hass)

        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": NEW_HOST, "name": "Test Display"},
        )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "timeout"}
        assert entry.data["host"] == DEVICE_HOST

    async def test_reconfigure_rejects_address_owned_by_another_entry(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Test two entries cannot be pointed at the same device."""
        _mock_device_success(aioclient_mock, host=NEW_HOST)
        entry = self._entry(hass)
        other = MockConfigEntry(
            domain=DOMAIN,
            title="Other Display",
            unique_id=NEW_HOST,
            data={"host": NEW_HOST, "name": "Other Display"},
        )
        other.add_to_hass(hass)

        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": NEW_HOST, "name": "Test Display"},
        )

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "already_configured"
        assert entry.data["host"] == DEVICE_HOST

    async def test_reconfigure_renames_entry_title(self, hass: HomeAssistant, aioclient_mock):
        """Test the name field moves the visible title, not just data["name"]."""
        _mock_device_success(aioclient_mock, host=NEW_HOST)
        entry = self._entry(hass)

        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": NEW_HOST, "name": "Kitchen Display"},
        )
        await hass.async_block_till_done()

        assert result["type"] == FlowResultType.ABORT
        assert entry.title == "Kitchen Display"
        assert entry.data["name"] == "Kitchen Display"

    async def test_reconfigure_failure_suggests_attempted_host(
        self, hass: HomeAssistant, aioclient_mock
    ):
        """Test a failed move re-suggests the attempted address, not the old one."""
        aioclient_mock.get(
            f"http://{NEW_HOST}/space.json",
            exc=TimeoutError("Connection timed out"),
        )
        entry = self._entry(hass)

        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": NEW_HOST, "name": "Test Display"},
        )

        assert result["data_schema"] is not None
        suggested = {
            key.schema: key.description["suggested_value"]
            for key in result["data_schema"].schema
            if key.description
        }
        assert suggested["host"] == NEW_HOST

    async def test_reconfigure_to_same_host_is_allowed(self, hass: HomeAssistant, aioclient_mock):
        """Test re-confirming the current address is not a self-collision."""
        _mock_device_success(aioclient_mock)
        entry = self._entry(hass)

        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": DEVICE_HOST, "name": "Test Display"},
        )
        await hass.async_block_till_done()

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "reconfigure_successful"
        assert entry.data["host"] == DEVICE_HOST


class TestOptionsFlowInit:
    """Test options flow initialization."""

    def test_options_flow_init(self):
        """Test GeekMagicOptionsFlow can be instantiated."""
        flow = GeekMagicOptionsFlow()
        assert flow is not None

    async def test_options_flow_can_enable_managed_pro_album(self, hass: HomeAssistant):
        """Test existing entries can opt into managed Pro album mode."""
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Pro Display",
            data={
                "host": DEVICE_HOST,
                "name": "Pro Display",
                CONF_PROFILE_ID: MODEL_PRO,
            },
            options={CONF_REFRESH_INTERVAL: DEFAULT_REFRESH_INTERVAL},
        )
        entry.add_to_hass(hass)

        result = await hass.config_entries.options.async_init(entry.entry_id)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "init"

        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={"action": "enable_pro_managed_album"},
        )

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "pro_managed_album"

        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={CONF_MANAGE_PRO_ALBUM: False},
        )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "confirm_required"}

        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={CONF_MANAGE_PRO_ALBUM: True},
        )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"][CONF_REFRESH_INTERVAL] == DEFAULT_REFRESH_INTERVAL
        assert result["data"][CONF_MANAGE_PRO_ALBUM] is True

    async def test_options_flow_can_disable_managed_pro_album(self, hass: HomeAssistant):
        """Test managed Pro album mode can be turned off."""
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Pro Display",
            data={"host": DEVICE_HOST, "name": "Pro Display"},
            options={
                CONF_REFRESH_INTERVAL: DEFAULT_REFRESH_INTERVAL,
                CONF_MANAGE_PRO_ALBUM: True,
            },
        )
        entry.add_to_hass(hass)

        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={"action": "disable_pro_managed_album"},
        )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"][CONF_REFRESH_INTERVAL] == DEFAULT_REFRESH_INTERVAL
        assert result["data"][CONF_MANAGE_PRO_ALBUM] is False

    async def test_reset_defaults_preserves_managed_pro_album(self, hass: HomeAssistant):
        """Test resetting screens does not undo the destructive-album opt-in."""
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Pro Display",
            data={"host": DEVICE_HOST, "name": "Pro Display"},
            options={CONF_MANAGE_PRO_ALBUM: True},
        )
        entry.add_to_hass(hass)

        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={"action": "reset_defaults"},
        )
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={"confirm": True},
        )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"][CONF_MANAGE_PRO_ALBUM] is True
        assert result["data"][CONF_JPEG_QUALITY] == DEFAULT_JPEG_QUALITY
        assert result["data"][CONF_DISPLAY_ROTATION] == DEFAULT_DISPLAY_ROTATION


class TestDefaultOptions:
    """Test default options generation."""

    def test_get_default_options(self):
        """Test default options are properly structured."""
        flow = GeekMagicConfigFlow()
        defaults = flow._get_default_options()

        assert CONF_REFRESH_INTERVAL in defaults
        assert defaults[CONF_REFRESH_INTERVAL] == DEFAULT_REFRESH_INTERVAL
        assert CONF_SCREEN_CYCLE_INTERVAL in defaults
        assert defaults[CONF_SCREEN_CYCLE_INTERVAL] == DEFAULT_SCREEN_CYCLE_INTERVAL
        assert CONF_SCREENS in defaults
        assert len(defaults[CONF_SCREENS]) == 1
        assert defaults[CONF_SCREENS][0]["name"] == "Screen 1"
        assert defaults[CONF_SCREENS][0][CONF_LAYOUT] == LAYOUT_GRID_2X2
        assert len(defaults[CONF_SCREENS][0][CONF_WIDGETS]) == 1
        assert defaults[CONF_SCREENS][0][CONF_WIDGETS][0]["type"] == "clock"
