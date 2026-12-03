"""Recorder history for chart and candlestick widgets.

Reads an entity's state changes and turns them into the numbers a chart
draws: numeric states as floats, binary states as 1.0 / 0.0, resampled onto
an evenly spaced time axis.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from datetime import datetime

    from homeassistant.core import HomeAssistant


class Series(list[float]):
    """A resampled history that also knows what it covers.

    The values are what a chart draws: time-weighted averages of equal
    slices of the window, oldest first. ``hours`` is the span they cover
    (the slices kept times the slice length), which is less than the
    window when the entity's history starts inside it. ``min`` / ``max``
    are the extremes of the values recorded inside the window, counting
    the one carried in at its start: averaging flattens anything shorter
    than a slice, so a spike can sit above every drawn value. ``None``
    when there are no values.

    Otherwise a plain list: ``len``, indexing, iteration, pickling and
    equality (with plain lists too) are list's own. ``copy()`` keeps the
    span and extremes; slices and ``list()`` drop them.
    """

    __slots__ = ("hours", "max", "min")

    def __init__(
        self,
        values: Iterable[float] = (),
        *,
        hours: float = 0.0,
        min: float | None = None,  # noqa: A002
        max: float | None = None,  # noqa: A002
    ) -> None:
        super().__init__(values)
        self.hours = hours
        self.min = min
        self.max = max

    def copy(self) -> Series:
        """A shallow copy that keeps ``hours``, ``min`` and ``max``."""
        return Series(self, hours=self.hours, min=self.min, max=self.max)


def series_range(values: Sequence[float]) -> tuple[float, float]:
    """(low, high) of a non-empty series: a ``Series``' true extremes.

    Anything else (sample data, tests) only has its drawn values, so
    their own ``min()`` / ``max()``.
    """
    if isinstance(values, Series) and values.min is not None and values.max is not None:
        return values.min, values.max
    return min(values), max(values)


def fetch_entity_history(
    hass: HomeAssistant, entity_id: str, start: datetime, end: datetime
) -> list:
    """Fetch an entity's state changes (blocking: run in the recorder executor).

    Keyword arguments for ``state_changes_during_period``: the executor
    only passes positional ones, and the function has many optional
    parameters.
    """
    from homeassistant.components.recorder import history  # noqa: PLC0415

    result = history.state_changes_during_period(
        hass,
        start,
        end,
        entity_id,
        include_start_time_state=True,
        no_attributes=True,
    )
    return result.get(entity_id, [])


# Binary states that should be converted to 1.0 (on/true)
BINARY_ON_STATES = frozenset({"on", "true", "open", "home", "unlocked", "playing", "active"})
# Binary states that should be converted to 0.0 (off/false)
BINARY_OFF_STATES = frozenset(
    {"off", "false", "closed", "not_home", "locked", "paused", "idle", "standby"}
)


def extract_numeric_values(history_states: list) -> list[float]:
    """Extract numeric values from recorder history states.

    Handles both State objects (with .state attribute) and
    dictionaries (from minimal_response=True format).

    Also converts binary states (on/off, open/closed, etc.) to 1.0/0.0
    for charting binary_sensor entities.

    Args:
        history_states: List of State objects or dicts from recorder

    Returns:
        List of numeric float values, non-numeric states are skipped
    """
    values: list[float] = []
    for state in history_states:
        try:
            # Handle both State objects and minimal_response dicts
            state_value = state.state if hasattr(state, "state") else state.get("state")
            if state_value is None:
                continue

            # Try numeric conversion first
            try:
                values.append(float(state_value))
            except (ValueError, TypeError):
                # Check for binary states
                state_lower = str(state_value).lower()
                if state_lower in BINARY_ON_STATES:
                    values.append(1.0)
                elif state_lower in BINARY_OFF_STATES:
                    values.append(0.0)
                # Skip other non-numeric states (unavailable, unknown, etc.)
        except AttributeError:
            continue
    return values


# Number of evenly-spaced time slices a chart's history is resampled into.
CHART_RESAMPLE_BUCKETS = 96


def extract_timestamped_numeric_values(history_states: list) -> list[tuple[float, float]]:
    """Extract (timestamp, value) pairs from recorder history states.

    Like extract_numeric_values, but keeps each state's last_changed
    timestamp so history can be resampled onto an evenly-spaced time axis.
    Binary states (on/off, open/closed, ...) are converted to 1.0/0.0.

    Args:
        history_states: List of State objects or dicts from recorder

    Returns:
        List of (timestamp_seconds, value) tuples sorted by timestamp.
        States without a usable timestamp or value are skipped.
    """
    result: list[tuple[float, float]] = []
    for state in history_states:
        try:
            state_value = state.state if hasattr(state, "state") else state.get("state")
            if state_value is None:
                continue

            last_changed = (
                state.last_changed if hasattr(state, "last_changed") else state.get("last_changed")
            )
            if last_changed is None:
                continue
            ts = (
                last_changed.timestamp()
                if hasattr(last_changed, "timestamp")
                else float(last_changed)
            )

            try:
                value = float(state_value)
            except (ValueError, TypeError):
                state_lower = str(state_value).lower()
                if state_lower in BINARY_ON_STATES:
                    value = 1.0
                elif state_lower in BINARY_OFF_STATES:
                    value = 0.0
                else:
                    continue
        except (AttributeError, ValueError, TypeError):
            continue
        result.append((ts, value))

    result.sort(key=lambda pair: pair[0])
    return result


def resample_history(
    history_states: list,
    start: datetime,
    end: datetime,
    buckets: int = CHART_RESAMPLE_BUCKETS,
) -> Series:
    """Resample recorder history onto an evenly-spaced time axis.

    The recorder stores state *changes*, not periodic samples, so a value
    held steady for hours is a single point. Plotting those points at even
    horizontal spacing distorts time: long flat stretches (e.g. power at
    0 W) collapse to a sliver while busy periods get stretched.

    This buckets the window into `buckets` equal time slices. Each slice
    holds the time-weighted average of the value over that slice, treating
    the signal as a step function (each value held until the next recorded
    change). The result is a time-faithful series suitable for a sparkline.

    Args:
        history_states: State objects/dicts from the recorder.
        start: Window start (inclusive).
        end: Window end (exclusive).
        buckets: Number of evenly-spaced slices to produce.

    Returns:
        Resampled values, with the span they cover and the true extremes
        (see ``Series``). Empty when there is no usable data.
    """
    timestamped = extract_timestamped_numeric_values(history_states)
    if not timestamped:
        return Series()

    start_ts = start.timestamp()
    end_ts = end.timestamp()
    if end_ts <= start_ts or buckets < 1:
        values = [value for _, value in timestamped]
        return Series(
            values,
            hours=_span_hours(max(0.0, end_ts - start_ts)),
            min=min(values),
            max=max(values),
        )

    is_binary = all(value in (0.0, 1.0) for _, value in timestamped)
    bucket_dur = (end_ts - start_ts) / buckets

    # Seed the carried-forward value from the last point at or before the
    # window start (recorder include_start_time_state provides one).
    idx = 0
    n = len(timestamped)
    carried: float | None = None
    while idx < n and timestamped[idx][0] <= start_ts:
        carried = timestamped[idx][1]
        idx += 1
    # The true extremes count it, and every point the buckets consume.
    start_value = carried
    first_inside = idx

    raw: list[float | None] = []
    for b in range(buckets):
        b_start = start_ts + b * bucket_dur
        b_end = b_start + bucket_dur
        weighted = 0.0
        known_dur = 0.0
        cursor = b_start
        seg_val = carried
        while idx < n and timestamped[idx][0] < b_end:
            ts, value = timestamped[idx]
            if ts > cursor and seg_val is not None:
                weighted += seg_val * (ts - cursor)
                known_dur += ts - cursor
            cursor = ts
            seg_val = value
            idx += 1
        if b_end > cursor and seg_val is not None:
            weighted += seg_val * (b_end - cursor)
            known_dur += b_end - cursor
        carried = seg_val
        raw.append(weighted / known_dur if known_dur > 0 else None)

    # Drop leading buckets with no data, forward-fill any interior gaps.
    first = next((i for i, value in enumerate(raw) if value is not None), None)
    if first is None:
        return Series()
    result: list[float] = []
    last = cast("float", raw[first])
    for value in raw[first:]:
        last = value if value is not None else last
        result.append(last)

    if is_binary:
        result = [1.0 if value >= 0.5 else 0.0 for value in result]
    # Never empty here: a bucket only has data from the start value or a
    # point it consumed
    recorded = [value for _, value in timestamped[first_inside:idx]]
    if start_value is not None:
        recorded.append(start_value)
    return Series(
        result,
        hours=_span_hours(len(result) * bucket_dur),
        min=min(recorded),
        max=max(recorded),
    )


def _span_hours(seconds: float) -> float:
    """A span in hours, rounded off the float noise of timestamp maths.

    Four decimals (about a third of a second) keeps a 24 h window's
    quarter-hour slices exact, and is close enough for any other window.
    """
    return round(seconds / 3600, 4)
