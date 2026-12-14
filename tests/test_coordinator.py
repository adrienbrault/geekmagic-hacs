"""Tests for GeekMagic coordinator multi-screen support."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.geekmagic.const import (
    BACKOFF_LOG_INTERVAL,
    CONF_DISPLAY_ROTATION,
    CONF_ENABLE_ANIMATIONS,
    CONF_JPEG_QUALITY,
    CONF_LAYOUT,
    CONF_MANAGE_PRO_ALBUM,
    CONF_REFRESH_INTERVAL,
    CONF_SCREEN_CYCLE_INTERVAL,
    CONF_SCREENS,
    CONF_WIDGETS,
    DEFAULT_JPEG_QUALITY,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
    FORCED_REPUSH_INTERVAL,
    LAYOUT_GRID_2X2,
    LAYOUT_SPLIT_H,
    MAX_BACKOFF_MULTIPLIER,
    MODEL_PRO,
)
from custom_components.geekmagic.coordinator import CONF_ASSIGNED_VIEWS, GeekMagicCoordinator
from custom_components.geekmagic.device import (
    ConnectionResult,
    DeviceState,
    GeekMagicDevice,
    RenderedDashboardRequest,
)
from custom_components.geekmagic.profiles import (
    StockProProfile,
    StockUltraProfile,
    WeatherClockLegacyProfile,
)

from .test_profiles import FakeTransport


@pytest.fixture
def coordinator_device():
    """Create mock GeekMagic device for coordinator tests."""
    device = MagicMock()
    device.display_rendered_dashboard = AsyncMock()
    device.set_brightness = AsyncMock()
    return device


@pytest.fixture
def old_format_options():
    """Create old single-screen format options."""
    return {
        CONF_REFRESH_INTERVAL: 15,
        CONF_LAYOUT: LAYOUT_GRID_2X2,
        CONF_WIDGETS: [{"type": "clock", "slot": 0}],
    }


@pytest.fixture
def new_format_options():
    """Create new multi-screen format options."""
    return {
        CONF_REFRESH_INTERVAL: 10,
        CONF_SCREEN_CYCLE_INTERVAL: 30,
        CONF_SCREENS: [
            {
                "name": "Dashboard",
                CONF_LAYOUT: LAYOUT_GRID_2X2,
                CONF_WIDGETS: [{"type": "clock", "slot": 0}],
            },
            {
                "name": "Media",
                CONF_LAYOUT: LAYOUT_SPLIT_H,
                CONF_WIDGETS: [{"type": "clock", "slot": 0}],
            },
        ],
    }


class TestCoordinatorMigration:
    """Test options migration."""

    def test_migrate_old_format(self, hass, coordinator_device, old_format_options):
        """Test migrating old single-screen format."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, old_format_options)

        assert CONF_SCREENS in coordinator.options
        assert len(coordinator.options[CONF_SCREENS]) == 1
        assert coordinator.options[CONF_SCREENS][0][CONF_LAYOUT] == LAYOUT_GRID_2X2
        assert coordinator.options[CONF_REFRESH_INTERVAL] == 15

    def test_already_migrated(self, hass, coordinator_device, new_format_options):
        """Test that already-migrated options are unchanged."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)

        assert coordinator.options[CONF_SCREEN_CYCLE_INTERVAL] == 30
        assert len(coordinator.options[CONF_SCREENS]) == 2

    def test_migrate_keeps_options_unrelated_to_the_layout(
        self, hass, coordinator_device, old_format_options
    ):
        """A legacy entry keeps brightness, cycle, animations, quality, rotation."""
        options = {
            **old_format_options,
            CONF_SCREEN_CYCLE_INTERVAL: 45,
            CONF_ENABLE_ANIMATIONS: True,
            CONF_JPEG_QUALITY: 80,
            CONF_DISPLAY_ROTATION: 90,
            "brightness": 25,
        }

        coordinator = GeekMagicCoordinator(hass, coordinator_device, options)

        assert len(coordinator.options[CONF_SCREENS]) == 1
        assert coordinator.options[CONF_SCREEN_CYCLE_INTERVAL] == 45
        assert coordinator.options[CONF_ENABLE_ANIMATIONS] is True
        assert coordinator.options[CONF_JPEG_QUALITY] == 80
        assert coordinator.options[CONF_DISPLAY_ROTATION] == 90
        assert coordinator.options["brightness"] == 25

    def test_migrate_fills_missing_options_with_defaults(
        self, hass, coordinator_device, old_format_options
    ):
        """A legacy entry that never saved those options gets the defaults."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, old_format_options)

        assert coordinator.options[CONF_SCREEN_CYCLE_INTERVAL] == DEFAULT_SCREEN_CYCLE_INTERVAL
        assert (
            coordinator.options.get(CONF_JPEG_QUALITY, DEFAULT_JPEG_QUALITY) == DEFAULT_JPEG_QUALITY
        )

    def test_migrate_keeps_assigned_views_without_screens(self, hass, coordinator_device):
        """Assigning views to a legacy entry must not be undone by a reload."""
        options = {
            CONF_REFRESH_INTERVAL: 20,
            CONF_ASSIGNED_VIEWS: ["view_a", "view_b"],
        }

        coordinator = GeekMagicCoordinator(hass, coordinator_device, options)

        assert coordinator.options[CONF_ASSIGNED_VIEWS] == ["view_a", "view_b"]
        assert coordinator.options[CONF_REFRESH_INTERVAL] == 20
        assert CONF_SCREENS not in coordinator.options

    def test_update_options_keeps_legacy_settings(self, hass, coordinator_device):
        """The options listener re-migrates the raw entry options on every save."""
        saved = {
            CONF_REFRESH_INTERVAL: 15,
            CONF_SCREEN_CYCLE_INTERVAL: 60,
            CONF_JPEG_QUALITY: 75,
            CONF_DISPLAY_ROTATION: 180,
            CONF_ENABLE_ANIMATIONS: True,
            "brightness": 40,
            CONF_LAYOUT: LAYOUT_GRID_2X2,
            CONF_WIDGETS: [{"type": "clock", "slot": 0}],
        }
        coordinator = GeekMagicCoordinator(hass, coordinator_device, saved)

        coordinator.update_options(saved)

        assert coordinator.options[CONF_SCREEN_CYCLE_INTERVAL] == 60
        assert coordinator.options[CONF_JPEG_QUALITY] == 75
        assert coordinator.options[CONF_DISPLAY_ROTATION] == 180
        assert coordinator.options[CONF_ENABLE_ANIMATIONS] is True
        assert coordinator.options["brightness"] == 40


class TestCoordinatorMultiScreen:
    """Test multi-screen functionality."""

    def test_screen_count(self, hass, coordinator_device, new_format_options):
        """Test screen count property."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        assert coordinator.screen_count == 2

    def test_current_screen_initial(self, hass, coordinator_device, new_format_options):
        """Test initial current screen is 0."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        assert coordinator.current_screen == 0

    def test_current_screen_name(self, hass, coordinator_device, new_format_options):
        """Test current screen name property."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        assert coordinator.current_screen_name == "Dashboard"

    @pytest.mark.asyncio
    async def test_set_screen(self, hass, coordinator_device, new_format_options):
        """Test setting screen by index."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

        await coordinator.async_set_screen(1)
        assert coordinator.current_screen == 1
        assert coordinator.current_screen_name == "Media"

    @pytest.mark.asyncio
    async def test_set_screen_is_an_explicit_selection(
        self, hass, coordinator_device, new_format_options
    ):
        """Next/Previous Screen tells the Display select, like the panel does.

        The select stays silent while View Cycling moves the screen by
        itself, and writes its state only when ``view_selection_serial``
        changes. The next/previous buttons change the screen on request,
        but never bumped the serial, so the entity kept naming the view
        the device had already left.
        """
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]
        serial = coordinator.view_selection_serial
        listeners_updated = MagicMock()
        coordinator.async_update_listeners = listeners_updated  # type: ignore[method-assign]

        await coordinator.async_next_screen()

        assert coordinator.current_screen == 1
        assert coordinator.view_selection_serial == serial + 1
        listeners_updated.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_screen_invalid_index(self, hass, coordinator_device, new_format_options):
        """Test setting invalid screen index is ignored."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

        await coordinator.async_set_screen(10)  # Invalid index
        assert coordinator.current_screen == 0  # Should remain unchanged

    @pytest.mark.asyncio
    async def test_next_screen(self, hass, coordinator_device, new_format_options):
        """Test cycling to next screen."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

        assert coordinator.current_screen == 0
        await coordinator.async_next_screen()
        assert coordinator.current_screen == 1
        await coordinator.async_next_screen()
        assert coordinator.current_screen == 0  # Wraps around

    @pytest.mark.asyncio
    async def test_previous_screen(self, hass, coordinator_device, new_format_options):
        """Test cycling to previous screen."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, new_format_options)
        coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

        assert coordinator.current_screen == 0
        await coordinator.async_previous_screen()
        assert coordinator.current_screen == 1  # Wraps around


class TestCoordinatorUpdateOptions:
    """Test options update functionality."""

    def test_update_options_rebuilds_screens(self, hass, coordinator_device, old_format_options):
        """Test that updating options rebuilds screens."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, old_format_options)
        assert coordinator.screen_count == 1

        # Update to multi-screen
        new_options = {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREEN_CYCLE_INTERVAL: 0,
            CONF_SCREENS: [
                {"name": "Screen 1", CONF_LAYOUT: LAYOUT_GRID_2X2, CONF_WIDGETS: []},
                {"name": "Screen 2", CONF_LAYOUT: LAYOUT_SPLIT_H, CONF_WIDGETS: []},
                {"name": "Screen 3", CONF_LAYOUT: LAYOUT_GRID_2X2, CONF_WIDGETS: []},
            ],
        }
        coordinator.update_options(new_options)

        assert coordinator.screen_count == 3


class TestCoordinatorWidgetRegistration:
    """Test that all widget types are registered."""

    def test_all_widgets_registered(self):
        """Test that all widget types are registered."""
        from custom_components.geekmagic.widgets import WIDGET_CLASSES

        expected_widgets = [
            "attribute_list",
            "camera",
            "candlestick",
            "climate",
            "clock",
            "datetime",
            "entity",
            "media",
            "chart",
            "text",
            "gauge",
            "html",
            "icon",
            "image",
            "progress",
            "multi_progress",
            "multi_entity",
            "radar",
            "status",
            "status_list",
            "weather",
        ]

        for widget_type in expected_widgets:
            assert widget_type in WIDGET_CLASSES, f"Widget {widget_type} not registered"

        assert len(WIDGET_CLASSES) == 21


class MockState:
    """Mock State object with .state attribute for testing."""

    def __init__(self, state_value: str) -> None:
        """Initialize with state value."""
        self.state = state_value


class TestExtractNumericValues:
    """Tests for extract_numeric_values helper function.

    This function handles the minimal_response=True format from Home Assistant's
    recorder, which returns a mix of State objects and dictionaries.
    """

    def test_parse_state_objects(self):
        """Test parsing works with full State objects."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("20.0"),
            MockState("21.5"),
            MockState("22.0"),
        ]

        values = extract_numeric_values(history)

        assert values == [20.0, 21.5, 22.0]

    def test_parse_dict_objects(self):
        """Test parsing works with dictionary objects."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            {"state": "20.0", "last_changed": "2024-01-01T00:00:00Z"},
            {"state": "21.5", "last_changed": "2024-01-01T01:00:00Z"},
            {"state": "22.0", "last_changed": "2024-01-01T02:00:00Z"},
        ]

        values = extract_numeric_values(history)

        assert values == [20.0, 21.5, 22.0]

    def test_parse_mixed_format(self):
        """Test parsing the actual minimal_response=True format.

        This is the critical regression test. When minimal_response=True,
        HA returns State objects for first/last and dicts for intermediate.
        """
        from custom_components.geekmagic.history import extract_numeric_values

        # Simulating exactly what minimal_response=True returns
        history = [
            MockState("20.0"),  # State object (first)
            {"state": "21.5"},  # Dict (middle)
            {"state": "22.0"},  # Dict (middle)
            {"state": "23.0"},  # Dict (middle)
            MockState("24.0"),  # State object (last)
        ]

        values = extract_numeric_values(history)

        # All 5 values should be extracted, not just first/last
        assert values == [20.0, 21.5, 22.0, 23.0, 24.0]
        assert len(values) == 5

    def test_parse_non_numeric_states_skipped(self):
        """Test that unrecognized non-numeric states are silently skipped."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("20.0"),
            MockState("unavailable"),  # Skipped - not numeric or binary
            {"state": "unknown"},  # Skipped - not numeric or binary
            {"state": "22.0"},
            MockState("on"),  # Converted to 1.0 (binary)
            {"state": "23.5"},
        ]

        values = extract_numeric_values(history)

        # Numeric + binary states extracted, unavailable/unknown skipped
        assert values == [20.0, 22.0, 1.0, 23.5]

    def test_parse_empty_list(self):
        """Test that empty list returns empty result."""
        from custom_components.geekmagic.history import extract_numeric_values

        values = extract_numeric_values([])

        assert values == []

    def test_parse_none_state_values(self):
        """Test that None state values are skipped."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("20.0"),
            {"state": None},
            MockState("22.0"),
        ]

        values = extract_numeric_values(history)

        assert values == [20.0, 22.0]

    def test_parse_dict_missing_state_key(self):
        """Test that dicts without 'state' key are skipped."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("20.0"),
            {"last_changed": "2024-01-01T00:00:00Z"},  # Missing 'state'
            {"state": "22.0"},
        ]

        values = extract_numeric_values(history)

        assert values == [20.0, 22.0]

    def test_parse_integer_values(self):
        """Test that integer values are converted to floats."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("20"),
            {"state": "21"},
            MockState("22"),
        ]

        values = extract_numeric_values(history)

        assert values == [20.0, 21.0, 22.0]
        assert all(isinstance(v, float) for v in values)

    def test_parse_binary_on_off_states(self):
        """Test that binary on/off states are converted to 1.0/0.0."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("off"),
            MockState("on"),
            {"state": "off"},
            {"state": "on"},
            MockState("on"),
        ]

        values = extract_numeric_values(history)

        assert values == [0.0, 1.0, 0.0, 1.0, 1.0]

    def test_parse_binary_open_closed_states(self):
        """Test that open/closed states are converted to 1.0/0.0."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("closed"),
            MockState("open"),
            {"state": "closed"},
        ]

        values = extract_numeric_values(history)

        assert values == [0.0, 1.0, 0.0]

    def test_parse_binary_home_states(self):
        """Test that home/not_home states are converted to 1.0/0.0."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("not_home"),
            MockState("home"),
            {"state": "home"},
        ]

        values = extract_numeric_values(history)

        assert values == [0.0, 1.0, 1.0]

    def test_parse_binary_mixed_with_numeric(self):
        """Test that mixed binary and numeric states work together."""
        from custom_components.geekmagic.history import extract_numeric_values

        # This could happen if someone charts a sensor that changed type
        history = [
            MockState("23.5"),
            MockState("on"),
            {"state": "off"},
            {"state": "42.0"},
        ]

        values = extract_numeric_values(history)

        assert values == [23.5, 1.0, 0.0, 42.0]

    def test_parse_binary_case_insensitive(self):
        """Test that binary state matching is case-insensitive."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("ON"),
            MockState("Off"),
            {"state": "OPEN"},
            {"state": "Closed"},
        ]

        values = extract_numeric_values(history)

        assert values == [1.0, 0.0, 1.0, 0.0]

    def test_parse_other_binary_states(self):
        """Test other binary states like locked/unlocked, playing/paused."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("locked"),
            MockState("unlocked"),
            {"state": "playing"},
            {"state": "paused"},
            MockState("active"),
            MockState("idle"),
        ]

        values = extract_numeric_values(history)

        assert values == [0.0, 1.0, 1.0, 0.0, 1.0, 0.0]

    def test_parse_binary_with_unavailable_unknown(self):
        """Test binary states with unavailable/unknown interspersed.

        Real-world scenario: device goes offline, comes back online.
        """
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("locked"),
            MockState("unknown"),  # Device briefly unknown
            MockState("unlocked"),
            {"state": "unavailable"},  # Device went offline
            {"state": "locked"},  # Device came back
            MockState("unavailable"),
            MockState("unlocked"),
        ]

        values = extract_numeric_values(history)

        # unknown/unavailable should be skipped, only valid states kept
        assert values == [0.0, 1.0, 0.0, 1.0]

    def test_parse_all_unavailable(self):
        """Test that all unavailable/unknown returns empty list."""
        from custom_components.geekmagic.history import extract_numeric_values

        history = [
            MockState("unavailable"),
            {"state": "unknown"},
            MockState("unavailable"),
        ]

        values = extract_numeric_values(history)

        assert values == []


class MockTimedState:
    """Mock State object with .state and .last_changed for testing."""

    def __init__(self, state_value: str, last_changed: datetime) -> None:
        """Initialize with a state value and its last_changed timestamp."""
        self.state = state_value
        self.last_changed = last_changed


class TestExtractTimestampedNumericValues:
    """Tests for the extract_timestamped_numeric_values helper."""

    def test_keeps_timestamps_and_values(self):
        """State objects yield (timestamp, value) pairs."""
        from custom_components.geekmagic.history import (
            extract_timestamped_numeric_values,
        )

        base = datetime(2024, 1, 1, tzinfo=UTC)
        history = [
            MockTimedState("20.0", base),
            MockTimedState("21.5", base + timedelta(hours=1)),
        ]

        result = extract_timestamped_numeric_values(history)

        assert result == [
            (base.timestamp(), 20.0),
            ((base + timedelta(hours=1)).timestamp(), 21.5),
        ]

    def test_converts_binary_states(self):
        """on/off states are converted to 1.0/0.0."""
        from custom_components.geekmagic.history import (
            extract_timestamped_numeric_values,
        )

        base = datetime(2024, 1, 1, tzinfo=UTC)
        history = [
            MockTimedState("off", base),
            MockTimedState("on", base + timedelta(hours=1)),
        ]

        result = extract_timestamped_numeric_values(history)

        assert [value for _, value in result] == [0.0, 1.0]

    def test_sorts_by_timestamp(self):
        """Out-of-order states are sorted by timestamp."""
        from custom_components.geekmagic.history import (
            extract_timestamped_numeric_values,
        )

        base = datetime(2024, 1, 1, tzinfo=UTC)
        history = [
            MockTimedState("2.0", base + timedelta(hours=2)),
            MockTimedState("0.0", base),
            MockTimedState("1.0", base + timedelta(hours=1)),
        ]

        result = extract_timestamped_numeric_values(history)

        assert [value for _, value in result] == [0.0, 1.0, 2.0]

    def test_skips_states_without_timestamp(self):
        """States lacking last_changed are skipped."""
        from custom_components.geekmagic.history import (
            extract_timestamped_numeric_values,
        )

        result = extract_timestamped_numeric_values([MockState("20.0")])

        assert result == []


class TestResampleHistory:
    """Tests for resample_history.

    Regression coverage for issue #133: the recorder stores state *changes*,
    not periodic samples, so plotting raw points at even horizontal spacing
    distorts time. resample_history puts history back on an even time axis.
    """

    def test_empty_history(self):
        """No history returns an empty list."""
        from custom_components.geekmagic.history import resample_history

        base = datetime(2024, 1, 1, tzinfo=UTC)
        assert resample_history([], base, base + timedelta(hours=24)) == []

    def test_constant_value_is_flat(self):
        """A single steady value resamples to a flat line."""
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)
        history = [MockTimedState("42.0", start)]

        result = resample_history(history, start, end, buckets=24)

        assert result == [42.0] * 24

    def test_long_flat_period_is_not_collapsed(self):
        """A value held at 0 for most of the window stays flat at 0.

        This is the core of issue #133: power sits at 0 W for hours (one
        recorded point) with a brief spike. The 0 W stretch must occupy
        most of the resampled series, not collapse to a sliver.
        """
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)
        history = [
            MockTimedState("0", start),
            MockTimedState("3000", start + timedelta(hours=12)),
            MockTimedState("0", start + timedelta(hours=12, minutes=15)),
        ]

        result = resample_history(history, start, end, buckets=96)

        assert len(result) == 96
        # The spike lasts 15 min out of a 24 h window; the vast majority of
        # the resampled points must still read 0.
        assert result.count(0.0) >= 94
        # The spike is preserved somewhere in the series.
        assert max(result) > 0

    def test_time_weighted_average_within_bucket(self):
        """A change mid-bucket yields a time-weighted average."""
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=1)
        # Value 0 for the first 45 min, then 100 for the last 15 min.
        history = [
            MockTimedState("0", start),
            MockTimedState("100", start + timedelta(minutes=45)),
        ]

        result = resample_history(history, start, end, buckets=1)

        assert result == [pytest.approx(25.0)]

    def test_binary_history_thresholded(self):
        """Binary history resamples to 0.0/1.0 values only."""
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)
        history = [
            MockTimedState("off", start),
            MockTimedState("on", start + timedelta(hours=12)),
        ]

        result = resample_history(history, start, end, buckets=96)

        assert set(result) <= {0.0, 1.0}
        assert result.count(0.0) == 48
        assert result.count(1.0) == 48

    def test_leading_gap_is_dropped(self):
        """Buckets before the first data point are dropped."""
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)
        # First (and only) data point arrives 6 h into the window.
        history = [MockTimedState("50", start + timedelta(hours=6))]

        result = resample_history(history, start, end, buckets=96)

        # 24 of 96 buckets precede the data point and are dropped.
        assert result == [50.0] * 72

    def test_span_is_the_buckets_kept(self):
        """``hours`` is what the values cover, not the window asked for.

        A template drawing ``history()`` used to guess the span from the
        point count; history starting 6 h into a 24 h window covers 18 h.
        """
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)

        late = resample_history([MockTimedState("50", start + timedelta(hours=6))], start, end)
        full = resample_history([MockTimedState("50", start)], start, end)

        assert late.hours == 18.0
        assert full.hours == 24.0

    def test_span_of_a_short_window_is_rounded(self):
        """A 15 min window's 9.375 s buckets add up without float noise."""
        from custom_components.geekmagic.history import resample_history

        end = datetime(2024, 1, 1, 12, 0, 0, 123456, tzinfo=UTC)
        start = end - timedelta(minutes=15)

        result = resample_history([MockTimedState("1.5", start)], start, end)

        assert result.hours == 0.25

    def test_extremes_are_the_recorded_values_not_the_averages(self):
        """A spike shorter than a bucket is flattened in the line, not in ``max``.

        The reported bug: statistics showed 16.3 to 30.0 while the chart said
        L 19.4 H 26.3, the extremes of the 15-minute averages.
        """
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)
        history = [
            MockTimedState("20", start),
            MockTimedState("30", start + timedelta(hours=12)),
            MockTimedState("20", start + timedelta(hours=12, seconds=1)),
            MockTimedState("16.3", start + timedelta(hours=18)),
            MockTimedState("21", start + timedelta(hours=18, seconds=1)),
        ]

        result = resample_history(history, start, end, buckets=96)

        # Each one-second excursion is 1/900 of its bucket: the line stays
        # between the held values
        assert (min(result), max(result)) == (pytest.approx(20.0), pytest.approx(21.0))
        assert (result.min, result.max) == (16.3, 30.0)

    def test_extremes_count_the_value_carried_in(self):
        """The state at the window start counts; older ones don't."""
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)
        history = [
            MockTimedState("99", start - timedelta(hours=3)),
            MockTimedState("5", start - timedelta(hours=1)),
            MockTimedState("12", start + timedelta(hours=12)),
        ]

        result = resample_history(history, start, end, buckets=96)

        assert (result.min, result.max) == (5.0, 12.0)
        assert result.hours == 24.0

    def test_extremes_ignore_points_after_the_window(self):
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=1)
        history = [
            MockTimedState("10", start),
            MockTimedState("500", end + timedelta(minutes=1)),
        ]

        result = resample_history(history, start, end, buckets=4)

        assert (result.min, result.max) == (10.0, 10.0)

    def test_binary_extremes_keep_a_short_on(self):
        """A door open for a second still says it opened (max 1)."""
        from custom_components.geekmagic.history import resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)
        history = [
            MockTimedState("off", start),
            MockTimedState("on", start + timedelta(hours=5)),
            MockTimedState("off", start + timedelta(hours=5, seconds=1)),
        ]

        result = resample_history(history, start, end, buckets=96)

        assert set(result) == {0.0}
        assert (result.min, result.max) == (0.0, 1.0)

    def test_every_path_returns_a_series(self):
        """Empty, no-data and degenerate windows are Series too."""
        from custom_components.geekmagic.history import Series, resample_history

        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=24)

        empty = resample_history([], start, end)
        after = resample_history([MockTimedState("5", end + timedelta(hours=1))], start, end)
        degenerate = resample_history(
            [MockTimedState("3", start), MockTimedState("7", start)], end, start
        )

        for result in (empty, after):
            assert isinstance(result, Series)
            assert result == []
            assert (result.hours, result.min, result.max) == (0.0, None, None)
        assert isinstance(degenerate, Series)
        assert degenerate == [3.0, 7.0]
        assert (degenerate.hours, degenerate.min, degenerate.max) == (0.0, 3.0, 7.0)


class TestSeries:
    """The history series stays a plain list to everything but its readers."""

    def test_is_a_list(self):
        import pickle

        from custom_components.geekmagic.history import Series

        series = Series([1.0, 2.0, 3.0], hours=0.75, min=0.5, max=4.0)

        assert series == [1.0, 2.0, 3.0]
        assert len(series) == 3
        assert series[-1] == 3.0
        assert series[:2] == [1.0, 2.0]
        restored = pickle.loads(pickle.dumps(series))  # noqa: S301
        assert restored == series
        assert (restored.hours, restored.min, restored.max) == (0.75, 0.5, 4.0)

    def test_copy_keeps_span_and_extremes(self):
        from custom_components.geekmagic.history import Series

        series = Series([1.0, 2.0], hours=0.5, min=0.0, max=9.0)
        copy = series.copy()
        copy.append(5.0)

        assert isinstance(copy, Series)
        assert (copy.hours, copy.min, copy.max) == (0.5, 0.0, 9.0)
        assert series == [1.0, 2.0]

    def test_series_range_prefers_true_extremes(self):
        from custom_components.geekmagic.history import Series, series_range

        assert series_range(Series([2.0, 3.0], hours=1, min=1.0, max=8.0)) == (1.0, 8.0)
        # No extremes recorded, or a plain list: the values' own
        assert series_range(Series([2.0, 3.0])) == (2.0, 3.0)
        assert series_range([4.0, 1.0, 2.0]) == (1.0, 4.0)


class TestCoordinatorBackoff:
    """Test exponential backoff for offline device handling.

    Issue #36: Excessive logging when device goes offline.
    These tests verify the backoff mechanism reduces retry frequency
    and log spam when a device is unreachable.
    """

    @pytest.fixture
    def backoff_device(self):
        """Create mock device with test_connection support."""
        device = MagicMock()
        device.host = "192.168.1.100"
        device.model = "unknown"
        device.display_rendered_dashboard = AsyncMock()
        device.set_brightness = AsyncMock()
        device.get_brightness = AsyncMock(return_value=50)
        device.get_state = AsyncMock(return_value=None)
        device.get_space = AsyncMock(return_value=None)
        device.test_connection = AsyncMock(
            return_value=ConnectionResult(success=True, error="none", message="OK")
        )
        device.is_builtin_theme = MagicMock(return_value=False)
        device.set_theme_custom = AsyncMock()
        return device

    @pytest.fixture
    def simple_options(self):
        """Create simple single-screen options."""
        return {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        }

    def test_initial_state_no_backoff(self, hass, backoff_device, simple_options):
        """Test that coordinator starts with no backoff state."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        assert coordinator._consecutive_failures == 0
        assert coordinator._device_offline is False
        assert coordinator._base_update_interval == 10
        assert coordinator.update_interval == timedelta(seconds=10)

    def test_apply_backoff_exponential(self, hass, backoff_device, simple_options):
        """Test that backoff increases exponentially."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Simulate failures and check backoff progression
        # Failure 1: multiplier = 2^1 = 2
        coordinator._consecutive_failures = 1
        coordinator._apply_backoff()
        assert coordinator.update_interval == timedelta(seconds=20)

        # Failure 2: multiplier = 2^2 = 4
        coordinator._consecutive_failures = 2
        coordinator._apply_backoff()
        assert coordinator.update_interval == timedelta(seconds=40)

        # Failure 3: multiplier = 2^3 = 8
        coordinator._consecutive_failures = 3
        coordinator._apply_backoff()
        assert coordinator.update_interval == timedelta(seconds=80)

        # Failure 4: multiplier = 2^4 = 16
        coordinator._consecutive_failures = 4
        coordinator._apply_backoff()
        assert coordinator.update_interval == timedelta(seconds=160)

    def test_apply_backoff_capped_at_max(self, hass, backoff_device, simple_options):
        """Test that backoff is capped at MAX_BACKOFF_MULTIPLIER."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Simulate many failures - should be capped at max
        coordinator._consecutive_failures = 100
        coordinator._apply_backoff()

        expected_interval = DEFAULT_REFRESH_INTERVAL * MAX_BACKOFF_MULTIPLIER
        assert coordinator.update_interval == timedelta(seconds=expected_interval)

    def test_reset_backoff(self, hass, backoff_device, simple_options):
        """Test that reset_backoff restores normal state."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Set up backoff state
        coordinator._consecutive_failures = 5
        coordinator._device_offline = True
        coordinator._apply_backoff()
        assert coordinator.update_interval != timedelta(seconds=10)

        # Reset backoff
        coordinator._reset_backoff()

        assert coordinator._consecutive_failures == 0
        assert coordinator._device_offline is False
        assert coordinator.update_interval == timedelta(seconds=10)

    @patch("custom_components.geekmagic.coordinator._LOGGER")
    def test_log_offline_status_first_failure(
        self, mock_logger, hass, backoff_device, simple_options
    ):
        """Test that first failure logs at warning level."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        coordinator._consecutive_failures = 1
        coordinator._log_offline_status("Connection refused")

        mock_logger.warning.assert_called_once()
        call_args = mock_logger.warning.call_args[0][0]
        assert "is offline" in call_args
        assert "exponential backoff" in call_args

    @patch("custom_components.geekmagic.coordinator._LOGGER")
    def test_log_offline_status_subsequent_debug(
        self, mock_logger, hass, backoff_device, simple_options
    ):
        """Test that subsequent failures log at debug level."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Reset mock to ignore constructor calls
        mock_logger.reset_mock()

        coordinator._consecutive_failures = 2
        coordinator._log_offline_status("Connection refused")

        # Check the specific debug call was made
        mock_logger.debug.assert_called_with(
            "GeekMagic device %s offline (attempt %d): %s",
            "192.168.1.100",
            2,
            "Connection refused",
        )
        mock_logger.warning.assert_not_called()

    @patch("custom_components.geekmagic.coordinator._LOGGER")
    def test_log_offline_status_periodic_summary(
        self, mock_logger, hass, backoff_device, simple_options
    ):
        """Test that periodic summary logs at warning level."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)
        coordinator.update_interval = timedelta(seconds=180)

        # At BACKOFF_LOG_INTERVAL failures, should log summary
        coordinator._consecutive_failures = BACKOFF_LOG_INTERVAL
        coordinator._log_offline_status("Connection refused")

        mock_logger.warning.assert_called_once()
        call_args = mock_logger.warning.call_args[0][0]
        assert "still offline" in call_args
        assert "attempts" in call_args

    @patch("custom_components.geekmagic.coordinator._LOGGER")
    def test_log_connection_error_first_failure(
        self, mock_logger, hass, backoff_device, simple_options
    ):
        """Test that first connection error logs at warning level."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        coordinator._consecutive_failures = 1
        coordinator._log_connection_error(Exception("Connection refused"))

        mock_logger.warning.assert_called_once()
        call_args = mock_logger.warning.call_args[0][0]
        assert "connection failed" in call_args

    @patch("custom_components.geekmagic.coordinator._LOGGER")
    def test_log_connection_error_subsequent_debug(
        self, mock_logger, hass, backoff_device, simple_options
    ):
        """Test that subsequent errors log at debug level."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Reset mock to ignore constructor calls
        mock_logger.reset_mock()

        coordinator._consecutive_failures = 5
        test_exception = Exception("Connection refused")
        coordinator._log_connection_error(test_exception)

        # Check the specific debug call was made
        mock_logger.debug.assert_called_with(
            "GeekMagic update failed (attempt %d): %s",
            5,
            test_exception,
        )
        mock_logger.warning.assert_not_called()

    def test_update_options_preserves_base_interval(self, hass, backoff_device, simple_options):
        """Test that update_options updates base interval for backoff."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)
        assert coordinator._base_update_interval == 10

        # Update with new interval
        new_options = simple_options.copy()
        new_options[CONF_REFRESH_INTERVAL] = 30
        coordinator.update_options(new_options)

        assert coordinator._base_update_interval == 30
        assert coordinator.update_interval == timedelta(seconds=30)

    @pytest.mark.asyncio
    async def test_device_offline_skips_rendering(self, hass, backoff_device, simple_options):
        """Test that offline device skips expensive rendering.

        When device is marked offline, coordinator should only do
        a lightweight connectivity check instead of full render cycle.
        """
        from homeassistant.helpers.update_coordinator import UpdateFailed

        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Mark device as offline
        coordinator._device_offline = True
        coordinator._consecutive_failures = 5

        # Set up failed connection test
        backoff_device.test_connection = AsyncMock(
            return_value=ConnectionResult(
                success=False, error="connection_refused", message="Connection refused"
            )
        )

        # Update should fail without rendering
        with pytest.raises(UpdateFailed) as exc_info:
            await coordinator._async_update_data()

        assert "Device offline" in str(exc_info.value)

        # Verify expensive operations were NOT called
        backoff_device.display_rendered_dashboard.assert_not_called()

        # Verify connectivity check WAS called
        backoff_device.test_connection.assert_called_once()

    @pytest.mark.asyncio
    async def test_device_comes_back_online(self, hass, backoff_device, simple_options):
        """Test that device recovery resets backoff and resumes updates."""
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Mark device as offline with significant backoff
        coordinator._device_offline = True
        coordinator._consecutive_failures = 10
        coordinator._apply_backoff()

        # Set up successful connection test
        backoff_device.test_connection = AsyncMock(
            return_value=ConnectionResult(success=True, error="none", message="OK")
        )

        # Mock the rendering to succeed
        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            result = await coordinator._async_update_data()

        # Verify backoff was reset
        assert coordinator._consecutive_failures == 0
        assert coordinator._device_offline is False
        assert coordinator.update_interval == timedelta(seconds=10)

        # Verify update succeeded
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_managed_pro_album_option_passed_to_device(
        self, hass, backoff_device, simple_options
    ):
        """Test coordinator asks the device to keep only the managed Pro image."""
        backoff_device.model = MODEL_PRO
        coordinator = GeekMagicCoordinator(
            hass,
            backoff_device,
            {**simple_options, CONF_MANAGE_PRO_ALBUM: True},
        )

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            result = await coordinator._async_update_data()

        assert result["success"] is True
        backoff_device.display_rendered_dashboard.assert_awaited_once()
        request = backoff_device.display_rendered_dashboard.await_args.args[0]
        assert request == RenderedDashboardRequest(
            image_data=b"jpeg",
            filename="dashboard.jpg",
            allow_destructive_album_management=True,
            try_menu_navigation=False,
        )

    @pytest.mark.asyncio
    async def test_startup_builtin_state_skips_render_without_custom_request(
        self, hass, backoff_device, simple_options
    ):
        """Test startup still respects a device already showing a built-in theme."""
        backoff_device.get_state = AsyncMock(
            return_value=DeviceState(theme=1, brightness=50, current_image=None)
        )
        backoff_device.is_builtin_theme = MagicMock(return_value=True)
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            result = await coordinator._async_update_data()

        assert result["builtin_mode"] is True
        assert coordinator.display_mode == "builtin"
        backoff_device.display_rendered_dashboard.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_custom_selection_renders_even_when_device_reports_builtin_theme(
        self, hass, backoff_device, simple_options
    ):
        """Test selected HA views are not blocked by the device's current theme."""
        backoff_device.get_state = AsyncMock(
            return_value=DeviceState(theme=1, brightness=50, current_image=None)
        )
        backoff_device.is_builtin_theme = MagicMock(return_value=True)
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)
        coordinator.set_display_mode("custom", 0)

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            result = await coordinator._async_update_data()

        assert result["success"] is True
        assert coordinator.display_mode == "custom"
        backoff_device.display_rendered_dashboard.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_assigned_views_switch_from_builtin_to_custom_rendering(
        self, hass, backoff_device, simple_options
    ):
        """Test panel view checkboxes make HA rendering authoritative."""
        backoff_device.get_state = AsyncMock(
            return_value=DeviceState(theme=1, brightness=50, current_image=None)
        )
        backoff_device.is_builtin_theme = MagicMock(return_value=True)
        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)
        coordinator.set_display_mode("builtin", 1)

        coordinator.update_options(
            {
                **simple_options,
                CONF_ASSIGNED_VIEWS: ["view_1"],
            }
        )

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            result = await coordinator._async_update_data()

        assert result["success"] is True
        assert coordinator.display_mode == "custom"
        backoff_device.display_rendered_dashboard.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_pro_picture_entry_is_not_automated(self, hass, backoff_device, simple_options):
        """Test Pro button navigation is never attempted by HA refreshes."""
        backoff_device.model = MODEL_PRO
        coordinator = GeekMagicCoordinator(
            hass,
            backoff_device,
            {**simple_options, CONF_MANAGE_PRO_ALBUM: True},
        )

        # Two different frames: an unchanged one would not be re-uploaded.
        for frame in (b"jpeg1", b"jpeg2"):
            with patch.object(
                coordinator, "_render_display", return_value=(frame, b"png", "dashboard.jpg")
            ):
                await coordinator._async_update_data()

        requests = [
            call.args[0] for call in backoff_device.display_rendered_dashboard.await_args_list
        ]
        assert requests[0].try_menu_navigation is False
        assert requests[1].try_menu_navigation is False

    @pytest.mark.asyncio
    async def test_first_failure_marks_offline(self, hass, backoff_device, simple_options):
        """Test that first update failure marks device offline and applies backoff."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Mock upload to fail
        backoff_device.display_rendered_dashboard = AsyncMock(
            side_effect=Exception("Connection refused")
        )

        # Mock the rendering to succeed but upload fails
        with (
            patch.object(
                coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
            ),
            pytest.raises(UpdateFailed),
        ):
            await coordinator._async_update_data()

        # Verify offline state was set
        assert coordinator._device_offline is True
        assert coordinator._consecutive_failures == 1
        assert coordinator._last_update_success is False

        # Verify backoff was applied
        assert coordinator.update_interval == timedelta(seconds=20)  # 10 * 2^1

    @pytest.mark.asyncio
    async def test_test_connection_exception_handled(self, hass, backoff_device, simple_options):
        """Test that exceptions from test_connection() are handled gracefully.

        When test_connection() itself raises an exception (e.g., network timeout),
        it should be treated as device still offline with backoff applied.
        """
        from homeassistant.helpers.update_coordinator import UpdateFailed

        coordinator = GeekMagicCoordinator(hass, backoff_device, simple_options)

        # Mark device as offline
        coordinator._device_offline = True
        coordinator._consecutive_failures = 3

        # Set up test_connection to raise an exception
        backoff_device.test_connection = AsyncMock(side_effect=Exception("Network timeout"))

        # Update should fail and apply backoff
        with pytest.raises(UpdateFailed) as exc_info:
            await coordinator._async_update_data()

        assert "Network timeout" in str(exc_info.value)

        # Verify backoff was applied
        assert coordinator._consecutive_failures == 4
        assert coordinator._device_offline is True

        # Verify expensive operations were NOT called
        backoff_device.display_rendered_dashboard.assert_not_called()


class TestCycleOutOfBuiltinMode:
    """View Cycling keeps rotating after a built-in mode is selected (issue #126).

    A built-in mode is one stop of the rotation: once it has had its
    cycle interval, the next update hands the screen back to the next
    custom view, as a manual next/previous screen change already did.
    """

    CYCLE_INTERVAL = 30

    @pytest.fixture
    def builtin_device(self):
        """Mock device that keeps reporting a built-in theme in its state."""
        device = MagicMock()
        device.host = "192.168.1.100"
        device.model = "unknown"
        device.display_rendered_dashboard = AsyncMock()
        device.get_brightness = AsyncMock(return_value=50)
        device.get_state = AsyncMock(
            return_value=DeviceState(theme=1, brightness=50, current_image=None)
        )
        device.get_space = AsyncMock(return_value=None)
        device.is_builtin_theme = MagicMock(return_value=True)
        device.is_custom_theme = MagicMock(return_value=False)
        device.set_theme_custom = AsyncMock()
        return device

    @pytest.fixture
    def cycling_options(self, new_format_options):
        """Two screens with View Cycling on."""
        return {**new_format_options, CONF_SCREEN_CYCLE_INTERVAL: self.CYCLE_INTERVAL}

    @staticmethod
    async def _update(coordinator) -> dict:
        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            return await coordinator._async_update_data()

    def _select_builtin(self, coordinator, seconds_ago: float) -> None:
        """Select a built-in mode as the Display select does, ``seconds_ago``."""
        coordinator.set_display_mode("builtin", 1)
        coordinator._last_screen_change -= seconds_ago

    @pytest.mark.asyncio
    async def test_elapsed_interval_cycles_back_to_next_view(
        self, hass, builtin_device, cycling_options
    ):
        coordinator = GeekMagicCoordinator(hass, builtin_device, cycling_options)
        self._select_builtin(coordinator, seconds_ago=self.CYCLE_INTERVAL + 1)

        result = await self._update(coordinator)

        assert result.get("builtin_mode") is None
        assert coordinator.display_mode == "custom"
        assert coordinator.current_screen == 1
        builtin_device.set_theme_custom.assert_awaited_once()
        builtin_device.display_rendered_dashboard.assert_awaited_once()

        # The device state still reports the built-in theme on this poll;
        # the next update must not sync back into builtin mode.
        await self._update(coordinator)

        assert coordinator.display_mode == "custom"
        assert builtin_device.display_rendered_dashboard.await_count == 2

    @pytest.mark.asyncio
    async def test_builtin_gets_a_full_interval_before_cycling_on(
        self, hass, builtin_device, cycling_options
    ):
        """Selecting a built-in restarts the cycle clock: a view that was
        about to cycle away does not drag the built-in out with it."""
        coordinator = GeekMagicCoordinator(hass, builtin_device, cycling_options)
        coordinator._last_screen_change -= self.CYCLE_INTERVAL + 1

        self._select_builtin(coordinator, seconds_ago=0)
        result = await self._update(coordinator)

        assert result["builtin_mode"] is True
        assert coordinator.display_mode == "builtin"
        builtin_device.set_theme_custom.assert_not_awaited()
        builtin_device.display_rendered_dashboard.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_builtin_stays_before_interval_elapses(
        self, hass, builtin_device, cycling_options
    ):
        coordinator = GeekMagicCoordinator(hass, builtin_device, cycling_options)
        self._select_builtin(coordinator, seconds_ago=self.CYCLE_INTERVAL - 5)

        result = await self._update(coordinator)

        assert result["builtin_mode"] is True
        assert coordinator.current_screen == 0
        builtin_device.set_theme_custom.assert_not_awaited()
        builtin_device.display_rendered_dashboard.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_builtin_stays_when_view_cycling_is_off(
        self, hass, builtin_device, cycling_options
    ):
        coordinator = GeekMagicCoordinator(
            hass, builtin_device, {**cycling_options, CONF_SCREEN_CYCLE_INTERVAL: 0}
        )
        self._select_builtin(coordinator, seconds_ago=3600)

        result = await self._update(coordinator)

        assert result["builtin_mode"] is True
        builtin_device.set_theme_custom.assert_not_awaited()
        builtin_device.display_rendered_dashboard.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_failed_theme_switch_stays_in_builtin_mode(
        self, hass, builtin_device, cycling_options
    ):
        """If the device refuses the switch, nothing pretends it happened."""
        builtin_device.set_theme_custom = AsyncMock(side_effect=OSError("unreachable"))
        coordinator = GeekMagicCoordinator(hass, builtin_device, cycling_options)
        self._select_builtin(coordinator, seconds_ago=self.CYCLE_INTERVAL + 1)

        with pytest.raises(UpdateFailed):
            await self._update(coordinator)

        assert coordinator.display_mode == "builtin"
        assert coordinator.current_screen == 0
        builtin_device.display_rendered_dashboard.assert_not_awaited()


class TestCycleIntervalPacesUpdates:
    """A cycle interval shorter than the refresh interval is honoured (issue #218).

    View Cycling is evaluated on each update, so the update interval has to
    follow the cycle interval when it is the shorter of the two.
    """

    @pytest.fixture
    def custom_device(self):
        """Mock device that reports the custom-image theme."""
        device = MagicMock()
        device.host = "192.168.1.100"
        device.model = "unknown"
        device.display_rendered_dashboard = AsyncMock()
        device.get_brightness = AsyncMock(return_value=50)
        device.get_state = AsyncMock(
            return_value=DeviceState(theme=3, brightness=50, current_image=None)
        )
        device.get_space = AsyncMock(return_value=None)
        device.is_builtin_theme = MagicMock(return_value=False)
        device.is_custom_theme = MagicMock(return_value=True)
        device.set_theme_custom = AsyncMock()
        return device

    @staticmethod
    def _options(base, *, cycle: int) -> dict:
        return {**base, CONF_REFRESH_INTERVAL: 10, CONF_SCREEN_CYCLE_INTERVAL: cycle}

    @pytest.mark.parametrize(
        ("cycle", "expected"),
        [
            (3, 3),  # shorter than the 10 s refresh: the cycle drives updates
            (1, 1),
            (10, 10),
            (30, 10),  # longer cycle: the refresh interval stays
            (0, 10),  # manual only
        ],
    )
    def test_update_interval_follows_shorter_cycle(
        self, hass, custom_device, new_format_options, cycle, expected
    ):
        coordinator = GeekMagicCoordinator(
            hass, custom_device, self._options(new_format_options, cycle=cycle)
        )

        assert coordinator.update_interval == timedelta(seconds=expected)
        # Backoff multiplies the interval updates really run at
        assert coordinator._base_update_interval == expected

    def test_single_view_keeps_refresh_interval(self, hass, custom_device, new_format_options):
        """With one view there is nothing to cycle: no faster updates."""
        options = self._options(new_format_options, cycle=2)
        options[CONF_SCREENS] = options[CONF_SCREENS][:1]

        coordinator = GeekMagicCoordinator(hass, custom_device, options)

        assert coordinator.update_interval == timedelta(seconds=10)

    def test_update_options_applies_new_cycle_interval(
        self, hass, custom_device, new_format_options
    ):
        coordinator = GeekMagicCoordinator(
            hass, custom_device, self._options(new_format_options, cycle=0)
        )
        assert coordinator.update_interval == timedelta(seconds=10)

        coordinator.update_options(self._options(new_format_options, cycle=2))
        assert coordinator.update_interval == timedelta(seconds=2)

        coordinator.update_options(self._options(new_format_options, cycle=0))
        assert coordinator.update_interval == timedelta(seconds=10)

    @pytest.mark.asyncio
    async def test_update_one_interval_later_cycles_despite_jitter(
        self, hass, custom_device, new_format_options
    ):
        """An update due exactly one cycle later changes the view.

        Updates paced by the cycle interval read the clock a hair before
        the full interval has elapsed about half the time; skipping the
        change then would show the view for two intervals.
        """
        coordinator = GeekMagicCoordinator(
            hass, custom_device, self._options(new_format_options, cycle=2)
        )
        coordinator._last_screen_change -= 2 - 0.01

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            await coordinator._async_update_data()

        assert coordinator.current_screen == 1

    @pytest.mark.asyncio
    async def test_view_kept_well_before_interval(self, hass, custom_device, new_format_options):
        coordinator = GeekMagicCoordinator(
            hass, custom_device, self._options(new_format_options, cycle=2)
        )
        coordinator._last_screen_change -= 1

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            await coordinator._async_update_data()

        assert coordinator.current_screen == 0


class TestCoordinatorReboot:
    """A requested reboot rides out the outage it causes (issue #136)."""

    @pytest.fixture
    def reboot_device(self):
        """Create a mock device that is reachable until the reboot."""
        device = MagicMock()
        device.host = "192.168.1.100"
        device.model = "ultra"
        device.reboot = AsyncMock()
        device.display_rendered_dashboard = AsyncMock()
        device.get_brightness = AsyncMock(return_value=50)
        device.get_state = AsyncMock(return_value=None)
        device.get_space = AsyncMock(return_value=None)
        device.test_connection = AsyncMock(
            return_value=ConnectionResult(success=True, error="none", message="OK")
        )
        device.is_builtin_theme = MagicMock(return_value=False)
        return device

    @pytest.fixture
    def simple_options(self):
        """Create simple single-screen options."""
        return {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        }

    @staticmethod
    def _go_down(device):
        """Make the device unreachable, as while it restarts."""
        device.test_connection.return_value = ConnectionResult(
            success=False, error="connection_refused", message="Connection refused"
        )
        device.display_rendered_dashboard.side_effect = OSError("Connection refused")

    @staticmethod
    def _come_back(device):
        """Make the device reachable again."""
        device.test_connection.return_value = ConnectionResult(
            success=True, error="none", message="OK"
        )
        device.display_rendered_dashboard.side_effect = None

    async def test_reboot_outage_logs_nothing_through_ha_refresh(
        self, hass, reboot_device, simple_options, caplog
    ):
        """Through HA's refresh wrapper too: no warning or error, then a push.

        DataUpdateCoordinator logs an ERROR for the first UpdateFailed, so
        the outage must not surface as one.
        """
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        await coordinator.async_refresh()
        await coordinator.async_reboot()
        self._go_down(reboot_device)
        caplog.clear()

        with caplog.at_level("DEBUG"):
            await coordinator.async_refresh()
            await coordinator.async_refresh()
            self._come_back(reboot_device)
            reboot_device.display_rendered_dashboard.reset_mock()
            with patch.object(
                coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
            ):
                await coordinator.async_refresh()

        assert not [r for r in caplog.records if r.levelname in ("WARNING", "ERROR")]
        reboot_device.display_rendered_dashboard.assert_awaited_once()
        assert coordinator.last_update_success is True

    async def test_unchanged_frame_is_uploaded_again_after_reboot(
        self, hass, reboot_device, simple_options
    ):
        """Upload dedup must not skip the first push after a reboot."""
        reboot_device.is_custom_theme = MagicMock(return_value=True)
        reboot_device.get_state.return_value = DeviceState(
            theme=3, brightness=50, current_image="/image/dashboard.jpg"
        )
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            assert (await coordinator._async_update_data())["uploaded"] is True
            assert (await coordinator._async_update_data())["uploaded"] is False

            await coordinator.async_reboot()
            self._go_down(reboot_device)
            assert (await coordinator._async_update_data())["rebooting"] is True
            self._come_back(reboot_device)
            result = await coordinator._async_update_data()

        assert result["uploaded"] is True
        assert reboot_device.display_rendered_dashboard.await_count == 2
        assert coordinator._reboot_deadline is None

    async def test_push_racing_the_reboot_is_not_recorded_as_displayed(
        self, hass, reboot_device, simple_options
    ):
        """A push that completes as the reboot is accepted proves nothing."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)

        async def press_during_upload(_request):
            await coordinator.async_reboot()

        reboot_device.display_rendered_dashboard.side_effect = press_during_upload
        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            await coordinator._async_update_data()

        assert coordinator._last_push is None

    async def test_reboot_window_closes_only_on_a_push(self, hass, reboot_device, simple_options):
        """A cycle that skipped the upload does not end the reboot window."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        await coordinator.async_reboot()

        with (
            patch.object(
                coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
            ),
            patch.object(coordinator, "_async_push_frame", AsyncMock(return_value=False)),
        ):
            await coordinator._async_update_data()

        assert coordinator._reboot_deadline is not None

    async def test_reboot_in_builtin_mode_keeps_the_users_builtin_choice(
        self, hass, reboot_device, simple_options
    ):
        """Pressing while a built-in mode is selected does not pin custom display."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        coordinator.set_display_mode("builtin", 1)
        await coordinator.async_reboot()
        reboot_device.get_state.return_value = DeviceState(
            theme=1, brightness=50, current_image=None
        )
        reboot_device.is_builtin_theme.return_value = True

        result = await coordinator._async_update_data()

        assert result["builtin_mode"] is True
        assert coordinator.display_mode == "builtin"
        assert coordinator._custom_display_requested is False
        reboot_device.display_rendered_dashboard.assert_not_awaited()
        assert coordinator._reboot_deadline is None

    async def test_view_cycling_leaves_builtin_mode_across_a_reboot(
        self, hass, reboot_device, new_format_options
    ):
        """View Cycling's exit from a built-in mode (#240) rides out the reboot.

        A failed theme switch while the device restarts is part of the
        outage, and the cycle after it still leaves the built-in mode and
        pushes the frame.
        """
        reboot_device.set_theme_custom = AsyncMock(side_effect=OSError("Connection reset"))
        coordinator = GeekMagicCoordinator(hass, reboot_device, new_format_options)
        coordinator.set_display_mode("builtin", 1)
        await coordinator.async_reboot()
        coordinator._last_screen_change = 0  # the built-in had its interval

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            result = await coordinator._async_update_data()
            assert result == {"success": False, "rebooting": True}
            assert coordinator.display_mode == "builtin"

            reboot_device.set_theme_custom.side_effect = None
            result = await coordinator._async_update_data()

        assert result["uploaded"] is True
        assert coordinator.display_mode == "custom"
        assert coordinator._custom_display_requested is True
        reboot_device.display_rendered_dashboard.assert_awaited_once()
        assert coordinator._reboot_deadline is None

    async def test_reboot_failure_raises_home_assistant_error(
        self, hass, reboot_device, simple_options
    ):
        """A reboot the device did not take surfaces as HomeAssistantError."""
        from homeassistant.exceptions import HomeAssistantError

        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        reboot_device.reboot.side_effect = OSError("Connection refused")

        with pytest.raises(HomeAssistantError, match="Could not reboot GeekMagic device"):
            await coordinator.async_reboot()

        assert coordinator._reboot_deadline is None
        assert coordinator._device_offline is False

    async def test_outage_after_reboot_is_quiet_and_not_backed_off(
        self, hass, reboot_device, simple_options, caplog
    ):
        """Cycles during the reboot only probe, without warnings or backoff."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        await coordinator.async_reboot()
        self._go_down(reboot_device)

        caplog.clear()
        with caplog.at_level("DEBUG", logger="custom_components.geekmagic"):
            for _ in range(3):
                result = await coordinator._async_update_data()

        assert result == {"success": False, "rebooting": True}
        reboot_device.display_rendered_dashboard.assert_not_called()
        assert coordinator._consecutive_failures == 0
        assert coordinator.update_interval == timedelta(seconds=10)
        assert not [r for r in caplog.records if r.levelname in ("WARNING", "ERROR")]

    async def test_device_back_after_reboot_gets_dashboard_pushed(
        self, hass, reboot_device, simple_options
    ):
        """The first cycle that reaches the device again re-pushes the dashboard."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        await coordinator.async_reboot()
        self._go_down(reboot_device)
        await coordinator._async_update_data()
        self._come_back(reboot_device)

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            result = await coordinator._async_update_data()

        assert result["success"] is True
        reboot_device.display_rendered_dashboard.assert_awaited_once()
        assert coordinator._reboot_deadline is None
        assert coordinator._device_offline is False

    async def test_push_failing_inside_reboot_window_is_retried_quietly(
        self, hass, reboot_device, simple_options, caplog
    ):
        """A push that races the restart is retried rather than reported."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        await coordinator.async_reboot()
        # The probe still answers but the device goes down mid-push.
        reboot_device.display_rendered_dashboard.side_effect = OSError("Connection reset")

        with (
            caplog.at_level("DEBUG", logger="custom_components.geekmagic"),
            patch.object(
                coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
            ),
        ):
            result = await coordinator._async_update_data()

        assert result == {"success": False, "rebooting": True}
        assert coordinator._device_offline is True
        assert coordinator._consecutive_failures == 0
        assert coordinator._reboot_deadline is not None
        assert not [r for r in caplog.records if r.levelname in ("WARNING", "ERROR")]

    async def test_device_booting_into_builtin_mode_keeps_custom_display(
        self, hass, reboot_device, simple_options
    ):
        """Firmware booting into a built-in mode is not a user mode switch."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        # No assigned views: on its own the coordinator would adopt the
        # device's built-in mode on the next poll.
        assert coordinator._custom_display_requested is False
        await coordinator.async_reboot()
        reboot_device.get_state.return_value = DeviceState(
            theme=0, brightness=50, current_image=None
        )
        reboot_device.is_builtin_theme.return_value = True

        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
        ):
            await coordinator._async_update_data()

        assert coordinator.display_mode == "custom"
        reboot_device.display_rendered_dashboard.assert_awaited_once()

    async def test_device_not_back_after_window_is_offline(
        self, hass, reboot_device, simple_options
    ):
        """Past the reboot window a missing device is handled like any outage."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        await coordinator.async_reboot()
        self._go_down(reboot_device)
        coordinator._reboot_deadline = 0.0  # window elapsed

        with pytest.raises(UpdateFailed, match="Device offline"):
            await coordinator._async_update_data()

        assert coordinator._reboot_deadline is None
        assert coordinator._consecutive_failures == 1
        assert coordinator.update_interval == timedelta(seconds=20)

    async def test_reboot_clears_stale_backoff(self, hass, reboot_device, simple_options):
        """A device that took the reboot request was reachable: drop old backoff."""
        coordinator = GeekMagicCoordinator(hass, reboot_device, simple_options)
        coordinator._consecutive_failures = 4
        coordinator._apply_backoff()

        await coordinator.async_reboot()

        assert coordinator._consecutive_failures == 0
        assert coordinator.update_interval == timedelta(seconds=10)
        assert coordinator._device_offline is True


class TestCoordinatorPause:
    """Tests for the sleep/wake (pause) feature.

    Verifies that setting _paused=True causes _async_update_data to skip
    all rendering and uploading, and that async_set_active properly
    manages the paused state and brightness.
    """

    @pytest.fixture
    def pause_device(self):
        """Create mock device for pause tests."""
        device = MagicMock()
        device.host = "192.168.1.100"
        device.model = "unknown"
        device.capabilities.brightness_range = (0, 100)
        device.display_rendered_dashboard = AsyncMock()
        device.set_brightness = AsyncMock()
        device.get_brightness = AsyncMock(return_value=75)
        device.get_state = AsyncMock(return_value=None)
        device.get_space = AsyncMock(return_value=None)
        return device

    @pytest.fixture
    def simple_options(self):
        """Create simple single-screen options."""
        return {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        }

    def test_initial_paused_state_is_false(self, hass, pause_device, simple_options):
        """Test that coordinator starts unpaused."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)

        assert coordinator._paused is False
        assert coordinator._pre_pause_brightness is None

    @pytest.mark.asyncio
    async def test_update_skips_render_when_paused(self, hass, pause_device, simple_options):
        """Test that _async_update_data returns early without rendering when paused."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._paused = True

        result = await coordinator._async_update_data()

        assert result == {"success": True, "paused": True}
        pause_device.display_rendered_dashboard.assert_not_called()

    @pytest.mark.asyncio
    async def test_set_active_false_dims_screen_and_pauses(
        self, hass, pause_device, simple_options
    ):
        """Test async_set_active(False) saves brightness, dims to 0, sets paused."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = 75

        await coordinator.async_set_active(False)

        assert coordinator._paused is True
        assert coordinator._pre_pause_brightness == 75
        assert coordinator._device_brightness == 0
        pause_device.set_brightness.assert_called_once_with(0)

    @pytest.mark.asyncio
    async def test_set_active_true_restores_brightness_and_refreshes(
        self, hass, pause_device, simple_options
    ):
        """Test async_set_active(True) restores brightness and triggers refresh."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._paused = True
        coordinator._pre_pause_brightness = 75
        coordinator._device_brightness = 0

        with patch.object(
            coordinator, "async_request_refresh", new_callable=AsyncMock
        ) as mock_refresh:
            await coordinator.async_set_active(True)

        assert coordinator._paused is False
        assert coordinator._pre_pause_brightness is None
        assert coordinator._device_brightness == 75
        pause_device.set_brightness.assert_called_once_with(75)
        mock_refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_active_false_handles_no_brightness(self, hass, pause_device, simple_options):
        """Test async_set_active(False) works when brightness was never polled."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = None  # never polled

        await coordinator.async_set_active(False)

        assert coordinator._paused is True
        assert coordinator._pre_pause_brightness is None
        pause_device.set_brightness.assert_called_once_with(0)

    @pytest.mark.asyncio
    async def test_set_active_true_skips_brightness_when_none_stored(
        self, hass, pause_device, simple_options
    ):
        """Test async_set_active(True) does not call set_brightness if none was stored."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._paused = True
        coordinator._pre_pause_brightness = None

        with patch.object(
            coordinator, "async_request_refresh", new_callable=AsyncMock
        ) as mock_refresh:
            await coordinator.async_set_active(True)

        assert coordinator._paused is False
        pause_device.set_brightness.assert_not_called()
        mock_refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_active_false_twice_preserves_pre_pause_brightness(
        self, hass, pause_device, simple_options
    ):
        """Test that calling sleep twice does not overwrite the stored brightness."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = 80

        await coordinator.async_set_active(False)
        assert coordinator._pre_pause_brightness == 80

        # Second call while already paused should not overwrite the stored value
        await coordinator.async_set_active(False)
        assert coordinator._pre_pause_brightness == 80

    @pytest.mark.asyncio
    async def test_set_active_false_notifies_listeners(self, hass, pause_device, simple_options):
        """Test that sleeping calls async_update_listeners for an immediate UI state update."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = 60

        with patch.object(coordinator, "async_update_listeners") as mock_notify:
            await coordinator.async_set_active(False)

        mock_notify.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_active_false_does_not_store_floor_brightness(
        self, hass, pause_device, simple_options
    ):
        """Test pausing at brightness 0 does not remember 0 as the pre-pause value.

        A floor-level reading is either the integration's own dimmed state
        or already the firmware minimum, so resuming should not "restore" it.
        """
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = 0

        await coordinator.async_set_active(False)

        assert coordinator._paused is True
        assert coordinator._pre_pause_brightness is None

    @pytest.mark.asyncio
    async def test_set_active_true_heals_dim_screen_after_restart(
        self, hass, pause_device, simple_options
    ):
        """Regression test for issue #177: resume after a restored pause.

        After an HA restart the pre-pause brightness is lost and the device
        still sits at the dimmed floor. Resuming from the restored pause
        must fall back to the default brightness instead of leaving the
        screen dark.
        """
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator.async_restore_paused()
        await hass.async_block_till_done()
        pause_device.set_brightness.reset_mock()

        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)

        pause_device.set_brightness.assert_called_once_with(100)
        assert coordinator._device_brightness == 100

    @pytest.mark.asyncio
    async def test_set_active_true_heal_clamped_to_firmware_max(
        self, hass, pause_device, simple_options
    ):
        """Test the resume fallback respects the SD_PRO maximum of 99."""
        pause_device.capabilities.brightness_range = (2, 99)
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator.async_restore_paused()
        await hass.async_block_till_done()
        pause_device.set_brightness.reset_mock()

        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)

        pause_device.set_brightness.assert_called_once_with(99)
        assert coordinator._device_brightness == 99

    @pytest.mark.asyncio
    async def test_set_active_true_heal_stays_at_stock_max_on_ultra(
        self, hass, pause_device, simple_options
    ):
        """Test the resume fallback restores raw 100 on the Ultra, not the 255 peak."""
        pause_device.capabilities.brightness_range = (0, 255)
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator.async_restore_paused()
        await hass.async_block_till_done()
        pause_device.set_brightness.reset_mock()

        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)

        pause_device.set_brightness.assert_called_once_with(100)
        assert coordinator._device_brightness == 100

    @pytest.mark.asyncio
    async def test_set_active_true_no_heal_while_already_active(
        self, hass, pause_device, simple_options
    ):
        """Test turn_on while already active never touches brightness.

        A presence automation may re-assert switch.turn_on while the display
        is on; a user who deliberately dimmed to 0 must not get blasted to
        full brightness by it.
        """
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = 0  # user's deliberate choice

        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)

        pause_device.set_brightness.assert_not_called()
        assert coordinator._device_brightness == 0

    @pytest.mark.asyncio
    async def test_set_active_true_keeps_visible_brightness(
        self, hass, pause_device, simple_options
    ):
        """Test resume leaves a visible brightness alone when none was stored."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._paused = True
        coordinator._device_brightness = 60

        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)

        pause_device.set_brightness.assert_not_called()

    @pytest.mark.asyncio
    async def test_set_active_true_heal_skipped_when_user_raised_brightness(
        self, hass, pause_device, simple_options
    ):
        """Test the restart fallback yields to a brightness set after the restore."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator.async_restore_paused()
        await hass.async_block_till_done()
        coordinator._device_brightness = 80  # user moved the slider meanwhile
        pause_device.set_brightness.reset_mock()

        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)

        pause_device.set_brightness.assert_not_called()

    @pytest.mark.asyncio
    async def test_sdpro_min_brightness_survives_pause_cycle(
        self, hass, pause_device, simple_options
    ):
        """Test an SD_PRO user running at the visible minimum of 2 is not stomped.

        On SD_PRO the floor of 2 is a legitimate user setting, so a normal
        pause/resume cycle must neither remember it as pre-pause brightness
        nor "heal" it to full brightness.
        """
        pause_device.capabilities.brightness_range = (2, 99)
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = 2

        await coordinator.async_set_active(False)
        assert coordinator._pre_pause_brightness is None
        assert coordinator._device_brightness == 2  # firmware clamps our 0 to 2

        pause_device.set_brightness.reset_mock()
        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)

        pause_device.set_brightness.assert_not_called()
        assert coordinator._device_brightness == 2

    @pytest.mark.asyncio
    async def test_reboot_cycle_recovers_brightness(self, hass, pause_device, simple_options):
        """Test the full issue #177 scenario: pause, reboot, automation cycle."""
        # Before the reboot: PIR automation pauses the display at 75%
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator._device_brightness = 75
        await coordinator.async_set_active(False)

        # HA restarts: fresh coordinator, the Active switch restores its
        # "off" state (RestoreEntity path)
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)
        coordinator.async_restore_paused()
        await hass.async_block_till_done()
        pause_device.set_brightness.reset_mock()

        # Next automation cycle: turn on (heals), then turn off again
        with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock):
            await coordinator.async_set_active(True)
        assert coordinator._device_brightness == 100
        pause_device.set_brightness.assert_called_with(100)

        await coordinator.async_set_active(False)
        assert coordinator._pre_pause_brightness == 100

    @pytest.mark.asyncio
    async def test_restore_paused_dims_and_pauses(self, hass, pause_device, simple_options):
        """Test async_restore_paused re-enters the paused state and arms the heal."""
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)

        with patch.object(coordinator, "async_update_listeners") as mock_notify:
            coordinator.async_restore_paused()
            await hass.async_block_till_done()

        assert coordinator._paused is True
        assert coordinator._pre_pause_brightness is None
        assert coordinator._needs_resume_heal is True
        pause_device.set_brightness.assert_called_once_with(0)
        mock_notify.assert_called_once()

    @pytest.mark.asyncio
    async def test_restore_paused_tolerates_unreachable_device(
        self, hass, pause_device, simple_options
    ):
        """Test async_restore_paused still pauses when the device is offline."""
        pause_device.set_brightness = AsyncMock(side_effect=OSError("offline"))
        coordinator = GeekMagicCoordinator(hass, pause_device, simple_options)

        coordinator.async_restore_paused()
        await hass.async_block_till_done()

        assert coordinator._paused is True
        assert coordinator._needs_resume_heal is True


class TestPreviewUpdates:
    """The Display Preview follows what the device shows (issue #81).

    Every successful render stores the PNG, but ``preview_just_updated``
    is only raised when the bytes differ from the stored preview: a clock
    tick or a new sensor value reaches the preview within one refresh,
    while an unchanged screen causes no entity churn. Cycles that render
    nothing (paused, built-in mode) and out-of-cycle listener
    notifications never signal.
    """

    @pytest.fixture
    def preview_device(self):
        """Create mock device for preview tests."""
        device = MagicMock()
        device.host = "192.168.1.100"
        device.model = "unknown"
        device.capabilities.brightness_range = (0, 100)
        device.display_rendered_dashboard = AsyncMock()
        device.set_brightness = AsyncMock()
        device.get_brightness = AsyncMock(return_value=50)
        device.get_state = AsyncMock(return_value=None)
        device.get_space = AsyncMock(return_value=None)
        device.is_builtin_theme = MagicMock(return_value=False)
        device.set_theme_custom = AsyncMock()
        return device

    @pytest.fixture
    def simple_options(self):
        """Create simple single-screen options."""
        return {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        }

    @staticmethod
    async def _cycle(coordinator, png: bytes) -> None:
        """Run one update cycle whose render produces ``png``.

        The payload follows the preview, as with real deterministic renders.
        """
        with patch.object(
            coordinator, "_render_display", return_value=(b"jpeg:" + png, png, "dashboard.jpg")
        ):
            await coordinator._async_update_data()

    @pytest.mark.asyncio
    async def test_first_render_signals_preview(self, hass, preview_device, simple_options):
        """The first render populates the preview."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)

        await self._cycle(coordinator, b"png1")

        assert coordinator.preview_just_updated is True
        assert coordinator.last_image == b"png1"

    @pytest.mark.asyncio
    async def test_periodic_render_with_new_content_updates_preview(
        self, hass, preview_device, simple_options
    ):
        """A periodic cycle (no config change) whose content changed — a
        clock tick, a new sensor value — updates the preview."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")

        await self._cycle(coordinator, b"png2")

        assert coordinator.preview_just_updated is True
        assert coordinator.last_image == b"png2"

    @pytest.mark.asyncio
    async def test_periodic_render_with_same_content_does_not_signal(
        self, hass, preview_device, simple_options
    ):
        """An unchanged screen does not re-signal the preview entity."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")

        await self._cycle(coordinator, b"png1")

        assert coordinator.preview_just_updated is False
        assert coordinator.last_image == b"png1"

    @pytest.mark.asyncio
    async def test_config_change_with_new_content_updates_preview(
        self, hass, preview_device, simple_options
    ):
        """A config change that alters the screen shows up in the preview."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")
        await self._cycle(coordinator, b"png1")

        coordinator.update_options(simple_options)
        await self._cycle(coordinator, b"png2")

        assert coordinator.preview_just_updated is True
        assert coordinator.last_image == b"png2"

    @pytest.mark.asyncio
    async def test_paused_cycle_does_not_signal_preview_update(
        self, hass, preview_device, simple_options
    ):
        """A paused cycle renders nothing, so it resets the preview flag."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")
        assert coordinator.preview_just_updated is True

        coordinator._paused = True
        result = await coordinator._async_update_data()

        assert result == {"success": True, "paused": True}
        assert coordinator.preview_just_updated is False
        assert coordinator.last_image == b"png1"

    @pytest.mark.asyncio
    async def test_builtin_mode_does_not_signal_preview_update(
        self, hass, preview_device, simple_options
    ):
        """A built-in mode cycle renders nothing, so it resets the flag."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")
        assert coordinator.preview_just_updated is True

        coordinator.set_display_mode("builtin", 1)
        result = await coordinator._async_update_data()

        assert result["builtin_mode"] is True
        assert coordinator.preview_just_updated is False
        # The last rendered image is kept as the entity's content
        assert coordinator.last_image == b"png1"

    @pytest.mark.asyncio
    async def test_pause_does_not_signal_preview_update(self, hass, preview_device, simple_options):
        """Pausing notifies listeners out-of-cycle; the flag left over from
        the last render must not re-signal an unchanged image."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")
        assert coordinator.preview_just_updated is True

        await coordinator.async_set_active(False)

        assert coordinator.preview_just_updated is False

    @pytest.mark.asyncio
    async def test_restore_paused_does_not_signal_preview_update(
        self, hass, preview_device, simple_options
    ):
        """Restoring the paused state notifies listeners out-of-cycle too."""
        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")
        assert coordinator.preview_just_updated is True

        coordinator.async_restore_paused()
        await hass.async_block_till_done()

        assert coordinator.preview_just_updated is False

    @pytest.mark.asyncio
    async def test_failed_upload_keeps_preview_on_what_the_device_shows(
        self, hass, preview_device, simple_options
    ):
        """A render the device never received is not what it shows, so the
        preview keeps the last uploaded frame. Committing it anyway would be
        lost: HA skips listeners on back-to-back failed refreshes, and the
        next successful cycle would then see identical bytes and stay silent
        (see test_image.py)."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")

        preview_device.display_rendered_dashboard = AsyncMock(side_effect=Exception("boom"))
        with pytest.raises(UpdateFailed):
            await self._cycle(coordinator, b"png2")

        assert coordinator.preview_just_updated is False
        assert coordinator.last_image == b"png1"

    @pytest.mark.asyncio
    async def test_failed_render_does_not_signal_preview_update(
        self, hass, preview_device, simple_options
    ):
        """A cycle whose render raises leaves the preview untouched."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        coordinator = GeekMagicCoordinator(hass, preview_device, simple_options)
        await self._cycle(coordinator, b"png1")

        with (
            patch.object(coordinator, "_render_display", side_effect=RuntimeError("boom")),
            pytest.raises(UpdateFailed),
        ):
            await coordinator._async_update_data()

        assert coordinator.preview_just_updated is False
        assert coordinator.last_image == b"png1"


class TestAnimationUploadBudget:
    """Animated GIF payloads must respect the device upload budget."""

    @pytest.fixture
    def animated_options(self):
        """Options with animations enabled and one animated HTML widget."""
        from custom_components.geekmagic.const import CONF_ENABLE_ANIMATIONS

        return {
            CONF_REFRESH_INTERVAL: 15,
            CONF_ENABLE_ANIMATIONS: True,
            CONF_SCREENS: [
                {
                    "name": "Anim",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [
                        {
                            "type": "html",
                            "slot": 0,
                            "options": {"html": "<div>x</div>", "animate": True},
                        }
                    ],
                }
            ],
        }

    @pytest.fixture
    def fake_frames(self):
        """A few supersampled canvases standing in for rendered frames."""
        from PIL import Image

        return [Image.new("RGB", (480, 480), (i * 40, 0, 0)) for i in range(3)]

    def test_gif_within_budget_is_uploaded(
        self, hass, coordinator_device, animated_options, fake_frames
    ):
        """An under-limit GIF goes out as dashboard.gif untouched."""
        coordinator = GeekMagicCoordinator(hass, coordinator_device, animated_options)
        small_gif = b"GIF89a-small"
        with (
            patch.object(coordinator._layouts[0], "render_animation", return_value=fake_frames),
            patch.object(coordinator.renderer, "to_gif", return_value=small_gif),
        ):
            payload, png_data, filename = coordinator._render_display()

        assert filename == "dashboard.gif"
        assert payload == small_gif
        assert png_data[:8] == b"\x89PNG\r\n\x1a\n"

    def test_oversized_gif_falls_back_to_still_jpeg(
        self, hass, coordinator_device, animated_options, fake_frames
    ):
        """A GIF over MAX_IMAGE_SIZE is never uploaded; a still JPEG is."""
        from custom_components.geekmagic.const import MAX_IMAGE_SIZE

        coordinator = GeekMagicCoordinator(hass, coordinator_device, animated_options)
        oversized_gif = b"G" * (MAX_IMAGE_SIZE + 1)
        with (
            patch.object(coordinator._layouts[0], "render_animation", return_value=fake_frames),
            patch.object(coordinator.renderer, "to_gif", return_value=oversized_gif),
        ):
            payload, png_data, filename = coordinator._render_display()

        assert filename == "dashboard.jpg"
        assert len(payload) <= MAX_IMAGE_SIZE
        assert payload[:3] == b"\xff\xd8\xff"  # JPEG magic
        assert png_data[:8] == b"\x89PNG\r\n\x1a\n"

    def test_an_unchanged_animated_screen_renders_once(
        self, hass, coordinator_device, animated_options
    ):
        """Every refresh re-renders; an unchanged loop costs no engine call.

        The upload dedupe compares the encoded bytes, which spares the
        flash but not the CPU: the loop itself is remembered per layout.
        """
        from custom_components.geekmagic.animation import frame_timing
        from custom_components.geekmagic.htmldoc import render_layers_image

        coordinator = GeekMagicCoordinator(hass, coordinator_device, animated_options)
        with patch(
            "custom_components.geekmagic.layouts.base.render_layers_image",
            wraps=render_layers_image,
        ) as engine:
            first = coordinator._render_display()
            second = coordinator._render_display()

        assert first[2] == "dashboard.gif"
        assert second == first
        assert engine.call_count == frame_timing(None).frame_count

    def test_animations_disabled_renders_still(self, hass, coordinator_device, animated_options):
        """With the Animations switch off, the still JPEG path is unchanged."""
        from custom_components.geekmagic.const import CONF_ENABLE_ANIMATIONS

        options = {**animated_options, CONF_ENABLE_ANIMATIONS: False}
        coordinator = GeekMagicCoordinator(hass, coordinator_device, options)
        with patch.object(coordinator.renderer, "to_gif") as mock_gif:
            payload, _png_data, filename = coordinator._render_display()

        assert filename == "dashboard.jpg"
        assert payload[:3] == b"\xff\xd8\xff"
        mock_gif.assert_not_called()


class TestSkipUnchangedUploads:
    """An unchanged frame is not re-uploaded (issue #96: flash wear).

    Renders are deterministic, so the same screen yields the same payload
    bytes. Re-uploading it every refresh is one flash write per cycle for
    nothing; the coordinator skips it while the last successful push is
    recent, the device answered this cycle, and nothing invalidated it.
    """

    CUSTOM_THEME = 3

    @pytest.fixture
    def device(self):
        """A reachable device showing our dashboard in its custom theme."""
        device = MagicMock()
        device.host = "192.168.1.100"
        device.model = "unknown"
        device.capabilities.brightness_range = (0, 100)
        device.display_rendered_dashboard = AsyncMock()
        device.set_brightness = AsyncMock()
        device.set_theme_custom = AsyncMock()
        device.get_brightness = AsyncMock(return_value=50)
        device.get_space = AsyncMock(return_value=None)
        device.get_state = AsyncMock(
            return_value=DeviceState(
                theme=self.CUSTOM_THEME, brightness=50, current_image="/image/dashboard.jpg"
            )
        )
        device.is_custom_theme = MagicMock(side_effect=lambda theme: theme == self.CUSTOM_THEME)
        device.is_builtin_theme = MagicMock(
            side_effect=lambda theme: theme is not None and theme != self.CUSTOM_THEME
        )
        device.test_connection = AsyncMock(
            return_value=ConnectionResult(success=True, error="none", message="OK")
        )
        return device

    @pytest.fixture
    def options(self):
        """Simple single-screen options."""
        return {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        }

    @pytest.fixture
    def coordinator(self, hass, device, options):
        """A coordinator whose refresh requests are recorded, not run."""
        coordinator = GeekMagicCoordinator(hass, device, options)
        coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]
        return coordinator

    @staticmethod
    async def _cycle(coordinator, frame: bytes = b"frame1", filename: str = "dashboard.jpg"):
        """Run one update cycle whose render produces ``frame``."""
        with patch.object(
            coordinator, "_render_display", return_value=(frame, b"png:" + frame, filename)
        ):
            return await coordinator._async_update_data()

    @staticmethod
    def _uploads(device) -> list[bytes]:
        return [
            call.args[0].image_data for call in device.display_rendered_dashboard.await_args_list
        ]

    @pytest.mark.asyncio
    async def test_unchanged_frame_is_not_reuploaded(self, coordinator, device):
        """The second identical frame is skipped, and the cycle is a success."""
        await self._cycle(coordinator)
        first_time = coordinator.last_update_time

        result = await self._cycle(coordinator)

        assert self._uploads(device) == [b"frame1"]
        assert result["success"] is True
        assert result["uploaded"] is False
        assert coordinator.last_update_success is True
        assert first_time is not None
        assert coordinator.last_update_time is not None
        assert coordinator.last_update_time >= first_time
        assert coordinator._device_offline is False

    @pytest.mark.asyncio
    async def test_changed_frame_is_uploaded(self, coordinator, device):
        """A different frame is pushed; going back to the first one is too."""
        await self._cycle(coordinator, b"frame1")
        result = await self._cycle(coordinator, b"frame2")
        await self._cycle(coordinator, b"frame1")

        assert result["uploaded"] is True
        assert self._uploads(device) == [b"frame1", b"frame2", b"frame1"]

    @pytest.mark.asyncio
    async def test_same_bytes_under_another_filename_are_uploaded(self, coordinator, device):
        """The filename (JPEG vs GIF) is part of what the device shows."""
        await self._cycle(coordinator, b"frame1", "dashboard.jpg")
        await self._cycle(coordinator, b"frame1", "dashboard.gif")

        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_unchanged_frame_is_repushed_after_the_interval(
        self, coordinator, device, freezer
    ):
        """The device may have rebooted or lost the image: re-push periodically."""
        await self._cycle(coordinator)

        freezer.tick(timedelta(seconds=FORCED_REPUSH_INTERVAL - 1))
        await self._cycle(coordinator)
        assert len(self._uploads(device)) == 1

        freezer.tick(timedelta(seconds=1))
        await self._cycle(coordinator)
        assert len(self._uploads(device)) == 2

        # The re-push restarts the interval
        freezer.tick(timedelta(seconds=FORCED_REPUSH_INTERVAL - 1))
        await self._cycle(coordinator)
        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_failed_state_read_pushes_so_an_offline_device_is_caught(
        self, coordinator, device
    ):
        """A skip needs proof the device is there: without it, the push runs
        and its failure marks the device offline as before."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        await self._cycle(coordinator)

        device.get_state = AsyncMock(side_effect=TimeoutError("unreachable"))
        device.display_rendered_dashboard = AsyncMock(side_effect=TimeoutError("unreachable"))
        with pytest.raises(UpdateFailed):
            await self._cycle(coordinator)

        device.display_rendered_dashboard.assert_awaited_once()
        assert coordinator.last_update_success is False
        assert coordinator._device_offline is True

    @pytest.mark.asyncio
    async def test_state_without_evidence_still_skips(self, coordinator, device):
        """Firmware that reports neither theme nor image cannot contradict."""
        device.get_state = AsyncMock(
            return_value=DeviceState(theme=None, brightness=None, current_image=None)
        )
        await self._cycle(coordinator)
        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 1

    @pytest.mark.asyncio
    async def test_device_switched_to_builtin_theme_forces_a_push(self, coordinator, device):
        """A built-in mode picked on the device itself gets our frame back."""
        coordinator.set_display_mode("custom", 0)  # HA views are authoritative
        await self._cycle(coordinator)

        device.get_state = AsyncMock(
            return_value=DeviceState(theme=1, brightness=50, current_image="/image/dashboard.jpg")
        )
        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_reported_image_name_does_not_force_a_push(self, coordinator, device):
        """The reported image is not evidence: the Pro never selects ours."""
        device.get_state = AsyncMock(
            return_value=DeviceState(
                theme=self.CUSTOM_THEME, brightness=50, current_image="/image/cat.jpg"
            )
        )
        await self._cycle(coordinator)
        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 1

    @pytest.mark.asyncio
    async def test_failed_upload_forces_the_next_push(self, coordinator, device):
        """A frame that may only partly have reached the device is re-sent."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        await self._cycle(coordinator)
        device.display_rendered_dashboard = AsyncMock(side_effect=Exception("boom"))
        with pytest.raises(UpdateFailed):
            await self._cycle(coordinator, b"frame2")

        device.display_rendered_dashboard = AsyncMock()
        await self._cycle(coordinator, b"frame2")
        await self._cycle(coordinator, b"frame2")

        assert self._uploads(device) == [b"frame2"]

    @pytest.mark.asyncio
    async def test_failed_first_upload_of_a_frame_forces_its_next_push(self, coordinator, device):
        """The same frame failing then succeeding is pushed both times."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        device.display_rendered_dashboard = AsyncMock(side_effect=Exception("boom"))
        with pytest.raises(UpdateFailed):
            await self._cycle(coordinator)

        device.display_rendered_dashboard = AsyncMock()
        await self._cycle(coordinator)

        assert self._uploads(device) == [b"frame1"]

    @pytest.mark.asyncio
    async def test_failed_render_forces_the_next_push(self, coordinator, device):
        """Any failed cycle forgets the last push."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        await self._cycle(coordinator)
        with (
            patch.object(coordinator, "_render_display", side_effect=RuntimeError("boom")),
            pytest.raises(UpdateFailed),
        ):
            await coordinator._async_update_data()

        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_reconnect_after_offline_forces_a_push(self, coordinator, device):
        """Whatever a device shows after an outage is re-pushed."""
        await self._cycle(coordinator)
        coordinator._device_offline = True
        coordinator._consecutive_failures = 3

        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 2
        device.test_connection.assert_awaited_once()

    @pytest.mark.parametrize(
        "action",
        [
            pytest.param(lambda c, o: c.update_options(o), id="options-change"),
            pytest.param(lambda c, o: c.async_refresh_display(), id="refresh-button"),
            pytest.param(lambda c, o: c.async_reload_views(), id="views-reloaded"),
            pytest.param(lambda c, o: c.set_display_mode("custom", 0), id="display-mode"),
            pytest.param(lambda c, o: c.set_display_mode("builtin", 1), id="builtin-mode"),
            pytest.param(lambda c, o: c.async_set_active(True), id="resume"),
            pytest.param(lambda c, o: c.trigger_notification({"duration": 60}), id="notify"),
            pytest.param(lambda c, o: c._clear_notification(), id="notify-end"),
        ],
    )
    @pytest.mark.asyncio
    async def test_invalidation_forces_the_next_push(self, coordinator, device, options, action):
        """Each of these makes the next cycle push even an identical frame."""
        await self._cycle(coordinator)
        await self._cycle(coordinator)
        assert len(self._uploads(device)) == 1

        result = action(coordinator, options)
        if result is not None:
            await result
        if coordinator._notification_clear_handle is not None:
            coordinator._notification_clear_handle.cancel()
        # Keep rendering the same frame, in custom mode
        coordinator._notification_expiry = 0
        coordinator._display_mode = "custom"

        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_screen_change_from_builtin_forces_a_push(self, coordinator, device):
        """Leaving a built-in mode for a view puts our frame back."""
        await self._cycle(coordinator)
        coordinator._display_mode = "builtin"

        await coordinator.async_set_screen(0)
        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_view_cycling_out_of_builtin_forces_a_push(self, hass, device, options):
        """View Cycling leaving a built-in mode puts our frame back (issue #126)."""
        screen = options[CONF_SCREENS][0]
        coordinator = GeekMagicCoordinator(
            hass,
            device,
            {
                **options,
                CONF_SCREEN_CYCLE_INTERVAL: 30,
                CONF_SCREENS: [screen, {**screen, "name": "Second"}],
            },
        )
        await self._cycle(coordinator)
        # A record left over from before the built-in took the screen
        coordinator._display_mode = "builtin"
        coordinator._last_screen_change -= 31

        result = await self._cycle(coordinator)

        assert coordinator.display_mode == "custom"
        assert result["uploaded"] is True
        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_device_found_in_builtin_mode_is_repushed_on_return(self, coordinator, device):
        """A device found in a built-in mode is re-pushed when we take over."""
        await self._cycle(coordinator)
        device.get_state = AsyncMock(
            return_value=DeviceState(theme=1, brightness=50, current_image=None)
        )
        result = await self._cycle(coordinator)
        assert result["builtin_mode"] is True

        device.get_state = AsyncMock(
            return_value=DeviceState(
                theme=self.CUSTOM_THEME, brightness=50, current_image="/image/dashboard.jpg"
            )
        )
        coordinator._display_mode = "custom"
        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 2

    @pytest.mark.asyncio
    async def test_invalidation_during_an_upload_is_not_lost(self, coordinator, device, options):
        """An invalidation that lands while a push is in flight still counts."""
        device.display_rendered_dashboard = AsyncMock(
            side_effect=lambda _request: coordinator.update_options(options)
        )
        await self._cycle(coordinator)
        device.display_rendered_dashboard = AsyncMock()

        await self._cycle(coordinator)

        device.display_rendered_dashboard.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_refresh_button_invalidates_even_if_theme_switch_fails(self, coordinator, device):
        """The manual refresh's re-push survives a failing theme switch."""
        await self._cycle(coordinator)
        device.set_theme_custom = AsyncMock(side_effect=TimeoutError("busy"))

        with pytest.raises(TimeoutError):
            await coordinator.async_refresh_display()
        await self._cycle(coordinator)

        assert len(self._uploads(device)) == 2


def _ultra_profile():
    """Stock Ultra whose /app.json keeps naming an image that isn't ours."""
    transport = FakeTransport(
        {
            "/app.json": {"theme": "3", "brt": "50", "img": "/image/old.jpg"},
            "/space.json": {"total": 1000, "free": 400},
            "/brt.json": {"brt": "50"},
        }
    )
    return StockUltraProfile(transport), transport


def _pro_profile():
    """Stock Pro with a readable state path; album display never selects ours."""
    transport = FakeTransport(
        {
            "/.sys/app.json": {"theme": "4", "brt": "50", "img": "/image/cat.jpg"},
            "/.sys/brt.json": {"brt": "50"},
            "/space.json": {"total": 1000, "free": 400},
        }
    )
    return StockProProfile(transport), transport


def _pro_profile_without_state():
    """Stock Pro whose state paths 404: the state is synthesized."""
    transport = FakeTransport(
        {
            "/.sys/brt.json": {"brt": "50"},
            "/space.json": {"total": 1000, "free": 400},
        }
    )
    return StockProProfile(transport), transport


def _legacy_profile():
    """Legacy web-form firmware read field by field."""
    transport = FakeTransport(text_by_path={"/home?num=1": "2", "/home?num=8": "50"})
    return WeatherClockLegacyProfile(transport), transport


@pytest.mark.parametrize(
    "make_profile",
    [_ultra_profile, _pro_profile, _pro_profile_without_state, _legacy_profile],
    ids=["ultra", "pro", "pro-no-state", "legacy"],
)
@pytest.mark.asyncio
async def test_unchanged_frame_is_uploaded_once_through_real_profiles(hass, make_profile):
    """End to end through the firmware adapters: one upload, then skips."""
    profile, transport = make_profile()
    device = GeekMagicDevice(transport.host)
    device.transport = transport
    device.profile = profile
    coordinator = GeekMagicCoordinator(
        hass,
        device,
        {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        },
    )

    with patch.object(
        coordinator, "_render_display", return_value=(b"frame", b"png", "dashboard.jpg")
    ):
        results = [await coordinator._async_update_data() for _ in range(3)]

    assert [r["uploaded"] for r in results] == [True, False, False]
    assert len(transport.uploads) == 1
    assert coordinator.last_update_success is True


@pytest.mark.asyncio
async def test_pro_brightness_poll_reports_the_percentage(hass) -> None:
    """The Pro poll undoes the inverted read-back (issue #172)."""
    profile, transport = _pro_profile()
    device = GeekMagicDevice(transport.host)
    device.transport = transport
    device.profile = profile
    coordinator = GeekMagicCoordinator(
        hass,
        device,
        {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        },
    )

    await coordinator.async_set_brightness(66)
    assert ("/set?brt=66", "brightness update") in transport.checked

    # The firmware stores a 66% write as 189; the next poll must report 66%.
    transport.json_by_path["/.sys/brt.json"] = {"brt": "189"}
    coordinator._device_brightness = None
    with patch.object(
        coordinator, "_render_display", return_value=(b"frame", b"png", "dashboard.jpg")
    ):
        await coordinator._async_update_data()

    assert coordinator.device_brightness_percent == 66


class TestBuiltinModeUploadRace:
    """Regression tests for issue #344: frame uploads racing built-in mode selection."""

    @staticmethod
    def _options() -> dict[str, object]:
        return {
            CONF_REFRESH_INTERVAL: 10,
            CONF_SCREENS: [
                {
                    "name": "Test",
                    CONF_LAYOUT: LAYOUT_GRID_2X2,
                    CONF_WIDGETS: [{"type": "clock", "slot": 0}],
                }
            ],
        }

    @pytest.mark.asyncio
    async def test_display_select_builtin_mode_not_clobbered_by_inflight_upload(
        self, hass, coordinator_device
    ) -> None:
        """Selecting a built-in mode while an upload is in flight wins on the device."""
        import asyncio

        from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect

        device_theme = 3
        theme_calls: list[int] = []
        upload_started = asyncio.Event()
        allow_upload_finish = asyncio.Event()

        async def slow_display_rendered_dashboard(_request) -> None:
            nonlocal device_theme
            # Simulate slow POST /doUpload followed by set_image() -> set_theme_custom().
            upload_started.set()
            await allow_upload_finish.wait()
            device_theme = 3
            theme_calls.append(3)

        async def set_theme(theme: int) -> None:
            nonlocal device_theme
            device_theme = theme
            theme_calls.append(theme)

        coordinator_device.builtin_modes = {"Weather Clock Today": 1, "Photo Album": 7}
        coordinator_device.display_rendered_dashboard = AsyncMock(
            side_effect=slow_display_rendered_dashboard
        )
        coordinator_device.set_theme = AsyncMock(side_effect=set_theme)

        config_entry = MagicMock()
        config_entry.entry_id = "test_entry"
        config_entry.title = "Test Display"
        coordinator = GeekMagicCoordinator(
            hass, coordinator_device, self._options(), config_entry=config_entry
        )
        coordinator.config_entry = config_entry
        select = GeekMagicDisplaySelect(coordinator)
        select.hass = hass
        object.__setattr__(select, "async_write_ha_state", MagicMock())

        with (
            patch.object(
                coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
            ),
            patch.object(coordinator, "async_request_refresh", AsyncMock()),
        ):
            update_task = asyncio.create_task(coordinator._async_update_data())
            await upload_started.wait()

            # User switches Display select to built-in theme 7 while upload is in flight.
            select_task = asyncio.create_task(select.async_select_option("Photo Album"))
            await asyncio.sleep(0)
            # The theme switch must wait for the in-flight push rather than racing ahead of it.
            assert theme_calls == []

            allow_upload_finish.set()
            await asyncio.gather(update_task, select_task)

        assert device_theme == 7
        assert theme_calls == [3, 7]
        assert coordinator.display_mode == "builtin"
        assert coordinator.builtin_theme == 7
        assert coordinator._last_push is None

    @pytest.mark.asyncio
    async def test_builtin_mode_selected_during_executor_render_skips_upload(
        self, hass, coordinator_device
    ) -> None:
        """Switching to built-in mode while rendering in the executor aborts the push."""
        import asyncio

        render_started = asyncio.Event()
        allow_render_finish = asyncio.Event()
        device_theme = 3

        async def set_theme(theme: int) -> None:
            nonlocal device_theme
            device_theme = theme

        coordinator_device.set_theme = AsyncMock(side_effect=set_theme)
        coordinator = GeekMagicCoordinator(hass, coordinator_device, self._options())

        async def slow_executor_job(_func, *_args):
            render_started.set()
            await allow_render_finish.wait()
            return (b"jpeg", b"png", "dashboard.jpg")

        with patch.object(hass, "async_add_executor_job", side_effect=slow_executor_job):
            update_task = asyncio.create_task(coordinator._async_update_data())
            await render_started.wait()

            await coordinator.async_set_builtin_mode(7)
            assert device_theme == 7

            allow_render_finish.set()
            result = await update_task

        coordinator_device.display_rendered_dashboard.assert_not_awaited()
        assert device_theme == 7
        assert coordinator.display_mode == "builtin"
        assert coordinator.builtin_theme == 7
        assert coordinator.last_image is None
        assert result["builtin_mode"] is True
        assert result["theme"] == 7

    @pytest.mark.asyncio
    async def test_builtin_mode_selected_during_gather_inputs_skips_render_and_upload(
        self, hass, coordinator_device
    ) -> None:
        """Switching to built-in mode while gathering inputs skips render and upload."""
        import asyncio

        gather_started = asyncio.Event()
        allow_gather_finish = asyncio.Event()
        coordinator_device.set_theme = AsyncMock()
        coordinator = GeekMagicCoordinator(hass, coordinator_device, self._options())

        async def slow_gather(_screen: int) -> None:
            gather_started.set()
            await allow_gather_finish.wait()

        render_mock = MagicMock(return_value=(b"jpeg", b"png", "dashboard.jpg"))
        with (
            patch.object(coordinator, "_async_gather_inputs", side_effect=slow_gather),
            patch.object(coordinator, "_render_display", render_mock),
        ):
            update_task = asyncio.create_task(coordinator._async_update_data())
            await gather_started.wait()

            await coordinator.async_set_builtin_mode(5)
            allow_gather_finish.set()
            result = await update_task

        render_mock.assert_not_called()
        coordinator_device.display_rendered_dashboard.assert_not_awaited()
        assert coordinator.display_mode == "builtin"
        assert coordinator.builtin_theme == 5
        assert result["builtin_mode"] is True

    @pytest.mark.asyncio
    async def test_stale_render_dropped_when_mode_bounces_during_executor_render(
        self, hass, coordinator_device
    ) -> None:
        """A render whose push epoch changed before acquiring the lock is not uploaded."""
        import asyncio

        render_started = asyncio.Event()
        allow_render_finish = asyncio.Event()
        coordinator_device.set_theme = AsyncMock()
        coordinator = GeekMagicCoordinator(hass, coordinator_device, self._options())

        async def slow_executor_job(_func, *_args):
            render_started.set()
            await allow_render_finish.wait()
            return (b"stale-jpeg", b"stale-png", "dashboard.jpg")

        with patch.object(hass, "async_add_executor_job", side_effect=slow_executor_job):
            update_task = asyncio.create_task(coordinator._async_update_data())
            await render_started.wait()

            # User bounces builtin -> custom while the old frame is still rendering.
            await coordinator.async_set_builtin_mode(7)
            coordinator.set_display_mode("custom", 0)

            allow_render_finish.set()
            result = await update_task

        coordinator_device.display_rendered_dashboard.assert_not_awaited()
        assert result["uploaded"] is False
        assert result["stale"] is True
        assert coordinator.last_image is None

    @pytest.mark.asyncio
    async def test_notification_restore_builtin_serialized_with_inflight_upload(
        self, hass, coordinator_device
    ) -> None:
        """Restoring a built-in theme after a notification cannot be clobbered by an upload."""
        import asyncio

        device_theme = 3
        theme_calls: list[int] = []
        upload_started = asyncio.Event()
        allow_upload_finish = asyncio.Event()

        async def slow_display_rendered_dashboard(_request) -> None:
            nonlocal device_theme
            upload_started.set()
            await allow_upload_finish.wait()
            device_theme = 3
            theme_calls.append(3)

        async def set_theme(theme: int) -> None:
            nonlocal device_theme
            device_theme = theme
            theme_calls.append(theme)

        coordinator_device.display_rendered_dashboard = AsyncMock(
            side_effect=slow_display_rendered_dashboard
        )
        coordinator_device.set_theme = AsyncMock(side_effect=set_theme)
        coordinator = GeekMagicCoordinator(hass, coordinator_device, self._options())

        with (
            patch.object(
                coordinator, "_render_display", return_value=(b"jpeg", b"png", "dashboard.jpg")
            ),
            patch.object(coordinator, "async_request_refresh", AsyncMock()),
        ):
            update_task = asyncio.create_task(coordinator._async_update_data())
            await upload_started.wait()

            restore_task = asyncio.create_task(coordinator._async_finish_notification(4))
            await asyncio.sleep(0)
            assert theme_calls == []

            allow_upload_finish.set()
            await asyncio.gather(update_task, restore_task)

        assert device_theme == 4
        assert theme_calls == [3, 4]
        assert coordinator.display_mode == "builtin"
        assert coordinator.builtin_theme == 4
