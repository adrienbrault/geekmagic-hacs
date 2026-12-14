"""Shared utilities for widgets."""

from __future__ import annotations

import contextlib
import json
import logging
import math
from datetime import UTC, datetime, tzinfo
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_LOGGER = logging.getLogger(__name__)

# Path to HA icon JSON files
_HA_ICONS_DIR = Path(__file__).parent.parent / "data" / "ha_icons"

# States considered "on" for binary sensors and similar entities. "locked" is
# deliberately absent: it is the resting state of a lock, and Home Assistant
# reports a lock as active when it is *unlocked* (see
# ``BINARY_SENSOR_TRANSLATIONS["lock"]`` and ``history.BINARY_OFF_STATES``).
# Listing both spellings made every lock read as on, whichever way it was.
ON_STATES = frozenset({"on", "true", "home", "open", "unlocked", "up", "1"})

# Binary sensor device class state translations
# Maps device_class to (on_state, off_state) display strings
# Aligned with Home Assistant core: homeassistant/components/binary_sensor/strings.json
BINARY_SENSOR_TRANSLATIONS: dict[str, tuple[str, str]] = {
    # Door/window/opening sensors
    "door": ("Open", "Closed"),
    "garage_door": ("Open", "Closed"),
    "window": ("Open", "Closed"),
    "opening": ("Open", "Closed"),
    # Motion/presence sensors
    "motion": ("Detected", "Clear"),
    "presence": ("Home", "Not home"),
    "occupancy": ("Detected", "Clear"),
    # Connectivity
    "connectivity": ("Connected", "Disconnected"),
    # Power/plug
    "plug": ("Plugged in", "Unplugged"),
    "power": ("On", "Off"),
    # Lock (inverted - on = unlocked = bad for security)
    "lock": ("Unlocked", "Locked"),
    # Safety/problem
    "safety": ("Unsafe", "Safe"),
    "problem": ("Problem", "OK"),
    "tamper": ("Tampering detected", "Clear"),
    # Battery
    "battery": ("Low", "Normal"),
    "battery_charging": ("Charging", "Not charging"),
    # Environmental detection
    "carbon_monoxide": ("Detected", "Clear"),
    "smoke": ("Detected", "Clear"),
    "gas": ("Detected", "Clear"),
    "moisture": ("Wet", "Dry"),
    "cold": ("Cold", "Normal"),
    "heat": ("Hot", "Normal"),
    "light": ("Detected", "Clear"),
    # Activity detection
    "running": ("Running", "Not running"),
    "moving": ("Moving", "Not moving"),
    "vibration": ("Detected", "Clear"),
    "sound": ("Detected", "Clear"),
    # Updates
    "update": ("Update available", "Up-to-date"),
}


@lru_cache(maxsize=32)
def _load_ha_icons(component: str) -> dict | None:
    """Load icon definitions from HA JSON file.

    Uses LRU cache to avoid repeated disk reads.

    Args:
        component: Component name (e.g., "binary_sensor", "light")

    Returns:
        Parsed JSON dict or None if file doesn't exist
    """
    icon_file = _HA_ICONS_DIR / f"{component}.json"
    if not icon_file.exists():
        return None
    try:
        with icon_file.open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        _LOGGER.warning("Failed to load icons for %s: %s", component, e)
        return None


def _get_binary_sensor_icon_from_json(
    state: str,
    device_class: str,
) -> str | None:
    """Get binary sensor icon from HA JSON data.

    Args:
        state: Entity state ("on" or "off")
        device_class: Binary sensor device class

    Returns:
        MDI icon string or None
    """
    icons_data = _load_ha_icons("binary_sensor")
    if not icons_data:
        return None

    entity_component = icons_data.get("entity_component", {})
    device_class_data = entity_component.get(device_class)
    if not device_class_data:
        return None

    # For binary sensors: default = off, state.on = on
    if state.lower() == "on":
        return device_class_data.get("state", {}).get("on")
    return device_class_data.get("default")


def _get_domain_icon_from_json(
    domain: str,
    state: str,
    device_class: str | None = None,
) -> str | None:
    """Get domain-specific icon from HA JSON data.

    Supports state-specific icons for domains like light, switch, fan, lock.

    Args:
        domain: Entity domain (e.g., "light", "switch")
        state: Entity state
        device_class: Optional device class for device_class-specific icons

    Returns:
        MDI icon string or None
    """
    icons_data = _load_ha_icons(domain)
    if not icons_data:
        return None

    entity_component = icons_data.get("entity_component", {})

    # Check device_class specific icons first (for domains like switch with outlet class)
    if device_class:
        dc_data = entity_component.get(device_class)
        if dc_data:
            # Check for state-specific icon
            state_icon = dc_data.get("state", {}).get(state.lower())
            if state_icon:
                return state_icon
            # Fall back to default for this device class
            return dc_data.get("default")

    # Check default entity component ("_")
    default_data = entity_component.get("_")
    if not default_data:
        return None

    # Check for state-specific icon (e.g., "off" -> "mdi:lightbulb-off")
    state_icon = default_data.get("state", {}).get(state.lower())
    if state_icon:
        return state_icon

    # Return default icon (typically the "on" state icon)
    return default_data.get("default")


def get_domain_state_icon(
    domain: str,
    state: str,
    device_class: str | None = None,
) -> str | None:
    """Get the appropriate icon for a domain-based entity based on its state.

    Reads from HA icon JSON files for accurate, up-to-date icons.

    Args:
        domain: Entity domain (light, switch, etc.)
        state: Entity state ("on", "off", etc.)
        device_class: Optional device class for device_class-specific icons

    Returns:
        MDI icon string, or None if no specific icon defined
    """
    return _get_domain_icon_from_json(domain, state, device_class)


def resolve_entity_icon(
    domain: str,
    state: str,
    device_class: str | None = None,
    icon: str | None = None,
    *,
    domain_default: bool = True,
) -> str | None:
    """The icon to paint for an entity, most specific source first.

    Order: a binary sensor's device-class state icon, then an explicit
    ``icon`` attribute (HA's entity-registry override), then the domain's
    own state→icon map. With ``domain_default`` (the default) the domain's
    plain glyph is the last resort, so an Entity card always has identity
    to show; Status rows pass False to keep their icon-less dot.
    """
    if domain == "binary_sensor":
        derived = get_binary_sensor_icon(state, device_class)
        if derived:
            return derived
    if icon:
        return icon
    derived = get_domain_state_icon(domain, state, device_class)
    if derived:
        return derived
    # Status rows paint a tinted dot rather than a misleading default glyph.
    return _get_domain_icon(domain) if domain_default else None


def get_binary_sensor_icon(
    state: str,
    device_class: str | None,
) -> str | None:
    """Get the appropriate icon for a binary sensor based on its state.

    Reads from HA icon JSON files for accurate, up-to-date icons.

    Args:
        state: Raw entity state ("on", "off", etc.)
        device_class: Binary sensor device class (door, motion, etc.)

    Returns:
        MDI icon string, or None if no specific icon defined
    """
    if device_class is None:
        return None

    return _get_binary_sensor_icon_from_json(state, device_class)


def translate_binary_state(
    state: str,
    device_class: str | None,
) -> str:
    """Translate binary sensor state based on device class.

    For binary sensors, converts generic "on"/"off" states to
    human-readable values based on the device_class attribute.

    Examples:
        - door + "on" -> "Open"
        - door + "off" -> "Closed"
        - motion + "on" -> "Detected"
        - motion + "off" -> "Clear"

    Args:
        state: Raw entity state ("on", "off", etc.)
        device_class: Binary sensor device class (door, motion, etc.)

    Returns:
        Translated state string, or original state if no translation available
    """
    if device_class is None:
        return state

    translations = BINARY_SENSOR_TRANSLATIONS.get(device_class)
    if translations is None:
        return state

    on_state, off_state = translations
    state_lower = state.lower()

    if state_lower == "on":
        return on_state
    if state_lower == "off":
        return off_state

    return state


def truncate_text(
    text: str,
    max_chars: int,
    style: str = "end",
    ellipsis: str = "…",
) -> str:
    """Truncate text if it exceeds max_chars.

    Args:
        text: Text to truncate
        max_chars: Maximum number of characters
        style: Truncation style:
            - "end": "very long text" -> "very lon…"
            - "middle": "very long text" -> "very…ext"
            - "start": "very long text" -> "…ng text"
        ellipsis: String to use for truncation (default: "…")

    Returns:
        Original text if short enough, otherwise truncated
    """
    if len(text) <= max_chars:
        return text

    available = max_chars - len(ellipsis)
    if available <= 0:
        return ellipsis[:max_chars]

    if style == "middle":
        # Show beginning and end: "very..ext"
        start_len = (available + 1) // 2  # Slightly favor start
        end_len = available - start_len
        if end_len > 0:
            return text[:start_len] + ellipsis + text[-end_len:]
        return text[:start_len] + ellipsis
    if style == "start":
        # Show end: "..ng text"
        return ellipsis + text[-available:].lstrip()
    # Default: show start: "very lo.." — never "very " + ellipsis, a
    # space before the mark reads as a floating dot-dot-dot.
    return text[:available].rstrip() + ellipsis


def format_number(
    value: float | str,
    precision: int = 1,
    threshold: float = 1000,
) -> str:
    """Format large numbers with K/M/B suffixes.

    Examples:
        - 500 -> "500"
        - 1000 -> "1k"
        - 1500 -> "1.5k"
        - 12000 -> "12k"
        - 1000000 -> "1M"
        - 1500000 -> "1.5M"
        - 1000000000 -> "1B"
    - 999950 -> "1M" (the mantissa rounds up, so the suffix moves with it)

    Args:
        value: Number to format (can be float, int, or string)
        precision: Decimal places for formatted numbers (default: 1)
        threshold: Minimum value to start abbreviating (default: 1000)

    Returns:
        Formatted string
    """
    # Convert to float if string
    if isinstance(value, str):
        try:
            value = float(value)
        except (ValueError, TypeError):
            return str(value)  # Return original string if not a number

    # Handle negative numbers
    if value < 0:
        return "-" + format_number(-value, precision, threshold)

    # Don't abbreviate small numbers
    if abs(value) < threshold:
        # Return integer if whole number, otherwise with decimals
        if value == int(value):
            return str(int(value))
        return f"{value:.{precision}f}".rstrip("0").rstrip(".")

    # Define suffixes and their magnitudes
    suffixes = [
        (1_000_000_000_000, "T"),  # Trillion
        (1_000_000_000, "B"),  # Billion
        (1_000_000, "M"),  # Million
        (1_000, "k"),  # Thousand
    ]

    # The suffix the raw magnitude earns ...
    chosen = next(
        (index for index, (magnitude, _) in enumerate(suffixes) if abs(value) >= magnitude),
        len(suffixes) - 1,
    )
    formatted = value / suffixes[chosen][0]
    # ... but the mantissa is rounded for display, which can carry it to
    # 1000: 999,950 is "999.95k", shown at one decimal place as
    # "1000.0k" — a unit that reads wrong for a value under a million.
    # Step up to the next suffix instead. The largest one has nowhere to
    # step up to and keeps its mantissa rather than inventing a unit.
    if chosen > 0 and float(f"{formatted:.{precision}f}") >= 1000:
        chosen -= 1
        formatted = value / suffixes[chosen][0]

    # Remove trailing zeros
    result = f"{formatted:.{precision}f}".rstrip("0").rstrip(".")
    return f"{result}{suffixes[chosen][1]}"


def calculate_percent(
    value: float,
    min_val: float,
    max_val: float,
) -> float:
    """Calculate percentage in range [0, 100].

    Args:
        value: Current value
        min_val: Minimum value (0%)
        max_val: Maximum value (100%)

    Returns:
        Percentage clamped to [0, 100]
    """
    value_range = max_val - min_val
    if value_range <= 0:
        return 0.0
    return max(0.0, min(100.0, ((value - min_val) / value_range) * 100))


def _get_domain_icon(domain: str) -> str | None:
    """Get default icon for a domain.

    First tries to load from HA JSON file, then falls back to hardcoded defaults
    for domains that don't have icons.json files.

    Args:
        domain: Entity domain

    Returns:
        MDI icon string or None
    """
    # Try to get from JSON first
    icons_data = _load_ha_icons(domain)
    if icons_data:
        entity_component = icons_data.get("entity_component", {})
        default_data = entity_component.get("_")
        if default_data and "default" in default_data:
            return default_data["default"]

    # Fallback for domains without icons.json or without entity_component._
    fallback_icons = {
        "sensor": "mdi:eye",
        "binary_sensor": "mdi:checkbox-blank-circle",
        "climate": "mdi:thermostat",
        "camera": "mdi:camera",
        "weather": "mdi:weather-partly-cloudy",
        "person": "mdi:account",
        "device_tracker": "mdi:crosshairs-gps",
        "scene": "mdi:palette",
        "input_number": "mdi:ray-vertex",
        "input_select": "mdi:format-list-bulleted",
        "input_text": "mdi:form-textbox",
        "input_datetime": "mdi:calendar-clock",
        "input_button": "mdi:gesture-tap-button",
        "counter": "mdi:counter",
        "timer": "mdi:timer",
        "calendar": "mdi:calendar",
        "alarm_control_panel": "mdi:shield-home",
        "number": "mdi:ray-vertex",
        "select": "mdi:format-list-bulleted",
        "button": "mdi:gesture-tap-button",
        "text": "mdi:form-textbox",
        "update": "mdi:package-up",
        "remote": "mdi:remote",
        "lawn_mower": "mdi:robot-mower",
        "valve": "mdi:valve",
    }
    return fallback_icons.get(domain)


def stored_rgb(value: object) -> tuple[int, int, int] | None:
    """A stored colour as an RGB tuple, or None when it isn't one.

    The panel saves ``[r, g, b]``, but a view can be hand-edited, imported
    or migrated, so the value may be anything: a two-channel list, a
    string, ``null`` channels. An unreadable colour is dropped — the
    caller falls back to its theme accent — instead of raising, and the
    channels are clamped so a stored ``300`` cannot emit invalid CSS.
    """
    if not isinstance(value, list | tuple) or len(value) != 3:
        return None
    try:
        red, green, blue = (int(channel) for channel in value)
    except (TypeError, ValueError, OverflowError):
        return None
    return (max(0, min(255, red)), max(0, min(255, green)), max(0, min(255, blue)))


def parse_color(
    value: object,
    default: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Parse color value from config, converting lists to tuples.

    Handles colors from JSON (which come as lists) and ensures they are
    valid RGB tuples that PIL can use.

    Args:
        value: Color value (tuple, list, or None). Can be any type -
               invalid types will return the default.
        default: Default color to use if value is invalid

    Returns:
        Valid RGB color tuple
    """
    if value is None:
        return default
    if isinstance(value, tuple) and len(value) == 3:
        return value  # type: ignore[return-value]
    if isinstance(value, list) and len(value) == 3:
        try:
            # Type checker doesn't know list contains int-convertible values
            return (int(value[0]), int(value[1]), int(value[2]))  # type: ignore[arg-type]
        except (ValueError, TypeError):
            return default
    return default


def resolve_threshold_color(
    value: float,
    thresholds: list[dict[str, Any]] | None,
) -> tuple[int, int, int] | None:
    """Resolve an RGB color from threshold entries ``[{"value": ..., "color": [r, g, b]}]``.

    Picks the color of the highest threshold whose ``value`` is ``<= value``.
    Returns ``None`` if no thresholds are configured or none match.
    """
    if not thresholds or not isinstance(thresholds, list):
        return None

    valid: list[tuple[float, tuple[int, int, int]]] = []
    for entry in thresholds:
        if not isinstance(entry, dict):
            continue
        raw_val = entry.get("value", 0)
        raw_color = entry.get("color")
        # A bool is an int in Python, and ``float(True)`` would silently
        # read a stored ``true`` as a threshold of 1.
        if (
            isinstance(raw_val, bool)
            or not isinstance(raw_color, list | tuple)
            or len(raw_color) != 3
        ):
            continue
        try:
            threshold_val = float(raw_val)
            rgb = (
                max(0, min(255, int(raw_color[0]))),
                max(0, min(255, int(raw_color[1]))),
                max(0, min(255, int(raw_color[2]))),
            )
        except (TypeError, ValueError, OverflowError):
            # OverflowError: an infinite or huge channel (``int(1e400)``).
            continue
        if math.isfinite(threshold_val):
            valid.append((threshold_val, rgb))

    matching: tuple[int, int, int] | None = None
    for threshold_val, rgb in sorted(valid, key=lambda item: item[0]):
        if value >= threshold_val:
            matching = rgb
    return matching


def estimate_max_chars(
    available_width: int,
    char_width: int = 8,
    padding: int = 10,
) -> int:
    """Estimate maximum characters that fit in available width.

    Args:
        available_width: Available width in pixels
        char_width: Estimated average character width
        padding: Horizontal padding to account for

    Returns:
        Maximum number of characters
    """
    usable_width = available_width - 2 * padding
    return max(1, usable_width // char_width)


def format_value_with_unit(
    value: str | float,
    unit: str,
    separator: str = "",
    abbreviate: bool = False,
    threshold: float = 1000,
) -> str:
    """Format value with optional unit.

    Args:
        value: Value string or number
        unit: Unit string (can be empty)
        separator: Separator between value and unit
        abbreviate: Whether to abbreviate large numbers (1k, 1M, etc.)
        threshold: Minimum value to start abbreviating (default: 1000)

    Returns:
        Formatted string like "23.5°C" or "1.5k views"
    """
    # Abbreviate if requested
    if abbreviate and isinstance(value, (int, float)):
        value = format_number(value, threshold=threshold)
    elif abbreviate and isinstance(value, str):
        with contextlib.suppress(ValueError, TypeError):
            value = format_number(float(value), threshold=threshold)

    if unit:
        return f"{value}{separator}{unit}"
    return str(value)


# Timestamp formatting (issue #167) --------------------------------------
#
# Sensors with a datetime value show as a full ISO string ("2026-07-09
# 14:33:01") that never fits a 240x240 cell. These helpers let the entity
# widget render such values as a relative phrase ("in 1 hour", "2h ago")
# or a custom strftime pattern ("%H:%M"), matching what Lovelace offers.

# Valid values for the entity widget's ``timestamp_format`` option.
TIMESTAMP_FORMATS = frozenset({"default", "relative", "time", "date", "datetime", "custom"})

# Built-in strftime patterns keyed by ``timestamp_format``. ``default``,
# ``relative`` and ``custom`` are handled separately.
_TIMESTAMP_PATTERNS: dict[str, str] = {
    "time": "%H:%M",
    "date": "%b %d",
    "datetime": "%b %d %H:%M",
}

# Directive letters accepted in custom strftime patterns — the documented
# set plus the common glibc extensions (%e, %k, %l, %P, %R, %s, ...).
# ``strftime`` passes unknown directives through as literal text instead
# of raising, so a typo'd pattern would otherwise headline as garbage.
_STRFTIME_DIRECTIVES = frozenset("aAwdbBmyYHIpMSfzZjUWxXcGuVehCklPrRsDFntT")

# Flag/modifier characters allowed between ``%`` and the directive letter
# (padding/case flags plus the E/O locale modifiers).
_STRFTIME_FLAGS = frozenset("-_0^#EO")

# Relative thresholds in seconds. Kept small and glanceable — the device
# refreshes on an interval, so sub-minute precision would just churn.
_MINUTE = 60
_HOUR = 3600
_DAY = 86400
_MINUTES_PER_HOUR = 60
_HOURS_PER_DAY = 24


def parse_datetime(value: str) -> datetime | None:
    """Parse an ISO-8601 timestamp string, tolerating a trailing ``Z``.

    Returns ``None`` for anything that isn't a parseable timestamp so the
    caller can fall back to the raw value. A naive result (no offset in
    the source) is left naive; the caller decides the timezone.
    """
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    # ``datetime.fromisoformat`` only learned to accept ``Z`` in 3.11; the
    # integration targets 3.12+ but normalising keeps intent explicit.
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def format_relative_time(target: datetime, now: datetime) -> str:
    """Render ``target`` relative to ``now`` ("in 1 hour", "2h ago").

    Both datetimes are compared in UTC so mixing naive/aware values (a
    naive sensor timestamp against an aware ``now``) can't raise.
    """
    target_utc = _as_utc(target)
    now_utc = _as_utc(now)
    delta = (target_utc - now_utc).total_seconds()
    future = delta >= 0
    seconds = abs(delta)

    # Round first, then pick the unit: rounding 59m59s in minutes gives
    # 60, which has to read "1 hour" rather than "60 minutes". Each
    # branch below therefore tests the rounded count against its own
    # carry point (60 minutes, 24 hours), not the raw seconds.
    minutes = round(seconds / _MINUTE)
    hours = round(seconds / _HOUR)
    if seconds < _MINUTE:
        phrase = "now"
    elif minutes < _MINUTES_PER_HOUR:
        phrase = _plural(minutes, "minute")
    elif hours < _HOURS_PER_DAY:
        phrase = _plural(hours, "hour")
    else:
        phrase = _plural(round(seconds / _DAY), "day")

    if phrase == "now":
        return "now"
    return f"in {phrase}" if future else f"{phrase} ago"


@lru_cache(maxsize=32)
def resolve_timezone(name: str) -> ZoneInfo | None:
    """Resolve a widget's timezone override, warning once per unknown name.

    Called at render time (an executor thread), never in ``__init__``:
    the first ``ZoneInfo`` load reads tzdata from disk.
    """
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        _LOGGER.warning("Unknown timezone %r, using Home Assistant's", name)
        return None


def format_timestamp(
    value: str,
    fmt: str,
    now: datetime | None,
    custom: str | None = None,
    tz: tzinfo | None = None,
) -> str | None:
    """Format an ISO timestamp string per the ``timestamp_format`` option.

    Returns the formatted string, or ``None`` if the value isn't a
    timestamp, the mode leaves it unchanged, or a custom pattern is
    invalid — the caller keeps the raw value in that case. ``now``
    supplies both the relative anchor and the local timezone to convert
    aware timestamps into before formatting; naive timestamps are read
    as local wall time in every mode. ``tz`` overrides the display
    timezone of the strftime modes; relative output doesn't depend on it.
    """
    if fmt in ("default", None) or fmt not in TIMESTAMP_FORMATS:
        return None
    parsed = parse_datetime(value)
    if parsed is None:
        return None

    if fmt == "relative":
        anchor = now or datetime.now(tz=UTC)
        if parsed.tzinfo is None and anchor.tzinfo is not None:
            # Naive values (input_datetime states, naive attributes) are
            # local wall time — anchor them to the display timezone, the
            # same assumption _to_local makes for the strftime modes.
            parsed = parsed.replace(tzinfo=anchor.tzinfo)
        return format_relative_time(parsed, anchor)

    local = _to_local(parsed, now, tz)
    pattern = (custom or "%H:%M") if fmt == "custom" else _TIMESTAMP_PATTERNS.get(fmt)
    if not pattern or not _is_valid_strftime(pattern):
        return None
    try:
        return local.strftime(pattern)
    except (ValueError, TypeError):
        return None


def _is_valid_strftime(pattern: object) -> bool:
    """Check every ``%`` directive in ``pattern`` names a known conversion."""
    if not isinstance(pattern, str):
        return False
    i = 0
    while i < len(pattern):
        if pattern[i] != "%":
            i += 1
            continue
        i += 1
        if i >= len(pattern):
            return False  # Trailing bare "%" is malformed
        if pattern[i] == "%":
            i += 1  # "%%" is a literal percent
            continue
        while i < len(pattern) and pattern[i] in _STRFTIME_FLAGS:
            i += 1
        if i >= len(pattern) or pattern[i] not in _STRFTIME_DIRECTIVES:
            return False
        i += 1
    return True


def _plural(count: int, unit: str) -> str:
    """One minute / three minutes — never a zero count (caller guards)."""
    count = max(1, count)
    return f"{count} {unit}" if count == 1 else f"{count} {unit}s"


def _as_utc(value: datetime) -> datetime:
    """Coerce naive datetimes to UTC so arithmetic never raises."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_local(value: datetime, now: datetime | None, tz: tzinfo | None = None) -> datetime:
    """Convert a timestamp into the display timezone.

    The display timezone is ``tz`` when given, else that of ``now`` (the
    HA-local time supplied by the coordinator/preview). Naive sensor
    timestamps are HA-local wall time: left as-is without an override,
    localized to ``now``'s timezone before converting with one.
    """
    home = now.tzinfo if now and now.tzinfo else None
    if value.tzinfo is None:
        if tz is None or home is None:
            return value
        value = value.replace(tzinfo=home)
    return value.astimezone(tz or home or UTC)
