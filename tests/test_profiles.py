"""Tests for firmware profile adapters."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.geekmagic.const import (
    MODEL_PRO,
    MODEL_SD_PRO,
    MODEL_ULTRA,
    MODEL_WEATHER_CLOCK_LEGACY,
)
from custom_components.geekmagic.device import GeekMagicDevice
from custom_components.geekmagic.models import RenderedDashboardRequest
from custom_components.geekmagic.profiles import (
    SdProProfile,
    StockFirmwareProfile,
    StockProProfile,
    StockUltraProfile,
    UnknownStockProfile,
    WeatherClockLegacyProfile,
    detect_firmware_profile,
)
from custom_components.geekmagic.transport import DeviceRejectedError, DeviceTransport


class FakeTransport(DeviceTransport):
    """Minimal transport fake for profile adapter tests."""

    def __init__(
        self,
        json_by_path: dict[str, dict[str, object]] | None = None,
        text_by_path: dict[str, str] | None = None,
        errors_by_path: dict[str, Exception] | None = None,
    ) -> None:
        """Initialize fake transport responses."""
        self.host = "192.168.1.100"
        self.base_url = "http://192.168.1.100"
        self._session = None
        self._owns_session = True
        self.json_by_path = json_by_path or {}
        self.text_by_path = text_by_path or {}
        self.errors_by_path = errors_by_path or {}
        self.json_reads: list[str] = []
        self.checked: list[tuple[str, str]] = []
        self.uploads: list[tuple[str, str, bytes, str, str]] = []

    async def get_json(
        self,
        path: str,
        request_timeout: aiohttp.ClientTimeout | None = None,
    ) -> dict[str, object]:
        """Return configured JSON, raise a configured error, or raise 404."""
        self.json_reads.append(path)
        if path in self.errors_by_path:
            raise self.errors_by_path[path]
        if path not in self.json_by_path:
            raise aiohttp.ClientResponseError(
                request_info=MagicMock(),
                history=(),
                status=404,
                message="Not Found",
            )
        return self.json_by_path[path]

    async def get_text(
        self,
        path: str,
        request_timeout: aiohttp.ClientTimeout | None = None,
    ) -> str:
        """Return configured text or raise 404."""
        if path not in self.text_by_path:
            raise aiohttp.ClientResponseError(
                request_info=MagicMock(),
                history=(),
                status=404,
                message="Not Found",
            )
        return self.text_by_path[path]

    async def get_checked(
        self,
        path: str,
        action: str,
        request_timeout: aiohttp.ClientTimeout | None = None,
    ) -> None:
        """Record checked GET requests."""
        self.checked.append((path, action))

    async def post_file(
        self,
        path: str,
        field_name: str,
        image_data: bytes,
        filename: str,
        content_type: str,
    ) -> None:
        """Record multipart uploads."""
        self.uploads.append((path, field_name, image_data, filename, content_type))


@pytest.mark.asyncio
async def test_ultra_profile_uploads_and_selects_direct_image() -> None:
    """Ultra stock profile uses theme 3 and direct image selection."""
    transport = FakeTransport(
        {
            "/app.json": {"theme": "3", "brt": "71", "img": "/image/old.jpg"},
            "/space.json": {"total": 1000, "free": 400},
            "/brt.json": {"brt": "71"},
        }
    )
    profile = StockUltraProfile(transport)

    assert profile.capabilities.profile_id == MODEL_ULTRA
    assert profile.capabilities.custom_image_theme == 3
    assert profile.capabilities.display_mechanism == "direct_image"

    state = await profile.get_state()
    assert state.theme == 3
    assert state.brightness == 71
    assert state.current_image == "/image/old.jpg"
    assert await profile.get_brightness() == 71

    space = await profile.get_space()
    assert space.total == 1000
    assert space.free == 400

    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )

    assert transport.uploads == [
        ("/doUpload?dir=/image/", "file", b"jpeg", "dashboard.jpg", "image/jpeg")
    ]
    assert transport.checked == [
        ("/set?theme=3", "theme update"),
        ("/set?img=/image/dashboard.jpg", "image selection for /image/dashboard.jpg"),
    ]


@pytest.mark.asyncio
async def test_ultra_profile_brightness_range_reaches_full_backlight() -> None:
    """Ultra backlight goes up to 255; the stock web UI's 100 is not the max."""
    transport = FakeTransport()
    profile = StockUltraProfile(transport)

    assert profile.capabilities.brightness_range == (0, 255)

    await profile.set_brightness(255)
    await profile.set_brightness(400)

    assert transport.checked == [
        ("/set?brt=255", "brightness update"),
        ("/set?brt=255", "brightness update"),
    ]


@pytest.mark.asyncio
async def test_pro_profile_uses_picture_theme_without_buttons_by_default() -> None:
    """Pro stock profile uses theme 4 and does not press menu buttons by default."""
    transport = FakeTransport(
        {
            "/.sys/brt.json": {"brt": "85"},
            "/.sys/album.json": {"i_i": "5", "gif_loop": "2", "autoplay": "1"},
        }
    )
    profile = StockProProfile(transport)

    assert profile.capabilities.profile_id == MODEL_PRO
    assert profile.capabilities.custom_image_theme == 4
    assert profile.capabilities.display_mechanism == "picture_album"
    assert profile.capabilities.requires_managed_album is True
    assert await profile.get_brightness() == 85

    album = await profile.get_album_settings()
    assert album.interval == 5
    assert album.gif_loop == 2
    assert album.autoplay == 1

    # The album already has an autoplay setting: the user's choice stands.
    await profile.set_image("dashboard.jpg")
    assert transport.checked == [("/set?theme=4", "theme update")]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("255", 0),
        ("189", 66),
        ("155", 100),
        ("100", 100),
        ("85", 85),
    ],
)
async def test_pro_profile_undoes_inverted_brightness_readback(raw: str, expected: int) -> None:
    """Pro read-back is 255 - percent, so /set?brt=66 reads back as 189 (issue #172)."""
    transport = FakeTransport({"/.sys/brt.json": {"brt": raw}})
    profile = StockProProfile(transport)

    assert await profile.get_brightness() == expected


@pytest.mark.asyncio
async def test_pro_profile_brightness_write_and_readback_keep_the_percentage() -> None:
    """A written percentage survives the device's inverted storage."""
    transport = FakeTransport()
    profile = StockProProfile(transport)

    await profile.set_brightness(66)

    # The firmware stores a 66% write as 189; the next poll must report 66.
    transport.json_by_path["/.sys/brt.json"] = {"brt": "189"}
    assert await profile.get_brightness() == 66
    assert transport.checked == [("/set?brt=66", "brightness update")]


@pytest.mark.asyncio
async def test_pro_profile_menu_navigation_is_explicit() -> None:
    """Pro stock profile only presses buttons when the request opts in."""
    # No /.sys/album.json yet: the first selection configures the album.
    transport = FakeTransport()
    profile = StockProProfile(transport)

    with patch("custom_components.geekmagic.profiles.stock.asyncio.sleep", new_callable=AsyncMock):
        await profile.set_image("dashboard.jpg", try_menu_navigation=True)

    assert [path for path, _action in transport.checked] == [
        "/set?i_i=1&gif_loop=1&autoplay=1",
        "/set?theme=4",
        "/set?enter=-1",
        "/set?page=1",
        "/set?enter=-1",
    ]


PRO_ALBUM_WRITE = "/set?i_i=1&gif_loop=1&autoplay=1"
PRO_FILELIST = (
    "<a href='/image/dashboard.jpg'>dashboard.jpg</a></td><td>12</td>"
    "<a href='/image/holiday.jpg'>holiday.jpg</a></td><td>34</td>"
)


def _pro_album_writes(transport: FakeTransport) -> list[str]:
    """Return the album-settings writes the profile sent."""
    return [path for path, action in transport.checked if action == "album display update"]


@pytest.mark.asyncio
@pytest.mark.parametrize("managed", [True, False])
@pytest.mark.parametrize("autoplay", [0, 1, "0", "1"])
async def test_pro_refresh_leaves_configured_album_autoplay_alone(
    managed: bool, autoplay: object
) -> None:
    """Regression test for issue #158: refreshes must not rewrite Auto display.

    Every dashboard refresh used to send ``autoplay=1``, re-enabling the
    Picture slideshow the user had turned off in the device web UI. The
    setting persists on the device in ``/.sys/album.json``; once it exists it
    is the user's, whatever its value, managed album or not.
    """
    transport = FakeTransport(
        {"/.sys/album.json": {"i_i": "10", "gif_loop": "1", "autoplay": autoplay}},
        {"/filelist?dir=/image/": PRO_FILELIST},
    )
    profile = StockProProfile(transport)

    for _ in range(3):
        await profile.display_rendered_dashboard(
            RenderedDashboardRequest(
                image_data=b"jpeg",
                filename="dashboard.jpg",
                allow_destructive_album_management=managed,
            )
        )

    assert _pro_album_writes(transport) == []
    assert all("autoplay" not in path for path, _action in transport.checked)
    assert transport.checked.count(("/set?theme=4", "theme update")) == 3
    # The album is read once per profile, not on every refresh.
    assert transport.json_reads == ["/.sys/album.json"]


@pytest.mark.asyncio
@pytest.mark.parametrize("managed", [True, False])
async def test_pro_first_refresh_configures_unset_album_once(managed: bool) -> None:
    """An album that was never configured gets Auto display once, then is left alone.

    Pro V3.3.x only repaints an overwritten dashboard.jpg while the Picture
    slideshow cycles (issue #8), so a device whose album has no settings yet
    still gets the 1 s autoplay the integration has always sent. Later
    refreshes must not send it again.
    """
    transport = FakeTransport(text_by_path={"/filelist?dir=/image/": PRO_FILELIST})
    profile = StockProProfile(transport)

    for _ in range(3):
        await profile.display_rendered_dashboard(
            RenderedDashboardRequest(
                image_data=b"jpeg",
                filename="dashboard.jpg",
                allow_destructive_album_management=managed,
            )
        )

    assert _pro_album_writes(transport) == [PRO_ALBUM_WRITE]
    # The settings go out before the first Picture theme switch.
    assert transport.checked.index((PRO_ALBUM_WRITE, "album display update")) < (
        transport.checked.index(("/set?theme=4", "theme update"))
    )
    assert transport.json_reads == ["/.sys/album.json"]


@pytest.mark.asyncio
async def test_pro_album_without_autoplay_key_is_configured() -> None:
    """An album.json without the autoplay key counts as unconfigured."""
    transport = FakeTransport({"/.sys/album.json": {"i_i": "10"}})
    profile = StockProProfile(transport)

    await profile.set_image("dashboard.jpg")
    await profile.set_image("dashboard.jpg")

    assert _pro_album_writes(transport) == [PRO_ALBUM_WRITE]


@pytest.mark.asyncio
async def test_pro_album_read_failure_skips_write_and_retries() -> None:
    """A failed album read never forces autoplay and never fails the refresh."""
    transport = FakeTransport(
        {"/.sys/album.json": {"i_i": "10", "gif_loop": "1", "autoplay": 0}},
        errors_by_path={"/.sys/album.json": aiohttp.ClientConnectionError("timeout")},
    )
    profile = StockProProfile(transport)

    await profile.set_image("dashboard.jpg")
    assert transport.checked == [("/set?theme=4", "theme update")]

    # The next refresh retries the read; the user's autoplay=0 then stands.
    del transport.errors_by_path["/.sys/album.json"]
    await profile.set_image("dashboard.jpg")
    await profile.set_image("dashboard.jpg")

    assert _pro_album_writes(transport) == []
    assert transport.json_reads == ["/.sys/album.json", "/.sys/album.json"]


@pytest.mark.asyncio
async def test_sdpro_profile_uses_photo_slideshow_operations() -> None:
    """SD_PRO profile owns config, upload, and slideshow toggles."""
    transport = FakeTransport(
        {
            "/config": {"theme": 1, "brightness": 100},
            "/photo/list": {
                "total": 10,
                "used": 2,
                "interval": 7,
                "files": [
                    {"name": "old.jpg", "size": 123, "enabled": True},
                    {"name": "dashboard.jpg", "size": 456, "enabled": False},
                ],
            },
            "/theme/list": {
                "interval": 30,
                "themes": [
                    {"id": 1, "name": "Weather", "enabled": True},
                    {"id": 2, "name": "Photo", "enabled": False},
                ],
            },
        }
    )
    profile = SdProProfile(transport)

    assert profile.capabilities.profile_id == MODEL_SD_PRO
    assert profile.capabilities.custom_image_theme == 2
    assert profile.capabilities.display_mechanism == "photo_slideshow"

    state = await profile.get_state()
    assert state.theme == 1
    assert state.brightness == 100

    await profile.set_brightness(150)
    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )

    assert transport.uploads == [("/photo/upload", "file", b"jpeg", "dashboard.jpg", "image/jpeg")]
    assert [path for path, _action in transport.checked] == [
        "/api/set?key=lcd_brightness&value=99",
        "/photo/toggle?name=dashboard.jpg&state=1",
        "/photo/toggle?name=old.jpg&state=0",
        "/theme/toggle?id=2&state=1",
        "/theme/toggle?id=1&state=0",
        "/photo/interval?val=1",
        "/api/set?key=theme&value=2",
    ]


@pytest.mark.asyncio
async def test_sdpro_prepare_exclusive_photo_enables_targets_before_disabling() -> None:
    """Target photo and theme are enabled before any others are disabled (issue #323).

    SD_PRO firmware rejects disabling the last enabled theme with HTTP 403, so
    enabling the target first avoids ever dropping to zero enabled themes.
    Already-disabled non-target items are skipped.
    """
    transport = FakeTransport(
        {
            "/photo/list": {
                "total": 10,
                "used": 3,
                "interval": 5,
                "files": [
                    {"name": "alpha.jpg", "size": 100, "enabled": True},
                    {"name": "beta.jpg", "size": 100, "enabled": False},
                    {"name": "dashboard.jpg", "size": 200, "enabled": False},
                    {"name": "gamma.jpg", "size": 100, "enabled": True},
                ],
            },
            "/theme/list": {
                "interval": 30,
                "themes": [
                    {"id": 0, "name": "Classic", "enabled": True},
                    {"id": 1, "name": "Weather", "enabled": False},
                    {"id": 2, "name": "Photo", "enabled": False},
                    {"id": 3, "name": "Dial", "enabled": True},
                ],
            },
        }
    )
    profile = SdProProfile(transport)

    await profile.prepare_exclusive_photo("dashboard.jpg")

    paths = [path for path, _action in transport.checked]
    assert paths == [
        "/photo/toggle?name=dashboard.jpg&state=1",
        "/photo/toggle?name=alpha.jpg&state=0",
        "/photo/toggle?name=gamma.jpg&state=0",
        "/theme/toggle?id=2&state=1",
        "/theme/toggle?id=0&state=0",
        "/theme/toggle?id=3&state=0",
        "/photo/interval?val=1",
        "/api/set?key=theme&value=2",
    ]
    # Explicit ordering assertions: enables happen strictly before disables.
    assert paths.index("/photo/toggle?name=dashboard.jpg&state=1") < paths.index(
        "/photo/toggle?name=alpha.jpg&state=0"
    )
    assert paths.index("/theme/toggle?id=2&state=1") < paths.index("/theme/toggle?id=0&state=0")


@pytest.mark.asyncio
async def test_sdpro_prepare_exclusive_photo_skips_toggles_when_already_desired() -> None:
    """No /photo/toggle or /theme/toggle requests are sent when already in desired state."""
    transport = FakeTransport(
        {
            "/photo/list": {
                "total": 10,
                "used": 2,
                "interval": 1,
                "files": [
                    {"name": "old.jpg", "size": 100, "enabled": False},
                    {"name": "dashboard.jpg", "size": 200, "enabled": True},
                ],
            },
            "/theme/list": {
                "interval": 30,
                "themes": [
                    {"id": 0, "name": "Classic", "enabled": False},
                    {"id": 1, "name": "Weather", "enabled": False},
                    {"id": 2, "name": "Photo", "enabled": True},
                ],
            },
        }
    )
    profile = SdProProfile(transport)

    await profile.prepare_exclusive_photo("dashboard.jpg")

    paths = [path for path, _action in transport.checked]
    assert not any(path.startswith("/photo/toggle") for path in paths)
    assert not any(path.startswith("/theme/toggle") for path in paths)
    assert paths == [
        "/photo/interval?val=1",
        "/api/set?key=theme&value=2",
    ]


@pytest.mark.asyncio
async def test_sdpro_prepare_exclusive_photo_falls_back_when_custom_image_theme_is_none() -> None:
    """When custom_image_theme is None, fall back to theme 2 instead of disabling all themes."""
    transport = FakeTransport(
        {
            "/photo/list": {
                "total": 10,
                "used": 1,
                "interval": 1,
                "files": [
                    {"name": "dashboard.jpg", "size": 200, "enabled": True},
                ],
            },
            "/theme/list": {
                "interval": 30,
                "themes": [
                    {"id": 1, "name": "Weather", "enabled": True},
                    {"id": 2, "name": "Photo", "enabled": False},
                ],
            },
        }
    )
    profile = SdProProfile(transport)
    profile.custom_image_theme = None

    await profile.prepare_exclusive_photo("dashboard.jpg")

    assert [path for path, _action in transport.checked] == [
        "/theme/toggle?id=2&state=1",
        "/theme/toggle?id=1&state=0",
        "/photo/interval?val=1",
        "/api/set?key=theme&value=2",
    ]


@pytest.mark.asyncio
async def test_sdpro_profile_reboots_via_restart() -> None:
    """SD_PRO restarts on /restart; it has no stock /set?reboot=1 console."""
    transport = FakeTransport()
    profile = SdProProfile(transport)

    await profile.reboot()

    assert transport.checked == [("/restart", "reboot")]


@pytest.mark.parametrize(
    ("profile_cls", "supported"),
    [
        (StockUltraProfile, True),
        (StockProProfile, True),
        (SdProProfile, True),
        (WeatherClockLegacyProfile, True),
        (UnknownStockProfile, False),
    ],
)
def test_profiles_report_reboot_support(profile_cls, supported) -> None:
    """Only firmware with a known restart endpoint advertises reboot."""
    assert profile_cls(FakeTransport()).capabilities.supports_reboot is supported


class DisconnectingTransport(FakeTransport):
    """Transport whose checked GETs fail with a fixed error."""

    def __init__(self, error: Exception) -> None:
        """Initialize with the error every checked GET raises."""
        super().__init__()
        self.error = error

    async def get_checked(
        self,
        path: str,
        action: str,
        request_timeout: aiohttp.ClientTimeout | None = None,
    ) -> None:
        """Record the request, then fail."""
        await super().get_checked(path, action, request_timeout)
        raise self.error


def connect_error() -> aiohttp.ClientConnectorError:
    """Return the error aiohttp raises when no connection could be opened."""
    return aiohttp.ClientConnectorError(MagicMock(), OSError(111, "Connection refused"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "profile_cls", [StockUltraProfile, SdProProfile, WeatherClockLegacyProfile]
)
async def test_reboot_accepts_device_dropping_the_connection(profile_cls) -> None:
    """A device that restarts before answering has still taken the reboot."""
    transport = DisconnectingTransport(aiohttp.ServerDisconnectedError())

    await profile_cls(transport).reboot()

    assert [action for _path, action in transport.checked] == ["reboot"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        aiohttp.ServerDisconnectedError(),
        aiohttp.SocketTimeoutError("Timeout on reading data from socket"),
        aiohttp.ClientOSError(54, "Connection reset by peer"),
    ],
    ids=["disconnected", "read_timeout", "reset"],
)
async def test_reboot_accepts_failures_after_the_request_reached_the_device(error) -> None:
    """Once connected, a dropped, reset or silent answer means it is restarting."""
    await StockUltraProfile(DisconnectingTransport(error)).reboot()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        connect_error(),
        aiohttp.ConnectionTimeoutError("Connection timeout to host"),
        aiohttp.ClientResponseError(MagicMock(), (), status=500, message="Error"),
        DeviceRejectedError("Device rejected reboot: FAIL"),
    ],
    ids=["refused", "connect_timeout", "http_error", "rejected"],
)
async def test_reboot_raises_when_device_did_not_take_it(error) -> None:
    """Connection failures and FAIL bodies are not mistaken for a reboot."""
    with pytest.raises(type(error)):
        await StockUltraProfile(DisconnectingTransport(error)).reboot()


@pytest.mark.asyncio
async def test_reboot_request_is_bounded_by_a_short_timeout() -> None:
    """A device that goes silent mid-reboot must not hold the caller for long."""
    transport = FakeTransport()
    with patch.object(transport, "get_checked", new_callable=AsyncMock) as get_checked:
        await StockProProfile(transport).reboot()

    assert get_checked.await_args is not None
    timeout = get_checked.await_args.kwargs["request_timeout"]
    assert isinstance(timeout, aiohttp.ClientTimeout)
    assert timeout.connect is not None
    assert timeout.connect <= 10
    assert timeout.sock_read is not None
    assert timeout.sock_read <= 10


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_reisolates_photo_slot_after_reboot() -> None:
    """Slot isolation is redone after a reboot instead of trusting it persisted."""
    transport = FakeTransport()
    profile = WeatherClockLegacyProfile(transport)
    request = RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    await profile.display_rendered_dashboard(request)

    await profile.reboot()
    transport.checked.clear()
    await profile.display_rendered_dashboard(request)

    assert ("/file1-switch?getstate=1", "enable photo slot 1") in transport.checked


@pytest.mark.asyncio
async def test_detects_sdpro_profile_from_theme_list() -> None:
    """Detection falls through to SD_PRO when stock paths are absent."""
    transport = FakeTransport({"/theme/list": {"themes": [{"id": 2, "name": "Photo"}]}})

    profile = await detect_firmware_profile(transport)

    assert profile.capabilities.profile_id == MODEL_SD_PRO


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_reads_state_and_pushes_to_photo_slot_1() -> None:
    """Legacy Weather Clock profile polls /home?num= and drives Photo mode + slot 1.

    Photo mode as the gate for slot visibility was confirmed against real
    hardware: setting the GIF selector alone did nothing until themeselect
    was also switched to Photo (2).
    """
    transport = FakeTransport(
        text_by_path={
            "/home?num=1": "2",
            "/home?num=8": "71",
        }
    )
    profile = WeatherClockLegacyProfile(transport)

    assert profile.capabilities.profile_id == MODEL_WEATHER_CLOCK_LEGACY
    assert profile.capabilities.custom_image_theme == 2
    assert profile.capabilities.brightness_range == (2, 99)

    state = await profile.get_state()
    assert state.theme == 2
    assert state.brightness == 71
    assert state.current_image is None
    assert await profile.get_brightness() == 71

    space = await profile.get_space()
    assert space.total == 0
    assert space.free == 0

    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )

    # Uploads always go to slot 1 (file1.jpg) regardless of the caller's
    # filename, matching the device's own client-side JS per slot. The
    # slots are pinned on the first push even though the readback already
    # reported Photo mode; the mode switch itself is skipped because of it.
    assert transport.uploads == [("/upload", "imageFile", b"jpeg", "file1.jpg", "image/jpeg")]
    assert transport.checked == [
        ("/file1-switch?getstate=1", "enable photo slot 1"),
        ("/file2-switch?getstate=0", "disable file2"),
        ("/file3-switch?getstate=0", "disable file3"),
        ("/file4-switch?getstate=0", "disable file4"),
        ("/file5-switch?getstate=0", "disable file5"),
    ]


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_switches_to_photo_mode_on_first_push() -> None:
    """With no readback yet, the first push pins the slots and selects Photo mode."""
    transport = FakeTransport()
    profile = WeatherClockLegacyProfile(transport)

    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )

    assert transport.checked == [
        ("/file1-switch?getstate=1", "enable photo slot 1"),
        ("/file2-switch?getstate=0", "disable file2"),
        ("/file3-switch?getstate=0", "disable file3"),
        ("/file4-switch?getstate=0", "disable file4"),
        ("/file5-switch?getstate=0", "disable file5"),
        ("/themeselect?getstate=2", "theme update"),
    ]
    assert profile.last_theme == 2
    assert profile.last_image == "file1.jpg"


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_skips_redundant_setup_once_in_photo_mode() -> None:
    """Second and later pushes skip the slot-isolation round-trips.

    The coordinator calls set_image() on every refresh cycle (as often as
    every few seconds); once already in Photo mode, only the upload itself
    is needed -- re-running the 5 extra HTTP calls every cycle would add
    real, avoidable latency on real hardware.
    """
    transport = FakeTransport()
    profile = WeatherClockLegacyProfile(transport)

    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )
    first_push_calls = list(transport.checked)
    assert first_push_calls  # slots pinned + Photo mode selected

    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )

    assert transport.uploads == [("/upload", "imageFile", b"jpeg", "file1.jpg", "image/jpeg")] * 2
    assert transport.checked == first_push_calls


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_reenters_photo_mode_after_readback() -> None:
    """A state poll that finds the device outside Photo mode re-arms the setup.

    The skip in set_image() trusts the cached theme. Without refreshing it
    from the device, a reboot or a manual mode change on the web UI would
    leave the integration uploading into a slot nobody can see.
    """
    transport = FakeTransport(text_by_path={"/home?num=1": "0", "/home?num=8": "50"})
    profile = WeatherClockLegacyProfile(transport)
    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )
    assert profile.last_theme == 2
    transport.checked.clear()

    # The device rebooted into Classic (or someone changed the mode by hand).
    state = await profile.get_state()
    assert state.theme == 0
    assert profile.last_theme == 0

    await profile.display_rendered_dashboard(
        RenderedDashboardRequest(image_data=b"jpeg", filename="dashboard.jpg")
    )

    # Slots stay pinned from the first push; only the mode switch is redone.
    assert transport.checked == [("/themeselect?getstate=2", "theme update")]
    assert profile.last_theme == 2


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_get_space_probes_device() -> None:
    """get_space() must hit the device: it is the connectivity check behind test_connection()."""
    transport = FakeTransport()
    profile = WeatherClockLegacyProfile(transport)

    with pytest.raises(aiohttp.ClientResponseError):
        await profile.get_space()


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_uses_own_brightness_and_reboot_paths() -> None:
    """Legacy Weather Clock brightness/reboot use its own non-/set paths."""
    transport = FakeTransport()
    profile = WeatherClockLegacyProfile(transport)

    await profile.set_brightness(150)
    await profile.reboot()

    assert transport.checked == [
        ("/updateLEDBrightness?ledBrightness=99", "brightness update"),
        ("/restart", "reboot"),
    ]


@pytest.mark.asyncio
async def test_weather_clock_legacy_profile_rejects_unsupported_operations() -> None:
    """Operations with no known endpoint on this firmware fail loudly, not silently."""
    transport = FakeTransport()
    profile = WeatherClockLegacyProfile(transport)

    assert not isinstance(profile, StockFirmwareProfile)
    assert not hasattr(profile, "navigate_next")
    assert not hasattr(profile, "get_album_settings")
    assert not hasattr(profile, "get_image_files")

    device = GeekMagicDevice("192.168.1.100", model=MODEL_WEATHER_CLOCK_LEGACY)
    with pytest.raises(NotImplementedError):
        await device.navigate_next()
    with pytest.raises(NotImplementedError):
        await device.get_album_settings()
    with pytest.raises(NotImplementedError):
        await device.get_pro_image_files()
    with pytest.raises(NotImplementedError):
        await device.clear_images()


@pytest.mark.asyncio
async def test_detects_weather_clock_legacy_profile_from_root_page_fingerprint() -> None:
    """Detection falls through to the legacy Weather Clock profile as a last resort."""
    transport = FakeTransport(
        text_by_path={
            "/": (
                '<select id="giflist" name="option">...</select>'
                "<form method='get' action='/connect'></form>"
            )
        }
    )

    profile = await detect_firmware_profile(transport)

    assert profile.capabilities.profile_id == MODEL_WEATHER_CLOCK_LEGACY


@pytest.mark.asyncio
async def test_detection_falls_back_to_unknown_when_no_fingerprint_matches() -> None:
    """Detection still falls back to unknown when nothing, including the root page, matches."""
    transport = FakeTransport(text_by_path={"/": "<html>not a recognized device</html>"})

    profile = await detect_firmware_profile(transport)

    assert profile.capabilities.profile_id == "unknown"


@pytest.mark.asyncio
async def test_sdpro_prepare_exclusive_photo_keeps_the_others_when_the_photo_is_absent() -> None:
    """A stale listing must not blank the screen: "exclusive" with the target
    missing from it would disable every photo the device has."""
    transport = FakeTransport(
        {
            "/photo/list": {
                "total": 10,
                "used": 2,
                "interval": 1,
                "files": [
                    {"name": "alpha.jpg", "size": 100, "enabled": True},
                    {"name": "beta.jpg", "size": 100, "enabled": True},
                ],
            },
            "/theme/list": {
                "interval": 30,
                "themes": [
                    {"id": 1, "name": "Weather", "enabled": True},
                    {"id": 2, "name": "Photo", "enabled": False},
                ],
            },
        }
    )
    profile = SdProProfile(transport)

    await profile.prepare_exclusive_photo("dashboard.jpg")

    paths = [path for path, _action in transport.checked]
    assert not [path for path in paths if path.startswith("/photo/toggle")], paths
    # The theme side still runs: its target is on the device.
    assert paths == [
        "/theme/toggle?id=2&state=1",
        "/theme/toggle?id=1&state=0",
        "/photo/interval?val=1",
        "/api/set?key=theme&value=2",
    ]


@pytest.mark.asyncio
async def test_sdpro_prepare_exclusive_photo_keeps_the_themes_when_the_theme_is_absent() -> None:
    """Same, for the theme: disabling every theme is what the firmware's 403
    on the last enabled theme exists to prevent."""
    transport = FakeTransport(
        {
            "/photo/list": {
                "total": 10,
                "used": 1,
                "interval": 5,
                "files": [
                    {"name": "alpha.jpg", "size": 100, "enabled": True},
                    {"name": "dashboard.jpg", "size": 200, "enabled": False},
                ],
            },
            "/theme/list": {
                "interval": 30,
                "themes": [{"id": 0, "name": "Classic", "enabled": True}],
            },
        }
    )
    profile = SdProProfile(transport)

    await profile.prepare_exclusive_photo("dashboard.jpg")

    paths = [path for path, _action in transport.checked]
    assert not [path for path in paths if path.startswith("/theme/toggle")], paths
    assert paths == [
        "/photo/toggle?name=dashboard.jpg&state=1",
        "/photo/toggle?name=alpha.jpg&state=0",
        "/photo/interval?val=1",
        "/api/set?key=theme&value=2",
    ]
