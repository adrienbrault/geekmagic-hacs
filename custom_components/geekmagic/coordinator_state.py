"""HA-free, clock-injected state machines and helpers for the coordinator.

Keeping upload deduplication, offline exponential backoff, reboot grace windows,
and notification layout construction out of ``coordinator.py`` makes them
directly unit-testable without Home Assistant or mocks.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from .const import (
    BACKOFF_LOG_INTERVAL,
    FORCED_REPUSH_INTERVAL,
    MAX_BACKOFF_MULTIPLIER,
    REBOOT_GRACE_SECONDS,
    THEME_WATCHOS,
)
from .layouts.fullscreen import FullscreenLayout
from .layouts.hero_simple import HeroSimpleLayout
from .widgets.base import Widget, WidgetConfig
from .widgets.camera import CameraWidget
from .widgets.icon import IconWidget
from .widgets.image import ImageWidget
from .widgets.text import TextWidget
from .widgets.theme import get_theme

if TYPE_CHECKING:
    from .layouts.base import Layout

PushKey = tuple[bytes, str, bool, str]

# How long a notification shows when the service call leaves the duration
# out, or gives one that isn't a number of seconds (services.yaml documents
# the same 10).
DEFAULT_NOTIFICATION_SECONDS = 10


class PushDeduplicator:
    """Track the last frame pushed to the device to avoid redundant flash writes.

    Every upload is a flash write on the device (issue #96), and renders are
    deterministic. A frame identical to the last successful push is skipped
    when:
    - the device answered a state read this cycle (``state_read_ok``),
    - the device is not reporting a built-in theme,
    - the previous push is younger than ``forced_repush_interval``, and
    - no invalidation has bumped the push epoch since.
    """

    def __init__(self, *, forced_repush_interval: float = FORCED_REPUSH_INTERVAL) -> None:
        """Initialize deduplication state."""
        self._forced_repush_interval = forced_repush_interval
        self._last_push: tuple[Any, float] | None = None
        self._push_epoch: int = 0

    @property
    def last_push(self) -> tuple[Any, float] | None:
        """Return ``(key, monotonic_timestamp)`` of the last successful push, if any."""
        return self._last_push

    @last_push.setter
    def last_push(self, value: tuple[Any, float] | None) -> None:
        self._last_push = value

    @property
    def epoch(self) -> int:
        """Monotonically increasing counter bumped on every invalidation."""
        return self._push_epoch

    @epoch.setter
    def epoch(self, value: int) -> None:
        self._push_epoch = value

    def is_stale(self, expected_epoch: int | None) -> bool:
        """Return True when ``expected_epoch`` predates an invalidation."""
        return expected_epoch is not None and expected_epoch != self._push_epoch

    def should_skip(
        self,
        key: object,
        *,
        state_read_ok: bool,
        now: float,
        epoch: int | None = None,
        in_builtin_theme: bool = False,
    ) -> bool:
        """Return True when uploading ``key`` at ``now`` can safely be skipped."""
        if not state_read_ok or in_builtin_theme:
            return False
        if self.is_stale(epoch):
            return False
        if self._last_push is None:
            return False
        last_key, last_time = self._last_push
        return last_key == key and (now - last_time) < self._forced_repush_interval

    def begin_push(self) -> int:
        """Clear the cached push before an upload attempt and return the current epoch."""
        self._last_push = None
        return self._push_epoch

    def record_push(self, key: object, now: float, epoch: int) -> bool:
        """Record a completed upload if ``epoch`` is still current.

        Returns True when recorded, False if an invalidation happened in flight.
        """
        if epoch != self._push_epoch:
            return False
        self._last_push = (key, now)
        return True

    def invalidate(self) -> None:
        """Force the next cycle to push its frame and reject in-flight records."""
        self._last_push = None
        self._push_epoch += 1


class FailureLogKind(StrEnum):
    """Classification of a rate-limited failure log event."""

    FIRST = "first"
    PERIODIC = "periodic"
    SUBSEQUENT = "subsequent"


@dataclass(frozen=True)
class FailureLogDecision:
    """Rate-limited logging decision for an offline/connection failure."""

    level: int
    kind: FailureLogKind
    attempts: int
    retry_interval: int


class ConnectionBackoff:
    """Manage offline exponential backoff, reboot grace windows, and log cadence."""

    def __init__(
        self,
        base_interval: int,
        *,
        max_multiplier: int = MAX_BACKOFF_MULTIPLIER,
        log_interval: int = BACKOFF_LOG_INTERVAL,
    ) -> None:
        """Initialize connection backoff state."""
        self.base_interval = base_interval
        self.max_multiplier = max_multiplier
        self.log_interval = log_interval
        self.consecutive_failures: int = 0
        self.device_offline: bool = False
        self.reboot_deadline: float | None = None

    def multiplier(self) -> int:
        """Return the current exponential backoff multiplier (1 when healthy)."""
        if self.consecutive_failures <= 0:
            return 1
        return min(2 ** min(self.consecutive_failures, 10), self.max_multiplier)

    def current_interval(self) -> int:
        """Return the update interval in seconds for the current failure count."""
        return self.base_interval * self.multiplier()

    def record_failure(self, *, mark_offline: bool = True) -> int:
        """Record a failed connection attempt and return the new retry interval."""
        self.consecutive_failures += 1
        if mark_offline:
            self.device_offline = True
        return self.current_interval()

    def reset(self) -> int:
        """Reset failure tracking after a successful connection."""
        self.consecutive_failures = 0
        self.device_offline = False
        return self.base_interval

    def start_reboot(self, now: float, duration: float = REBOOT_GRACE_SECONDS) -> None:
        """Open a reboot grace window ending at ``now + duration``."""
        self.reboot_deadline = now + duration

    def cancel_reboot(self) -> None:
        """Cancel an open reboot grace window (e.g. when the reboot request failed)."""
        self.reboot_deadline = None

    def is_rebooting(self, now: float) -> bool:
        """Return whether ``now`` falls inside the active reboot grace window.

        Clears ``reboot_deadline`` once the window has elapsed.
        """
        if self.reboot_deadline is None:
            return False
        if now < self.reboot_deadline:
            return True
        self.reboot_deadline = None
        return False

    def end_reboot(self) -> bool:
        """Close the reboot window once the device has responded.

        Returns True if a reboot window was active and has now been closed.
        """
        if self.reboot_deadline is None:
            return False
        self.reboot_deadline = None
        return True

    def log_decision(self, *, current_interval: int | None = None) -> FailureLogDecision:
        """Decide whether the current failure should log at WARNING or DEBUG."""
        interval = current_interval if current_interval is not None else self.current_interval()
        if self.consecutive_failures == 1:
            return FailureLogDecision(
                level=logging.WARNING,
                kind=FailureLogKind.FIRST,
                attempts=self.consecutive_failures,
                retry_interval=interval,
            )
        if self.consecutive_failures > 0 and self.consecutive_failures % self.log_interval == 0:
            return FailureLogDecision(
                level=logging.WARNING,
                kind=FailureLogKind.PERIODIC,
                attempts=self.consecutive_failures,
                retry_interval=interval,
            )
        return FailureLogDecision(
            level=logging.DEBUG,
            kind=FailureLogKind.SUBSEQUENT,
            attempts=self.consecutive_failures,
            retry_interval=interval,
        )


def notification_seconds(value: object) -> float:
    """Resolve a notification's duration in seconds from a service-call value.

    ``geekmagic.notify`` is registered without a voluptuous schema, so its
    data arrives as the caller wrote it — and an automation that templates
    the duration renders a string (``"{{ states('input_number.x') }}"`` is
    ``"30"``). Numbers and numeric strings are read as seconds; anything else
    (absent, blank, ``"abc"``, a non-finite float) keeps the documented default.
    """
    if isinstance(value, bool) or value is None:
        return DEFAULT_NOTIFICATION_SECONDS
    try:
        seconds = float(value)  # ty: ignore[invalid-argument-type]
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_NOTIFICATION_SECONDS
    if not math.isfinite(seconds):
        return DEFAULT_NOTIFICATION_SECONDS
    return seconds


class NotificationState:
    """Clock-injected state for an active on-screen notification."""

    def __init__(self) -> None:
        """Initialize with no active notification."""
        self.data: dict[str, Any] | None = None
        self.expiry: float = 0.0
        self.restore_builtin_theme: int | None = None

    def activate(
        self,
        data: dict[str, Any],
        now: float,
        *,
        restore_builtin_theme: int | None = None,
    ) -> float:
        """Activate ``data`` starting at ``now`` and return its duration in seconds."""
        if restore_builtin_theme is not None:
            self.restore_builtin_theme = restore_builtin_theme
        duration = notification_seconds(data.get("duration", DEFAULT_NOTIFICATION_SECONDS))
        self.data = data
        self.expiry = now + duration
        return duration

    def is_active(self, now: float) -> bool:
        """Return True when a notification is active at wall-clock time ``now``."""
        return self.data is not None and now < self.expiry

    def clear(self) -> int | None:
        """Clear the active notification and return any built-in theme to restore."""
        self.expiry = 0.0
        self.data = None
        restore_theme = self.restore_builtin_theme
        self.restore_builtin_theme = None
        return restore_theme


def _is_image_source(value: str) -> bool:
    """Return whether a notify ``image`` value is a URL/path rather than an entity."""
    return value.startswith(("http://", "https://")) or "/" in value


def notification_image_widget(data: dict[str, Any]) -> CameraWidget | ImageWidget | None:
    """Return the hero widget for a notification's picture, if it has one.

    ``image_url`` (a URL or local path) wins over ``image``; ``image``
    takes an entity, but a URL or path given there (YAML) works too.
    ``contain`` keeps the whole picture visible in the hero slot.
    """
    image_url = data.get("image_url")
    image = image_url or data.get("image")
    if not image or not isinstance(image, str):
        return None
    if image_url or _is_image_source(image):
        return ImageWidget(
            WidgetConfig(
                widget_type="image",
                slot=0,
                options={"source": image, "fit": "contain", "refresh": "1 min"},
            )
        )
    return CameraWidget(
        WidgetConfig(widget_type="camera", slot=0, entity_id=image, options={"fit": "contain"})
    )


def build_notification_layout(data: dict[str, Any] | None) -> Layout:
    """Build a layout for a notification.

    Returns ``HeroSimpleLayout`` when ``message`` is present, or
    ``FullscreenLayout`` for image/icon-only notifications.
    """
    payload = data or {}
    message = payload.get("message")
    layout: Layout = HeroSimpleLayout() if message else FullscreenLayout()
    layout.theme = get_theme(payload.get("theme", THEME_WATCHOS))

    hero_widget: Widget | None = notification_image_widget(payload)
    if hero_widget is None:
        icon_options: dict[str, Any] = {
            "icon": payload.get("icon", "mdi:bell-ring"),
            "size": "huge",
        }
        if not message:
            icon_options["show_panel"] = False
        hero_widget = IconWidget(WidgetConfig(widget_type="icon", slot=0, options=icon_options))
    layout.set_widget(0, hero_widget)

    if message:
        layout.set_widget(
            1,
            TextWidget(
                WidgetConfig(
                    widget_type="text",
                    slot=1,
                    options={"text": message, "size": "medium", "align": "center"},
                )
            ),
        )

    return layout
