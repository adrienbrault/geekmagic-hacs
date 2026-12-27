"""Tests for GeekMagic entity implementations."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.geekmagic.const import (
    CONF_SCREEN_CYCLE_INTERVAL,
)


@pytest.fixture
def mock_coordinator():
    """Create a mock coordinator for entity tests."""
    coordinator = MagicMock()
    coordinator.options = {}
    coordinator.entry = MagicMock()
    coordinator.entry.options = {}
    coordinator.entry.entry_id = "test_entry_123"
    coordinator.get_store = MagicMock(return_value=None)
    coordinator.display_mode = "custom"
    coordinator.builtin_theme = 0
    coordinator.current_screen = 0
    coordinator.device = MagicMock()
    coordinator.device.builtin_modes = {
        "Weather Clock Today": 1,
        "Weather Forecast": 2,
    }
    coordinator.device.set_theme = AsyncMock()
    coordinator.set_display_mode = MagicMock()
    coordinator.async_set_builtin_mode = AsyncMock()
    coordinator.async_request_refresh = AsyncMock()
    coordinator.async_refresh_display = AsyncMock()
    coordinator.async_show_view_index = AsyncMock()
    coordinator.view_selection_serial = 0
    coordinator.device_cycle_interval = 0
    return coordinator


@pytest.fixture
def mock_hass():
    """Create a mock Home Assistant instance."""
    hass = MagicMock()
    hass.config_entries = MagicMock()
    hass.config_entries.async_update_entry = MagicMock()
    return hass


class TestDisplaySelectCoordinatorUpdate:
    """Tests for Display select entity _handle_coordinator_update behavior."""

    def test_state_written_on_first_update(self, mock_coordinator):
        """Test that state is written on first coordinator update (initialization)."""
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        select = GeekMagicDisplaySelect(mock_coordinator)
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)

        # First update - should write state
        select._handle_coordinator_update()

        write_state.assert_called_once()
        assert select._last_options is not None

    def test_state_written_when_options_change(self, mock_coordinator):
        """Test that state is written when options change (views added/removed)."""
        from custom_components.geekmagic.entities.select import (
            GeekMagicDisplaySelect,
        )

        select = GeekMagicDisplaySelect(mock_coordinator)
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)

        # First update - sets initial options
        select._handle_coordinator_update()
        initial_call_count = write_state.call_count
        assert select._last_options is not None
        initial_options = select._last_options.copy()

        # Simulate adding a new view by mocking get_store
        mock_store = MagicMock()
        mock_store.get_view = MagicMock(return_value={"name": "New View"})
        mock_coordinator.get_store = MagicMock(return_value=mock_store)
        mock_coordinator.options = {"assigned_views": ["view_1"]}

        # Second update with different options - should write state
        select._handle_coordinator_update()

        assert write_state.call_count == initial_call_count + 1
        assert select._last_options != initial_options

    def test_state_not_written_during_cycling(self, mock_coordinator):
        """Test that state is NOT written when only current_screen changes (cycling)."""
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        select = GeekMagicDisplaySelect(mock_coordinator)
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)

        # First update
        select._handle_coordinator_update()
        initial_call_count = write_state.call_count

        # Simulate cycling - current_screen changes but options stay the same
        mock_coordinator.current_screen = 1

        # Second update - options unchanged, should NOT write state
        select._handle_coordinator_update()

        # Call count should not have increased
        assert write_state.call_count == initial_call_count

    def test_state_not_written_on_multiple_cycling_updates(self, mock_coordinator):
        """Test that repeated cycling updates don't trigger state writes."""
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        select = GeekMagicDisplaySelect(mock_coordinator)
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)

        # First update
        select._handle_coordinator_update()
        initial_call_count = write_state.call_count

        # Simulate multiple cycling updates
        for i in range(10):
            mock_coordinator.current_screen = i % 3
            select._handle_coordinator_update()

        # Call count should not have increased despite 10 updates
        assert write_state.call_count == initial_call_count

    def test_state_written_when_leaving_builtin_mode(self, mock_coordinator):
        """View Cycling moving on from a built-in mode updates the select (issue #126).

        Otherwise the select keeps showing the built-in while the device
        shows a custom view again.
        """
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        mock_store = MagicMock()
        mock_store.get_view = MagicMock(side_effect=lambda view_id: {"name": view_id.title()})
        mock_coordinator.get_store = MagicMock(return_value=mock_store)
        mock_coordinator.options = {"assigned_views": ["kitchen", "garden"]}
        mock_coordinator.display_mode = "builtin"
        mock_coordinator.builtin_theme = 1
        select = GeekMagicDisplaySelect(mock_coordinator)
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)

        select._handle_coordinator_update()
        assert select.current_option == "Weather Clock Today"
        initial_call_count = write_state.call_count

        # The coordinator auto-cycled out of the built-in mode
        mock_coordinator.display_mode = "custom"
        mock_coordinator.current_screen = 1
        select._handle_coordinator_update()

        assert write_state.call_count == initial_call_count + 1
        assert select.current_option == "Garden"

        # Cycling between custom views afterwards stays silent
        mock_coordinator.current_screen = 0
        select._handle_coordinator_update()
        assert write_state.call_count == initial_call_count + 1

    async def test_state_written_after_user_selection(self, mock_coordinator, mock_hass):
        """Test that state IS written after explicit user selection."""
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        select = GeekMagicDisplaySelect(mock_coordinator)
        select.hass = mock_hass
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)

        # User selects a built-in mode
        await select.async_select_option("Weather Clock Today")

        mock_coordinator.async_set_builtin_mode.assert_awaited_once_with(1)
        # State should be written after user selection
        write_state.assert_called()

    async def test_state_written_after_custom_view_selection(self, mock_coordinator, mock_hass):
        """Test that state is written when user selects a custom view."""
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        # Set up mock store with a custom view
        mock_store = MagicMock()
        mock_store.get_view = MagicMock(return_value={"name": "My Dashboard"})
        mock_coordinator.get_store = MagicMock(return_value=mock_store)
        mock_coordinator.options = {"assigned_views": ["view_1"]}

        select = GeekMagicDisplaySelect(mock_coordinator)
        select.hass = mock_hass
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)

        # User selects the custom view
        await select.async_select_option("My Dashboard")

        # Through the coordinator's one explicit-selection path, by index
        mock_coordinator.async_show_view_index.assert_awaited_once_with(0)
        # State should be written
        write_state.assert_called()

    def test_state_written_when_a_view_is_shown_from_elsewhere(self, mock_coordinator):
        """The panel shows views through the coordinator, not the select.

        Cycling must stay silent (recorder), but an explicit choice made
        elsewhere has to reach the select's state.
        """
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        select = GeekMagicDisplaySelect(mock_coordinator)
        write_state = MagicMock()
        object.__setattr__(select, "async_write_ha_state", write_state)
        select._handle_coordinator_update()
        written = write_state.call_count

        mock_coordinator.current_screen = 1  # cycling: silent
        select._handle_coordinator_update()
        assert write_state.call_count == written

        mock_coordinator.view_selection_serial += 1  # shown on request
        select._handle_coordinator_update()
        assert write_state.call_count == written + 1

    async def test_next_screen_button_reaches_the_select(self, hass):
        """Next/Previous Screen is an explicit choice, not cycling.

        The button moves the coordinator's screen, so the select has to
        report the view now on screen; without a bump of
        ``view_selection_serial`` it kept naming the one just left.
        """
        from custom_components.geekmagic.const import CONF_WIDGETS
        from custom_components.geekmagic.coordinator import GeekMagicCoordinator
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect
        from custom_components.geekmagic.runtime import STORE_KEY

        views = {
            "view_kitchen": {"name": "Kitchen", CONF_WIDGETS: []},
            "view_garden": {"name": "Garden", CONF_WIDGETS: []},
        }
        store = MagicMock()
        store.get_view = MagicMock(side_effect=views.get)
        hass.data[STORE_KEY] = store
        options = {"assigned_views": list(views)}
        entry = MagicMock()
        entry.entry_id = "entry"
        entry.title = "Display"
        entry.options = options
        device = MagicMock()
        coordinator = GeekMagicCoordinator(hass, device, options, entry)
        # ``DataUpdateCoordinator.__init__`` re-resolves config_entry from the
        # setup context, so set it here as setup does.
        coordinator.config_entry = entry
        coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

        select = GeekMagicDisplaySelect(coordinator)
        written = []
        object.__setattr__(
            select, "async_write_ha_state", lambda: written.append(select.current_option)
        )

        select._handle_coordinator_update()
        await coordinator.async_next_screen()
        select._handle_coordinator_update()

        assert written == ["Kitchen", "Garden"]

    def test_unknown_builtin_theme_returns_none(self, mock_coordinator):
        """Unknown built-in theme IDs return None instead of stale 'Clock'."""
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        mock_coordinator.display_mode = "builtin"
        mock_coordinator.builtin_theme = 99
        select = GeekMagicDisplaySelect(mock_coordinator)

        assert select.current_option is None

    def test_custom_mode_without_views_returns_none(self, mock_coordinator):
        """Custom mode with no assigned views returns None instead of stale 'Clock'."""
        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        mock_coordinator.display_mode = "custom"
        mock_coordinator.options = {}
        select = GeekMagicDisplaySelect(mock_coordinator)

        assert select.current_option is None


class TestViewCyclingSwitchIsOn:
    """Tests for ViewCyclingSwitch is_on property."""

    def test_is_on_returns_true_when_interval_greater_than_zero(self, mock_coordinator):
        """Test is_on returns True when CONF_SCREEN_CYCLE_INTERVAL > 0."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 30}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)

        assert switch.is_on is True

    def test_is_on_returns_false_when_interval_is_zero(self, mock_coordinator):
        """Test is_on returns False when CONF_SCREEN_CYCLE_INTERVAL == 0."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)

        assert switch.is_on is False

    def test_is_on_returns_false_when_interval_not_set(self, mock_coordinator):
        """Test is_on returns False when interval is not configured (defaults to 0)."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)

        assert switch.is_on is False


class TestViewCyclingSwitchTurnOn:
    """Tests for ViewCyclingSwitch async_turn_on."""

    async def test_turn_on_sets_default_interval_when_no_previous(
        self, mock_coordinator, mock_hass
    ):
        """Test async_turn_on sets interval to default (30) when no previous interval."""
        from custom_components.geekmagic.entities.switch import (
            DEFAULT_CYCLE_ON_INTERVAL,
            GeekMagicViewCyclingSwitch,
        )

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass

        await switch.async_turn_on()

        # Should update entry with default interval
        mock_hass.config_entries.async_update_entry.assert_called_once()
        call_kwargs = mock_hass.config_entries.async_update_entry.call_args
        new_options = call_kwargs.kwargs.get("options") or call_kwargs[1].get("options")
        assert new_options[CONF_SCREEN_CYCLE_INTERVAL] == DEFAULT_CYCLE_ON_INTERVAL

    async def test_turn_on_restores_previous_interval(self, mock_coordinator, mock_hass):
        """Test async_turn_on restores previous interval after turn_off/turn_on cycle."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        # Start with cycling enabled at 45 seconds
        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 45}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 45}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass

        # Turn off - should store 45
        await switch.async_turn_off()

        # Update mock to reflect the turn off
        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_hass.config_entries.async_update_entry.reset_mock()

        # Turn on - should restore 45
        await switch.async_turn_on()

        call_kwargs = mock_hass.config_entries.async_update_entry.call_args
        new_options = call_kwargs.kwargs.get("options") or call_kwargs[1].get("options")
        assert new_options[CONF_SCREEN_CYCLE_INTERVAL] == 45

    async def test_turn_on_is_noop_when_already_on(self, mock_coordinator, mock_hass):
        """Test async_turn_on is no-op when already on."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 30}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 30}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass

        await switch.async_turn_on()

        # Should not call update_entry since already on
        mock_hass.config_entries.async_update_entry.assert_not_called()


class TestViewCyclingSwitchTurnOff:
    """Tests for ViewCyclingSwitch async_turn_off."""

    async def test_turn_off_sets_interval_to_zero(self, mock_coordinator, mock_hass):
        """Test async_turn_off sets interval to 0 and stores previous value."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 60}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 60}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass

        await switch.async_turn_off()

        # Should update entry with interval = 0
        mock_hass.config_entries.async_update_entry.assert_called_once()
        call_kwargs = mock_hass.config_entries.async_update_entry.call_args
        new_options = call_kwargs.kwargs.get("options") or call_kwargs[1].get("options")
        assert new_options[CONF_SCREEN_CYCLE_INTERVAL] == 0

        # Should store previous interval
        assert switch._last_interval == 60

    async def test_turn_off_is_noop_when_already_off(self, mock_coordinator, mock_hass):
        """Test async_turn_off is no-op when already off."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass

        await switch.async_turn_off()

        # Should not call update_entry since already off
        mock_hass.config_entries.async_update_entry.assert_not_called()


class TestViewCyclingSwitchLastInterval:
    """Tests for keeping the last interval across a zero and a restart."""

    async def _run_added_to_hass(self, switch, extra_data):
        """Run async_added_to_hass with the base chain and store stubbed."""
        from unittest.mock import patch

        from homeassistant.helpers.update_coordinator import CoordinatorEntity

        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        with (
            patch.object(CoordinatorEntity, "async_added_to_hass", new_callable=AsyncMock),
            patch.object(
                GeekMagicViewCyclingSwitch,
                "async_get_last_extra_data",
                new_callable=AsyncMock,
                return_value=extra_data,
            ),
        ):
            await switch.async_added_to_hass()

    async def test_remembers_the_interval_when_the_number_entity_zeroes_it(
        self, mock_coordinator, mock_hass
    ):
        """Test the interval survives being zeroed by the number entity.

        Setting View Cycle Interval to 0 turns cycling off without touching
        the switch, so only a coordinator update can remember the value.
        """
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 300}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 300}

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass
        object.__setattr__(switch, "async_write_ha_state", MagicMock())

        switch._handle_coordinator_update()

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        switch._handle_coordinator_update()

        await switch.async_turn_on()

        call_kwargs = mock_hass.config_entries.async_update_entry.call_args
        new_options = call_kwargs.kwargs.get("options") or call_kwargs[1].get("options")
        assert new_options[CONF_SCREEN_CYCLE_INTERVAL] == 300

    def test_stores_the_last_interval_for_the_next_start(self, mock_coordinator):
        """Test the last interval is written to the restore-state store."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 900}
        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        object.__setattr__(switch, "async_write_ha_state", MagicMock())

        switch._handle_coordinator_update()

        assert switch.extra_restore_state_data.as_dict() == {"interval": 900}

    async def test_restores_the_interval_after_a_restart(self, mock_coordinator, mock_hass):
        """Test a restart between off and on keeps the user's interval."""
        from homeassistant.helpers.restore_state import RestoredExtraData

        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        # Cycling was turned off (so the option is 0) at a 900s interval.
        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass

        await self._run_added_to_hass(switch, RestoredExtraData({"interval": 900}))
        await switch.async_turn_on()

        call_kwargs = mock_hass.config_entries.async_update_entry.call_args
        new_options = call_kwargs.kwargs.get("options") or call_kwargs[1].get("options")
        assert new_options[CONF_SCREEN_CYCLE_INTERVAL] == 900

    async def test_restart_falls_back_when_nothing_usable_is_stored(
        self, mock_coordinator, mock_hass
    ):
        """Test a missing or nonsensical stored interval keeps the default."""
        from homeassistant.helpers.restore_state import RestoredExtraData

        from custom_components.geekmagic.entities.switch import (
            DEFAULT_CYCLE_ON_INTERVAL,
            GeekMagicViewCyclingSwitch,
        )

        for stored in (None, RestoredExtraData({}), RestoredExtraData({"interval": 0})):
            mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
            mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
            switch = GeekMagicViewCyclingSwitch(mock_coordinator)
            switch.hass = mock_hass
            mock_hass.config_entries.async_update_entry.reset_mock()

            await self._run_added_to_hass(switch, stored)
            await switch.async_turn_on()

            call_kwargs = mock_hass.config_entries.async_update_entry.call_args
            new_options = call_kwargs.kwargs.get("options") or call_kwargs[1].get("options")
            assert new_options[CONF_SCREEN_CYCLE_INTERVAL] == DEFAULT_CYCLE_ON_INTERVAL

    async def test_the_running_interval_wins_over_the_stored_one(self, mock_coordinator, mock_hass):
        """Test a stored interval cannot resurrect an older value.

        The display is cycling at 60s and the store still says 900: a restart
        while cycling must not bring the stale value back.
        """
        from homeassistant.helpers.restore_state import RestoredExtraData

        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 60}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 60}
        switch = GeekMagicViewCyclingSwitch(mock_coordinator)
        switch.hass = mock_hass

        await self._run_added_to_hass(switch, RestoredExtraData({"interval": 900}))
        await switch.async_turn_off()
        mock_coordinator.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_coordinator.entry.options = {CONF_SCREEN_CYCLE_INTERVAL: 0}
        mock_hass.config_entries.async_update_entry.reset_mock()

        await switch.async_turn_on()

        call_kwargs = mock_hass.config_entries.async_update_entry.call_args
        new_options = call_kwargs.kwargs.get("options") or call_kwargs[1].get("options")
        assert new_options[CONF_SCREEN_CYCLE_INTERVAL] == 60


class TestViewCyclingSwitchAttributes:
    """Tests for ViewCyclingSwitch entity attributes."""

    def test_switch_has_correct_name(self, mock_coordinator):
        """Test switch entity has correct name."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)

        assert switch._attr_name == "View Cycling"

    def test_switch_has_correct_icon(self, mock_coordinator):
        """Test switch entity has correct icon."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)

        assert switch._attr_icon == "mdi:view-carousel"

    def test_switch_has_unique_id(self, mock_coordinator):
        """Test switch entity has unique ID based on entry."""
        from custom_components.geekmagic.entities.switch import GeekMagicViewCyclingSwitch

        switch = GeekMagicViewCyclingSwitch(mock_coordinator)

        assert switch._attr_unique_id == "test_entry_123_view_cycling"


class TestActiveSwitchIsOn:
    """Tests for ActiveSwitch is_on property."""

    def test_is_on_true_when_not_paused(self, mock_coordinator):
        """Test is_on returns True when coordinator is not paused (default)."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator.is_active = True
        switch = GeekMagicActiveSwitch(mock_coordinator)

        assert switch.is_on is True

    def test_is_on_false_when_paused(self, mock_coordinator):
        """Test is_on returns False when coordinator is paused."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator.is_active = False
        switch = GeekMagicActiveSwitch(mock_coordinator)

        assert switch.is_on is False


class TestActiveSwitchTurnOff:
    """Tests for ActiveSwitch async_turn_off."""

    async def test_turn_off_calls_set_active_false(self, mock_coordinator):
        """Test async_turn_off calls coordinator.async_set_active(False)."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator._paused = False
        mock_coordinator.async_set_active = AsyncMock()

        switch = GeekMagicActiveSwitch(mock_coordinator)
        await switch.async_turn_off()

        mock_coordinator.async_set_active.assert_called_once_with(False)


class TestActiveSwitchTurnOn:
    """Tests for ActiveSwitch async_turn_on."""

    async def test_turn_on_calls_set_active_true(self, mock_coordinator):
        """Test async_turn_on calls coordinator.async_set_active(True)."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator._paused = True
        mock_coordinator.async_set_active = AsyncMock()

        switch = GeekMagicActiveSwitch(mock_coordinator)
        await switch.async_turn_on()

        mock_coordinator.async_set_active.assert_called_once_with(True)


class TestActiveSwitchRestore:
    """Tests for ActiveSwitch state restoration after an HA restart (issue #177)."""

    async def _run_added_to_hass(self, switch, last_state):
        """Run async_added_to_hass with the base chain and last state stubbed."""
        from unittest.mock import patch

        from homeassistant.helpers.update_coordinator import CoordinatorEntity

        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        with (
            patch.object(CoordinatorEntity, "async_added_to_hass", new_callable=AsyncMock),
            patch.object(
                GeekMagicActiveSwitch,
                "async_get_last_state",
                new_callable=AsyncMock,
                return_value=last_state,
            ),
        ):
            await switch.async_added_to_hass()

    async def test_restores_paused_state_after_restart(self, mock_coordinator):
        """Test a previously-off switch re-pauses the coordinator on startup."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator.is_active = True
        mock_coordinator.async_restore_paused = MagicMock()
        switch = GeekMagicActiveSwitch(mock_coordinator)

        last_state = MagicMock()
        last_state.state = "off"
        await self._run_added_to_hass(switch, last_state)

        mock_coordinator.async_restore_paused.assert_called_once()

    async def test_does_not_pause_when_last_state_on(self, mock_coordinator):
        """Test a previously-on switch leaves the coordinator active."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator.is_active = True
        mock_coordinator.async_restore_paused = MagicMock()
        switch = GeekMagicActiveSwitch(mock_coordinator)

        last_state = MagicMock()
        last_state.state = "on"
        await self._run_added_to_hass(switch, last_state)

        mock_coordinator.async_restore_paused.assert_not_called()

    async def test_does_not_pause_without_last_state(self, mock_coordinator):
        """Test first-ever startup (no stored state) leaves the coordinator active."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator.is_active = True
        mock_coordinator.async_restore_paused = MagicMock()
        switch = GeekMagicActiveSwitch(mock_coordinator)

        await self._run_added_to_hass(switch, None)

        mock_coordinator.async_restore_paused.assert_not_called()

    async def test_does_not_pause_when_already_paused(self, mock_coordinator):
        """Test restore is a no-op when the coordinator is already paused."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        mock_coordinator.is_active = False
        mock_coordinator.async_restore_paused = MagicMock()
        switch = GeekMagicActiveSwitch(mock_coordinator)

        last_state = MagicMock()
        last_state.state = "off"
        await self._run_added_to_hass(switch, last_state)

        mock_coordinator.async_restore_paused.assert_not_called()


class TestActiveSwitchAttributes:
    """Tests for ActiveSwitch entity attributes."""

    def test_switch_has_correct_name(self, mock_coordinator):
        """Test active switch has name 'Active'."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        switch = GeekMagicActiveSwitch(mock_coordinator)

        assert switch._attr_name == "Active"

    def test_switch_has_correct_icon(self, mock_coordinator):
        """Test active switch has monitor icon."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        switch = GeekMagicActiveSwitch(mock_coordinator)

        assert switch._attr_icon == "mdi:monitor"

    def test_switch_has_unique_id(self, mock_coordinator):
        """Test active switch has unique ID."""
        from custom_components.geekmagic.entities.switch import GeekMagicActiveSwitch

        switch = GeekMagicActiveSwitch(mock_coordinator)

        assert switch._attr_unique_id == "test_entry_123_active"


class TestStatusSensorAttributes:
    """Tests for the status sensor's recorded attributes (issue #208)."""

    def test_attributes_stable_across_refreshes(self, mock_coordinator):
        """Screen cycling and device polls must not change the attributes.

        Any attribute that moves between refreshes makes the recorder
        store a new state row on every update.
        """
        from custom_components.geekmagic.entities.sensor import GeekMagicStatusSensor
        from custom_components.geekmagic.models import DeviceState

        mock_coordinator.device.host = "192.168.1.50"
        mock_coordinator.options = {"refresh_interval": 10, "assigned_views": ["a", "b"]}
        sensor = GeekMagicStatusSensor(mock_coordinator)

        mock_coordinator.current_screen = 0
        mock_coordinator.device_state = DeviceState(
            theme=4, brightness=40, current_image="/image/dashboard.jpg"
        )
        before = sensor.extra_state_attributes

        mock_coordinator.current_screen = 1
        mock_coordinator.device_state = DeviceState(
            theme=3, brightness=55, current_image="/image/dashboard.gif"
        )
        after = sensor.extra_state_attributes

        assert (
            before
            == after
            == {
                "host": "192.168.1.50",
                "refresh_interval": 10,
                "assigned_views": 2,
            }
        )


class _NoItemAssignmentDeviceInfo(dict):
    """DeviceInfo stand-in that fails on item assignment after construction.

    Home Assistant 2026.12 turned DeviceInfo into a dataclass and deprecated
    setting its keys afterwards (``DeviceInfo["sw_version"] = ...``).
    """

    def __setitem__(self, key, value):
        raise AssertionError(f"DeviceInfo[{key!r}] set after construction")


class TestEntityDeviceInfo:
    """Tests for the device info shared by all GeekMagic entities."""

    @pytest.fixture
    def entity(self, mock_coordinator, monkeypatch):
        """Create a base entity whose DeviceInfo rejects item assignment."""
        from custom_components.geekmagic.entities import base

        monkeypatch.setattr(base, "DeviceInfo", _NoItemAssignmentDeviceInfo)
        mock_coordinator.entry.title = "Desk Display"
        mock_coordinator.device.capabilities = None
        mock_coordinator.device.model_name = "SmallTV Ultra"
        return base.GeekMagicEntity(mock_coordinator, "test")

    def test_firmware_version_passed_to_device_info(self, entity, mock_coordinator):
        """The firmware version is given when DeviceInfo is built."""
        mock_coordinator.device.firmware_version = "Ultra-V9.0.40"

        device_info = entity.device_info

        assert device_info["sw_version"] == "Ultra-V9.0.40"
        assert device_info["model"] == "SmallTV Ultra"

    def test_no_sw_version_without_firmware_version(self, entity, mock_coordinator):
        """An unknown firmware version leaves sw_version out."""
        mock_coordinator.device.firmware_version = None

        assert "sw_version" not in entity.device_info
