"""Fast, HA-free unit tests for coordinator_state.py state machines and helpers."""

from __future__ import annotations

import logging
import math

import pytest

from custom_components.geekmagic.const import (
    BACKOFF_LOG_INTERVAL,
    FORCED_REPUSH_INTERVAL,
    MAX_BACKOFF_MULTIPLIER,
    THEME_NEON,
    THEME_WATCHOS,
)
from custom_components.geekmagic.coordinator_state import (
    DEFAULT_NOTIFICATION_SECONDS,
    ConnectionBackoff,
    FailureLogKind,
    NotificationState,
    PushDeduplicator,
    build_notification_layout,
    notification_image_widget,
    notification_seconds,
)
from custom_components.geekmagic.layouts.fullscreen import FullscreenLayout
from custom_components.geekmagic.layouts.hero_simple import HeroSimpleLayout


class TestPushDeduplicator:
    """Direct unit tests for PushDeduplicator."""

    def test_first_push_never_skipped(self) -> None:
        dedup = PushDeduplicator()
        key = (b"frame-1", "dashboard.jpg", False, "ultra")

        assert not dedup.should_skip(key, state_read_ok=True, now=100.0)
        assert dedup.last_push is None
        assert dedup.epoch == 0

    def test_identical_push_within_window_is_skipped(self) -> None:
        dedup = PushDeduplicator(forced_repush_interval=300.0)
        key = (b"frame-1", "dashboard.jpg", False, "ultra")

        epoch = dedup.begin_push()
        assert dedup.record_push(key, now=100.0, epoch=epoch) is True

        assert dedup.should_skip(key, state_read_ok=True, now=100.0, epoch=epoch) is True
        assert dedup.should_skip(key, state_read_ok=True, now=399.9, epoch=epoch) is True

    def test_push_at_or_past_forced_repush_interval_is_not_skipped(self) -> None:
        dedup = PushDeduplicator(forced_repush_interval=FORCED_REPUSH_INTERVAL)
        key = (b"frame-1", "dashboard.jpg", False, "ultra")

        epoch = dedup.begin_push()
        dedup.record_push(key, now=100.0, epoch=epoch)

        assert (
            dedup.should_skip(
                key,
                state_read_ok=True,
                now=100.0 + FORCED_REPUSH_INTERVAL,
                epoch=epoch,
            )
            is False
        )
        assert (
            dedup.should_skip(
                key,
                state_read_ok=True,
                now=100.0 + FORCED_REPUSH_INTERVAL + 1.0,
                epoch=epoch,
            )
            is False
        )

    def test_different_key_is_not_skipped(self) -> None:
        dedup = PushDeduplicator()
        key_a = (b"frame-1", "dashboard.jpg", False, "ultra")
        key_b = (b"frame-2", "dashboard.jpg", False, "ultra")
        key_gif = (b"frame-1", "dashboard.gif", False, "ultra")

        epoch = dedup.begin_push()
        dedup.record_push(key_a, now=10.0, epoch=epoch)

        assert dedup.should_skip(key_b, state_read_ok=True, now=11.0, epoch=epoch) is False
        assert dedup.should_skip(key_gif, state_read_ok=True, now=11.0, epoch=epoch) is False

    def test_state_read_failure_or_builtin_theme_forces_push(self) -> None:
        dedup = PushDeduplicator()
        key = (b"frame-1", "dashboard.jpg", False, "ultra")

        epoch = dedup.begin_push()
        dedup.record_push(key, now=10.0, epoch=epoch)

        assert dedup.should_skip(key, state_read_ok=False, now=11.0, epoch=epoch) is False
        assert (
            dedup.should_skip(
                key,
                state_read_ok=True,
                now=11.0,
                epoch=epoch,
                in_builtin_theme=True,
            )
            is False
        )

    def test_invalidate_bumps_epoch_and_rejects_in_flight_record(self) -> None:
        dedup = PushDeduplicator()
        key = (b"frame-1", "dashboard.jpg", False, "ultra")

        epoch = dedup.begin_push()
        dedup.invalidate()

        assert dedup.epoch == epoch + 1
        assert dedup.is_stale(epoch) is True
        assert dedup.is_stale(dedup.epoch) is False
        assert dedup.is_stale(None) is False
        assert dedup.record_push(key, now=50.0, epoch=epoch) is False
        assert dedup.last_push is None

    def test_begin_push_clears_last_push(self) -> None:
        dedup = PushDeduplicator()
        key = (b"frame-1", "dashboard.jpg", False, "ultra")

        epoch = dedup.begin_push()
        dedup.record_push(key, now=10.0, epoch=epoch)
        assert dedup.last_push == (key, 10.0)

        next_epoch = dedup.begin_push()
        assert next_epoch == epoch
        assert dedup.last_push is None


class TestConnectionBackoff:
    """Direct unit tests for ConnectionBackoff."""

    def test_initial_state(self) -> None:
        backoff = ConnectionBackoff(10)
        assert backoff.consecutive_failures == 0
        assert backoff.device_offline is False
        assert backoff.reboot_deadline is None
        assert backoff.multiplier() == 1
        assert backoff.current_interval() == 10

    def test_exponential_progression_and_cap(self) -> None:
        backoff = ConnectionBackoff(10, max_multiplier=MAX_BACKOFF_MULTIPLIER)

        assert backoff.record_failure() == 20
        assert backoff.device_offline is True
        assert backoff.record_failure() == 40
        assert backoff.record_failure() == 80
        assert backoff.record_failure() == 160
        # Capped at MAX_BACKOFF_MULTIPLIER (16x)
        assert backoff.record_failure() == 160

        backoff.consecutive_failures = 100
        assert backoff.multiplier() == MAX_BACKOFF_MULTIPLIER
        assert backoff.current_interval() == 10 * MAX_BACKOFF_MULTIPLIER

    def test_reset_restores_base_interval(self) -> None:
        backoff = ConnectionBackoff(15)
        backoff.record_failure()
        backoff.record_failure()
        assert backoff.current_interval() == 60

        assert backoff.reset() == 15
        assert backoff.consecutive_failures == 0
        assert backoff.device_offline is False
        assert backoff.current_interval() == 15

    def test_reboot_grace_window_lifecycle(self) -> None:
        backoff = ConnectionBackoff(10)
        assert backoff.is_rebooting(100.0) is False
        assert backoff.end_reboot() is False

        backoff.start_reboot(now=100.0, duration=120.0)
        assert backoff.reboot_deadline == 220.0
        assert backoff.is_rebooting(100.0) is True
        assert backoff.is_rebooting(219.9) is True

        # Elapsed window clears deadline
        assert backoff.is_rebooting(220.0) is False
        assert backoff.reboot_deadline is None

        # Explicit end_reboot returns True once
        backoff.start_reboot(now=300.0, duration=60.0)
        assert backoff.end_reboot() is True
        assert backoff.reboot_deadline is None
        assert backoff.end_reboot() is False

        # Cancel clears deadline
        backoff.start_reboot(now=400.0, duration=60.0)
        backoff.cancel_reboot()
        assert backoff.reboot_deadline is None

    def test_log_decision_cadence(self) -> None:
        backoff = ConnectionBackoff(10, log_interval=BACKOFF_LOG_INTERVAL)

        backoff.record_failure()
        first = backoff.log_decision()
        assert first.level == logging.WARNING
        assert first.kind is FailureLogKind.FIRST
        assert first.attempts == 1
        assert first.retry_interval == 20

        backoff.record_failure()
        second = backoff.log_decision()
        assert second.level == logging.DEBUG
        assert second.kind is FailureLogKind.SUBSEQUENT
        assert second.attempts == 2
        assert second.retry_interval == 40

        backoff.consecutive_failures = BACKOFF_LOG_INTERVAL
        periodic = backoff.log_decision(current_interval=180)
        assert periodic.level == logging.WARNING
        assert periodic.kind is FailureLogKind.PERIODIC
        assert periodic.attempts == BACKOFF_LOG_INTERVAL
        assert periodic.retry_interval == 180


class TestNotificationHelpers:
    """Direct unit tests for NotificationState and notification layout building."""

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            (5, 5.0),
            (2.5, 2.5),
            ("30", 30.0),
            ("1.5", 1.5),
            (None, DEFAULT_NOTIFICATION_SECONDS),
            (True, DEFAULT_NOTIFICATION_SECONDS),
            (False, DEFAULT_NOTIFICATION_SECONDS),
            ("", DEFAULT_NOTIFICATION_SECONDS),
            ("abc", DEFAULT_NOTIFICATION_SECONDS),
            (math.nan, DEFAULT_NOTIFICATION_SECONDS),
            (math.inf, DEFAULT_NOTIFICATION_SECONDS),
        ],
    )
    def test_notification_seconds(self, raw: object, expected: float) -> None:
        assert notification_seconds(raw) == expected

    def test_notification_state_lifecycle(self) -> None:
        state = NotificationState()
        assert state.is_active(1000.0) is False

        duration = state.activate(
            {"message": "Doorbell", "duration": "15"},
            now=1000.0,
            restore_builtin_theme=2,
        )
        assert duration == 15.0
        assert state.expiry == 1015.0
        assert state.is_active(1000.0) is True
        assert state.is_active(1014.9) is True
        assert state.is_active(1015.0) is False

        # Back-to-back notification preserves restore_builtin_theme when not overridden
        state.activate({"message": "Motion", "duration": 10}, now=1010.0)
        assert state.restore_builtin_theme == 2
        assert state.expiry == 1020.0

        assert state.clear() == 2
        assert state.data is None
        assert state.expiry == 0.0
        assert state.restore_builtin_theme is None

    def test_build_notification_layout_with_message_and_camera(self) -> None:
        layout = build_notification_layout(
            {"message": "Front Door", "image": "camera.front_door", "theme": THEME_NEON}
        )
        assert isinstance(layout, HeroSimpleLayout)
        assert layout.theme.name == THEME_NEON

        hero = layout.get_slot(0)
        footer = layout.get_slot(1)
        assert hero is not None and hero.widget is not None
        assert hero.widget.config.widget_type == "camera"
        assert hero.widget.config.entity_id == "camera.front_door"
        assert footer is not None and footer.widget is not None
        assert footer.widget.config.widget_type == "text"
        assert footer.widget.config.options["text"] == "Front Door"

    def test_build_notification_layout_fullscreen_icon_defaults(self) -> None:
        layout = build_notification_layout({"icon": "mdi:alert"})
        assert isinstance(layout, FullscreenLayout)
        assert layout.theme.name == THEME_WATCHOS

        slot = layout.get_slot(0)
        assert slot is not None and slot.widget is not None
        assert slot.widget.config.widget_type == "icon"
        assert slot.widget.config.options == {
            "icon": "mdi:alert",
            "size": "huge",
            "show_panel": False,
        }

    def test_notification_image_widget_prefers_image_url(self) -> None:
        widget = notification_image_widget(
            {"image_url": "https://example.com/snap.jpg", "image": "camera.ignored"}
        )
        assert widget is not None
        assert widget.config.widget_type == "image"
        assert widget.config.options["source"] == "https://example.com/snap.jpg"
