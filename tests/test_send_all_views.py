"""Send All Views: every assigned view in the Pro's picture album.

The stock firmware reports no taps, but its Picture app moves through the
album on one. With Send All Views on, the views that are not on screen sit next
to ``dashboard.jpg`` as ``dashboard_view_<n>``, so a tap browses them. They
must cost few flash writes, never touch the user's own pictures, and never
get in the way of the view on screen.
"""

from __future__ import annotations

from datetime import timedelta
from io import BytesIO
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.util import dt as dt_util
from PIL import Image
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.geekmagic import coordinator as coordinator_module
from custom_components.geekmagic.album_views import RESELECT_INTERVAL, SYNC_INTERVAL
from custom_components.geekmagic.const import (
    CONF_MANAGE_PRO_ALBUM,
    CONF_REFRESH_INTERVAL,
    CONF_SCREEN_CYCLE_INTERVAL,
    CONF_SEND_ALL_VIEWS,
    CONF_SKIPPED_VIEWS,
    CONF_WIDGETS,
    DOMAIN,
)
from custom_components.geekmagic.coordinator import GeekMagicCoordinator
from custom_components.geekmagic.entities.select import GeekMagicDisplaySelect
from custom_components.geekmagic.entities.switch import (
    GeekMagicSendAllViewsSwitch,
    async_setup_entry,
)
from custom_components.geekmagic.models import DeviceFile, FirmwareCapabilities
from custom_components.geekmagic.profiles import StockProProfile, StockUltraProfile
from custom_components.geekmagic.renderer import compose_overview
from custom_components.geekmagic.runtime import STORE_KEY
from custom_components.geekmagic.websocket import _loaded_device

from .test_profiles import FakeTransport
from .test_profiles_keep_only_image import album, deleted

VIEWS = ["view_a", "view_b", "view_c"]


class FakeAlbumDevice(MagicMock):
    """A Pro that remembers its album."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.host = "192.168.1.100"
        self.album: dict[str, bytes] = {}
        self.uploaded: list[str] = []
        # What each screen renders to
        self.content = {i: f"view {i + 1}".encode() for i in range(3)}
        self.capabilities = FirmwareCapabilities(
            profile_id="pro", display_name="SmallTV Pro", supports_send_all_views=True
        )
        self.get_brightness = AsyncMock(return_value=50)
        self.get_state = AsyncMock(return_value=None)
        self.get_space = AsyncMock(return_value=None)
        self.set_theme = AsyncMock()
        self.set_theme_custom = AsyncMock()
        # ("dashboard", filename) or ("slideshow", seconds), as last told
        self.plays: list[tuple[str, object]] = []
        self.select_album_image = AsyncMock(
            side_effect=lambda name: self.plays.append(("dashboard", name))
        )
        self.set_album_display = AsyncMock(
            side_effect=lambda interval=1, **_: self.plays.append(("slideshow", interval))
        )
        self.is_builtin_theme = MagicMock(return_value=False)
        self.display_rendered_dashboard = AsyncMock(side_effect=self._display)
        self.upload = AsyncMock(side_effect=self._upload)
        self.delete_file = AsyncMock(side_effect=self._delete)
        self.get_pro_image_files = AsyncMock(side_effect=self._files)

    def _get_child_mock(self, /, **kwargs: Any) -> MagicMock:
        return MagicMock(**kwargs)

    async def _display(self, request) -> None:
        self.album[request.filename] = request.image_data

    async def _upload(self, data: bytes, filename: str) -> None:
        self.album[filename] = data
        self.uploaded.append(filename)

    async def _delete(self, path: str) -> None:
        del self.album[path.rsplit("/", 1)[-1]]

    async def _files(self) -> list[DeviceFile]:
        return [DeviceFile(name=n, path=f"/image//{n}", size_kb=16) for n in self.album]


@pytest.fixture
def device() -> FakeAlbumDevice:
    return FakeAlbumDevice()


@pytest.fixture
def coordinator(hass, device):
    """Three assigned views, rendered as a payload that names the view."""
    views = {v: {"name": v[-1].upper(), CONF_WIDGETS: []} for v in VIEWS}
    store = MagicMock()
    store.get_view = MagicMock(side_effect=views.get)
    hass.data[STORE_KEY] = store
    coordinator = GeekMagicCoordinator(
        hass, device, {"assigned_views": list(VIEWS), CONF_SEND_ALL_VIEWS: True}
    )
    coordinator.async_request_refresh = AsyncMock()

    def render(layout, _states, stem="dashboard"):
        known = layout in coordinator._layouts
        data = device.content[coordinator._layouts.index(layout)] if known else b"notification"
        return data, Image.new("RGB", (240, 240)), f"{stem}.jpg"

    with patch.object(coordinator, "_encode", side_effect=render):
        yield coordinator
    coordinator._album.cancel()


def _png(*colours: tuple[int, int, int]) -> bytes:
    """One plain screen per colour, as the preview lays them out."""
    screens = []
    for colour in colours:
        buffer = BytesIO()
        Image.new("RGB", (240, 240), colour).save(buffer, format="PNG")
        screens.append(buffer.getvalue())
    return compose_overview(screens)


def _set(coordinator, **options: Any) -> None:
    coordinator.update_options({**coordinator.options, **options})


async def test_other_views_sit_next_to_the_dashboard(coordinator, device):
    await coordinator._async_update_data()

    assert device.album == {
        "dashboard.jpg": b"view 1",
        "dashboard_view_2.jpg": b"view 2",
        "dashboard_view_3.jpg": b"view 3",
    }


async def test_off_by_default(hass, coordinator, device):
    _set(coordinator, **{CONF_SEND_ALL_VIEWS: False})
    await coordinator._async_update_data()

    assert list(device.album) == ["dashboard.jpg"]
    assert device.uploaded == []


async def test_firmware_without_an_album_is_left_alone(coordinator, device):
    device.capabilities = FirmwareCapabilities(profile_id="ultra", display_name="Ultra")
    await coordinator._async_update_data()

    device.get_pro_image_files.assert_not_awaited()
    assert device.uploaded == []


async def test_only_changed_views_are_uploaded_and_not_on_every_refresh(coordinator, device):
    await coordinator._async_update_data()
    device.uploaded.clear()
    device.content[2] = b"view 3, later"

    await coordinator._async_update_data()
    assert device.uploaded == []  # not due yet

    epoch, shown, at = coordinator._album._synced
    coordinator._album._synced = (epoch, shown, at - SYNC_INTERVAL)
    await coordinator._async_update_data()

    assert device.uploaded == ["dashboard_view_3.jpg"]
    assert device.album["dashboard_view_3.jpg"] == b"view 3, later"


async def test_a_refresh_as_long_as_the_interval_syncs_every_time(coordinator):
    await coordinator._async_update_data()
    epoch, shown, at = coordinator._album._synced
    coordinator._album._synced = (epoch, shown, at - SYNC_INTERVAL + 0.2)

    assert coordinator._album._sync_due()


async def test_a_file_the_device_lost_is_uploaded_again(coordinator, device):
    await coordinator._async_update_data()
    device.uploaded.clear()
    del device.album["dashboard_view_2.jpg"]
    coordinator._invalidate_push()

    await coordinator._async_update_data()

    assert device.uploaded == ["dashboard_view_2.jpg"]


async def test_showing_another_view_swaps_one_file(coordinator, device):
    """No view is in the album twice, and the swap costs one extra upload."""
    await coordinator._async_update_data()
    device.uploaded.clear()

    await coordinator.async_set_screen(1)
    await coordinator._async_update_data()

    assert device.uploaded == ["dashboard_view_1.jpg"]
    assert device.album == {
        "dashboard.jpg": b"view 2",
        "dashboard_view_1.jpg": b"view 1",
        "dashboard_view_3.jpg": b"view 3",
    }


class TestSlideshow:
    """View Cycling with Send All Views on runs on the device."""

    @pytest.fixture(autouse=True)
    def cycling(self, coordinator):
        _set(coordinator, **{CONF_SCREEN_CYCLE_INTERVAL: 30})

    async def test_the_device_cycles_and_home_assistant_does_not(self, coordinator, device):
        await coordinator._async_update_data()
        assert device.plays == [("slideshow", 30)]
        device.uploaded.clear()

        coordinator._last_screen_change -= 31
        await coordinator._async_update_data()

        assert coordinator.current_screen == 0
        assert device.uploaded == []
        assert device.plays == [("slideshow", 30)]  # told once

    async def test_a_new_frame_does_not_interrupt_it(self, coordinator, device):
        await coordinator._async_update_data()
        device.content[0] = b"view 1, later"
        coordinator._album._selected_at -= RESELECT_INTERVAL

        await coordinator._async_update_data()

        assert device.album["dashboard.jpg"] == b"view 1, later"
        assert device.plays == [("slideshow", 30)]

    async def test_it_follows_the_interval_and_the_switch(self, coordinator, device):
        await coordinator._async_update_data()
        _set(coordinator, **{CONF_SCREEN_CYCLE_INTERVAL: 60})
        await coordinator._async_update_data()
        _set(coordinator, **{CONF_SCREEN_CYCLE_INTERVAL: 0})
        await coordinator._async_update_data()

        assert device.plays == [
            ("slideshow", 30),
            ("slideshow", 60),
            ("dashboard", "dashboard.jpg"),
        ]

    async def test_a_skipped_view_is_not_in_it(self, coordinator, device):
        await coordinator._async_update_data()
        _set(coordinator, **{CONF_SKIPPED_VIEWS: ["view_b"]})
        await coordinator._async_update_data()

        assert set(device.album) == {"dashboard.jpg", "dashboard_view_3.jpg"}

    async def test_a_view_asked_for_shows_first(self, coordinator, device):
        await coordinator._async_update_data()

        await coordinator.async_set_screen(2)
        await coordinator._async_update_data()
        assert device.plays[-1] == ("dashboard", "dashboard.jpg")
        assert device.album["dashboard.jpg"] == b"view 3"

        # A quick refresh doesn't take it off the screen early
        await coordinator._async_update_data()
        assert device.plays[-1] == ("dashboard", "dashboard.jpg")

    async def test_cycling_goes_on_after_one_interval_not_one_refresh(
        self, hass, coordinator, device
    ):
        await coordinator._async_update_data()
        await coordinator.async_set_screen(2)
        await coordinator._async_update_data()
        assert coordinator.device_cycle_interval == 0

        coordinator._album._hold_until = 0
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=32))
        await hass.async_block_till_done()

        assert device.plays[-1] == ("slideshow", 30)
        assert coordinator.device_cycle_interval == 30

    async def test_nothing_claims_to_know_the_view_on_screen(self, hass, coordinator):
        entry = MockConfigEntry(domain=DOMAIN, data={}, options=dict(coordinator.options))
        entry.add_to_hass(hass)
        coordinator.config_entry = entry
        select = GeekMagicDisplaySelect(coordinator)
        await coordinator._async_update_data()

        assert select.current_option is None
        assert coordinator.view_on_screen is None
        listed = _loaded_device(hass, entry, coordinator)
        assert listed["device_cycle_interval"] == 30
        assert listed["current_view_id"] == "view_a"  # where the arrows step from

        await coordinator.async_set_screen(1)
        await coordinator._async_update_data()

        assert select.current_option == "B"
        assert coordinator.view_on_screen == "view_b"
        assert _loaded_device(hass, entry, coordinator)["device_cycle_interval"] == 0

    async def test_the_select_is_written_when_cycling_starts_and_stops(self, coordinator):
        coordinator.config_entry = MockConfigEntry(domain=DOMAIN, data={})
        select = GeekMagicDisplaySelect(coordinator)
        await coordinator._async_update_data()
        with patch.object(select, "async_write_ha_state") as write:
            select._handle_coordinator_update()
            select._handle_coordinator_update()
            assert write.call_count == 1
            coordinator._album._playback = ("dashboard",)
            select._handle_coordinator_update()
            assert write.call_count == 2

    async def test_a_notification_does_not_wait_for_its_turn(self, coordinator, device):
        await coordinator._async_update_data()

        with patch.object(coordinator.hass.loop, "call_later"):
            await coordinator.trigger_notification({"message": "Ding", "duration": 60})
        await coordinator._async_update_data()
        assert device.album["dashboard.jpg"] == b"notification"
        assert device.plays[-1] == ("dashboard", "dashboard.jpg")

        coordinator._clear_notification()
        await coordinator._async_update_data()
        assert device.plays[-1] == ("slideshow", 30)

    async def test_it_does_not_set_the_update_pace(self, coordinator):
        """Nothing has to be rendered for the device to change pictures."""
        _set(coordinator, **{CONF_REFRESH_INTERVAL: 300})
        assert coordinator.update_interval.total_seconds() == 300

        _set(coordinator, **{CONF_SEND_ALL_VIEWS: False})
        assert coordinator.update_interval.total_seconds() == 30


async def test_without_a_slideshow_a_new_frame_is_selected_to_repaint(coordinator, device):
    """The Picture app does not repaint an overwritten picture by itself."""
    await coordinator._async_update_data()
    assert device.plays == [("dashboard", "dashboard.jpg")]

    # Unchanged: whoever is browsing is left alone
    coordinator._album._selected_at -= RESELECT_INTERVAL
    await coordinator._async_update_data()
    assert len(device.plays) == 1

    device.content[0] = b"view 1, later"
    await coordinator._async_update_data()
    assert len(device.plays) == 2


async def test_fast_frames_do_not_end_browsing_every_time(coordinator, device):
    await coordinator._async_update_data()
    device.content[0] = b"view 1, later"
    await coordinator._async_update_data()
    assert len(device.plays) == 1  # too soon after the last one

    coordinator._album._selected_at -= RESELECT_INTERVAL
    await coordinator._async_update_data()
    assert len(device.plays) == 2  # owed, though this frame is unchanged


class TestPreview:
    """The preview shows every view the device holds."""

    @pytest.fixture(autouse=True)
    def colours(self, coordinator):
        """Each screen its own colour."""
        self.colour = {0: (255, 0, 0), 1: (0, 255, 0), 2: (0, 0, 255)}
        scale = coordinator.renderer.scale

        def render(layout, _states, stem="dashboard"):
            index = coordinator._layouts.index(layout)
            frame = Image.new("RGB", (240 * scale, 240 * scale), self.colour[index])
            return str(self.colour[index]).encode(), frame, f"{stem}.jpg"

        with patch.object(coordinator, "_encode", side_effect=render):
            yield

    async def test_all_views_in_rotation_order(self, coordinator):
        await coordinator.async_set_screen(1)
        await coordinator._async_update_data()

        assert coordinator.last_image == _png(*self.colour.values())
        assert coordinator.preview_just_updated is True

    async def test_unchanged_views_do_not_touch_it(self, coordinator):
        await coordinator._async_update_data()
        await coordinator._async_update_data()

        assert coordinator.preview_just_updated is False

    async def test_a_change_to_any_view_updates_it(self, coordinator):
        await coordinator._async_update_data()
        self.colour[2] = (9, 9, 9)
        epoch, shown, at = coordinator._album._synced
        coordinator._album._synced = (epoch, shown, at - SYNC_INTERVAL)

        await coordinator._async_update_data()

        assert coordinator.preview_just_updated is True
        assert coordinator.last_image == _png(*self.colour.values())

    async def test_off_shows_the_one_view_again(self, coordinator):
        await coordinator._async_update_data()
        _set(coordinator, **{CONF_SEND_ALL_VIEWS: False})
        await coordinator._async_update_data()

        assert coordinator.last_image == _png(self.colour[0])

    @pytest.mark.parametrize(("count", "side"), [(1, 240), (2, 488), (4, 488), (5, 736)])
    def test_it_stays_square(self, count, side):
        image = Image.open(BytesIO(_png(*[(1, 2, 3)] * count)))
        assert image.size == (side, side)


async def test_views_are_uploaded_even_if_the_album_cannot_be_told(coordinator, device):
    with patch.object(device, "select_album_image", AsyncMock(side_effect=RuntimeError)):
        await coordinator._async_update_data()

    assert len(device.album) == 3


async def test_an_unassigned_view_leaves_and_own_pictures_stay(coordinator, device):
    device.album["holiday.jpg"] = b"mine"
    await coordinator._async_update_data()

    _set(coordinator, assigned_views=VIEWS[:2])
    await coordinator._async_update_data()

    assert set(device.album) == {"dashboard.jpg", "dashboard_view_2.jpg", "holiday.jpg"}


async def test_switching_off_removes_only_our_views(coordinator, device):
    device.album["holiday.jpg"] = b"mine"
    await coordinator._async_update_data()

    _set(coordinator, **{CONF_SEND_ALL_VIEWS: False})
    await coordinator._async_update_data()

    assert set(device.album) == {"dashboard.jpg", "holiday.jpg"}
    device.set_album_display.assert_awaited_once_with(gif_loop=None)
    device.get_pro_image_files.reset_mock()
    await coordinator._async_update_data()
    device.get_pro_image_files.assert_not_awaited()


async def test_a_failed_cleanup_is_tried_again(coordinator, device):
    await coordinator._async_update_data()
    _set(coordinator, **{CONF_SEND_ALL_VIEWS: False})

    with patch.object(device, "get_pro_image_files", AsyncMock(side_effect=TimeoutError)):
        await coordinator._async_update_data()
    assert "dashboard_view_2.jpg" in device.album

    await coordinator._async_update_data()
    assert set(device.album) == {"dashboard.jpg"}


async def test_a_failure_does_not_fail_the_view_on_screen(coordinator, device):
    with patch.object(device, "upload", AsyncMock(side_effect=TimeoutError)):
        result = await coordinator._async_update_data()

    assert result["success"] is True
    assert coordinator._album._synced is None  # retried on the next update
    await coordinator._async_update_data()
    assert len(device.album) == 3


async def test_a_change_during_the_sync_stops_it(coordinator, device):
    """Views rendered before an options change are not uploaded after it."""

    async def change(data: bytes, filename: str) -> None:
        coordinator._invalidate_push()
        await device._upload(data, filename)

    with patch.object(device, "upload", AsyncMock(side_effect=change)):
        await coordinator._async_update_data()

    assert device.uploaded == ["dashboard_view_2.jpg"]
    assert coordinator._album._synced is None


@pytest.mark.parametrize("state", ["paused", "builtin"])
async def test_nothing_is_uploaded_while_the_dashboard_is_not_shown(coordinator, device, state):
    if state == "paused":
        coordinator._paused = True
    else:
        coordinator.set_display_mode("builtin", 1)

    await coordinator._async_update_data()

    assert device.album == {}


async def test_the_managed_album_spares_the_views(coordinator, device):
    _set(coordinator, **{CONF_MANAGE_PRO_ALBUM: True})
    await coordinator._async_update_data()
    request = device.display_rendered_dashboard.await_args.args[0]
    assert request.allow_destructive_album_management is True
    assert request.keep_prefix == "dashboard_view_"

    _set(coordinator, **{CONF_SEND_ALL_VIEWS: False})
    await coordinator._async_update_data()
    assert device.display_rendered_dashboard.await_args.args[0].keep_prefix is None


async def test_a_notification_is_not_copied_into_the_album(hass, device):
    """Only the view on screen gives way to a notification."""
    coordinator = GeekMagicCoordinator(
        hass,
        device,
        {"screens": [{"widgets": []}, {"widgets": []}], CONF_SEND_ALL_VIEWS: True},
    )
    coordinator._notification_data = {"message": "Ding"}
    coordinator._notification_expiry = coordinator_module.time.monotonic() + 60

    await coordinator._async_update_data()

    assert set(device.album) == {"dashboard.jpg", "dashboard_view_2.jpg"}
    assert device.album["dashboard.jpg"] != device.album["dashboard_view_2.jpg"]


class TestProfile:
    async def test_cleanup_spares_the_prefix(self):
        transport = album("holiday.jpg", "dashboard.jpg", "dashboard_view_2.jpg")

        await StockProProfile(transport).keep_only_image("dashboard.jpg", "dashboard_view_")

        assert deleted(transport) == ["/delete?file=/image/holiday.jpg"]

    async def test_select_uses_the_path_the_firmware_lists(self):
        rows = "<tr><td><a href='/image//dashboard.jpg'>dashboard.jpg</a></td><td>16</td></tr>"
        transport = FakeTransport(text_by_path={"/filelist?dir=/image/": rows})
        profile = StockProProfile(transport)

        await profile.select_album_image("dashboard.jpg")

        assert [path for path, _action in transport.checked] == [
            "/set?album_path=/image//dashboard.jpg&album_autoplay=0"
        ]
        with pytest.raises(RuntimeError, match="was not found in the album"):
            await profile.select_album_image("gone.jpg")

    def test_only_the_pro_supports_it(self):
        assert StockProProfile(FakeTransport()).capabilities.supports_send_all_views is True
        assert StockUltraProfile(FakeTransport()).capabilities.supports_send_all_views is False


class TestSwitch:
    async def test_toggles_the_option(self, hass, coordinator):
        entry = MockConfigEntry(domain=DOMAIN, data={}, options=dict(coordinator.options))
        entry.add_to_hass(hass)
        coordinator.config_entry = entry
        switch = GeekMagicSendAllViewsSwitch(coordinator)
        switch.hass = hass
        assert switch.is_on is True

        await switch.async_turn_off()
        assert entry.options[CONF_SEND_ALL_VIEWS] is False
        assert entry.options["assigned_views"] == VIEWS

        await switch.async_turn_on()
        assert entry.options[CONF_SEND_ALL_VIEWS] is True

    @pytest.mark.parametrize("supported", [True, False])
    async def test_created_only_where_supported(self, hass, coordinator, device, supported):
        device.capabilities = FirmwareCapabilities(
            profile_id="x", display_name="x", supports_send_all_views=supported
        )
        entry = MockConfigEntry(domain=DOMAIN, data={})
        coordinator.config_entry = entry
        entry.runtime_data = coordinator
        add_entities = MagicMock()

        await async_setup_entry(hass, entry, add_entities)

        added = add_entities.call_args.args[0]
        assert any(isinstance(e, GeekMagicSendAllViewsSwitch) for e in added) is supported
