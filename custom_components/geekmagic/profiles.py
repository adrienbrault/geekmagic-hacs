"""Firmware profile adapters for GeekMagic devices."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Mapping
from typing import Any, cast
from urllib.parse import quote

import aiohttp

from .const import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    MAX_IMAGE_SIZE,
    MODEL_MAX,
    MODEL_PRO,
    MODEL_SD_PRO,
    MODEL_ULTRA,
    MODEL_UNKNOWN,
    MODEL_WEATHER_CLOCK_LEGACY,
)
from .models import (
    AlbumSettings,
    DeviceFile,
    DeviceFileBackup,
    DeviceState,
    FirmwareCapabilities,
    MaxDeviceConfig,
    RenderedDashboardRequest,
    SdProPhoto,
    SdProPhotoSettings,
    SdProTheme,
    SdProThemeSettings,
    SpaceInfo,
)
from .transport import DeviceRejectedError, DeviceTransport

_LOGGER = logging.getLogger(__name__)

PRO_BUILTIN_MODES: dict[str, int] = {
    "Bitcoin": 0,
    "CoinGecko": 1,
    "Stocks": 2,
    "Weather": 3,
    "Monitor": 5,
    "Clock": 6,
    "Ideas": 7,
}

ULTRA_BUILTIN_MODES: dict[str, int] = {
    "Weather Clock Today": 1,
    "Weather Forecast": 2,
    "Time Style 1": 4,
    "Time Style 2": 5,
    "Time Style 3": 6,
    "Simple Weather Clock": 7,
}

SD_PRO_BUILTIN_MODES: dict[str, int] = {
    "Classic": 0,
    "Weather": 1,
    "Photo": 2,
    "Dial": 3,
    "Simple": 4,
    "Weather Forecast": 5,
    "Flip Clock": 6,
}

# themeselect values, excluding Photo (2) which is the custom-image slot.
WEATHER_CLOCK_LEGACY_BUILTIN_MODES: dict[str, int] = {
    "Classic": 0,
    "Simple": 1,
    "Dial": 3,
}

# SmallTV-Max screen names exposed by GET /api/state and POST /api/screen/switch.
# "frame" is the dedicated HA Screen (synthetic theme ID 100).
MAX_SCREEN_FRAME = "frame"
MAX_CUSTOM_THEME = 100
_MAX_BUILTIN_SCREENS: tuple[tuple[str, int, str], ...] = (
    ("Home", 0, "home"),
    ("Pixel Clock", 1, "pixel_clock"),
    ("Nixie Clock", 2, "clock4"),
    ("Weather Overview", 3, "clock0"),
    ("Weather Detail", 4, "clock1"),
    ("Weather Calendar", 5, "clock2"),
    ("Weather Album", 6, "clock3"),
    ("Weather Forecast", 7, "forecast"),
    ("Weather Radar", 8, "weather_radar"),
    ("Market Overview", 9, "coins0"),
    ("Market Spotlight", 10, "coins1"),
    ("Market Watchlist", 11, "coins2"),
    ("Market Compact", 12, "coins3"),
    ("Stopwatch", 13, "stopwatch"),
    ("Countdown", 14, "countdown"),
    ("Pomodoro", 15, "pomodoro"),
    ("Air Radar", 16, "radar"),
    ("AI Usage", 17, "ai_usage"),
)
MAX_BUILTIN_MODES: dict[str, int] = {label: tid for label, tid, _ in _MAX_BUILTIN_SCREENS}
_MAX_THEME_TO_SCREEN: dict[int, str] = {
    **{tid: screen for _, tid, screen in _MAX_BUILTIN_SCREENS},
    MAX_CUSTOM_THEME: MAX_SCREEN_FRAME,
}
_MAX_SCREEN_TO_THEME: dict[str, int] = {
    **{screen: tid for _, tid, screen in _MAX_BUILTIN_SCREENS},
    MAX_SCREEN_FRAME: MAX_CUSTOM_THEME,
}
MAX_DEFAULT_WIDTH = 480
MAX_DEFAULT_HEIGHT = 272
MAX_DEFAULT_FRAME_BYTES = 262144
MAX_DEFAULT_BUZZER_PRESETS: dict[str, int] = {
    "Soft Click": 0,
    "Metal Tick": 1,
    "Long Click": 2,
    "Bright Tick": 3,
    "Crisp Tick": 4,
    "Triple Tick": 5,
}
MAX_STARTUP_SCREENS: dict[str, str] = {
    "HA Screen": MAX_SCREEN_FRAME,
    **{label: screen for label, _, screen in _MAX_BUILTIN_SCREENS},
}

# Connecting and the answer each get a few seconds: a device that accepted
# the connection and then went silent is restarting, not slow.
REBOOT_TIMEOUT = aiohttp.ClientTimeout(total=None, connect=5, sock_read=5)


def _reboot_request_reached_device(err: aiohttp.ClientError) -> bool:
    """Return whether a reboot request failed only after reaching the device."""
    if isinstance(err, (aiohttp.ClientConnectorError, aiohttp.ConnectionTimeoutError)):
        return False
    # Disconnect, read timeout, or reset once the connection was open.
    return isinstance(
        err,
        (aiohttp.ServerDisconnectedError, aiohttp.SocketTimeoutError, aiohttp.ClientOSError),
    )


PRO_PICTURE_WARNING = (
    "SmallTV Pro Picture mode is a slideshow. Manually select the Picture app "
    "on the device; the integration will not press menu buttons automatically."
)

WEATHER_CLOCK_LEGACY_WARNINGS = (
    "This profile was built from a static reverse-engineering capture "
    "(docs/devices/smart-weather-clock-legacy/); brightness, theme "
    "switching, and the Photo-mode image push have been confirmed against "
    "real hardware, but reboot and the built-in Classic/Simple/Dial modes "
    "have not. Please report anything unexpected (see "
    "docs/devices/smart-weather-clock-legacy/report.md 'Things to verify "
    "manually').",
    "This device also has a separate decorative GIF selector "
    "(spaceman/bird/totoro/hutao/customization) shown only in Classic mode "
    "that this integration does not control.",
)


def optional_int(value: object) -> int | None:
    """Parse an optional integer value returned by device JSON."""
    if value is None:
        return None
    if isinstance(value, str) and value == "":
        return None
    try:
        return int(cast("Any", value))
    except (TypeError, ValueError):
        return None


def content_type_for_filename(filename: str) -> str:
    """Return a multipart content type for an uploaded file."""
    if filename.lower().endswith(".png"):
        return "image/png"
    if filename.lower().endswith(".gif"):
        return "image/gif"
    return "image/jpeg"


def state_from_stock_data(data: dict[str, object]) -> DeviceState:
    """Build DeviceState from a stock firmware state payload."""
    return DeviceState(
        theme=optional_int(data.get("theme")),
        brightness=optional_int(data.get("brt")),
        current_image=str(data["img"]) if data.get("img") else None,
    )


class FirmwareProfile:
    """Base adapter for a GeekMagic firmware profile."""

    profile_id = MODEL_UNKNOWN
    default_display_name = "SmallTV"
    default_builtin_modes: dict[str, int] = ULTRA_BUILTIN_MODES
    custom_image_theme: int | None = 3
    display_mechanism = "direct_image"
    brightness_range = (0, 100)
    user_warnings: tuple[str, ...] = ()
    supports_rendered_dashboard = False
    supports_reboot = True
    requires_managed_album = False
    default_width = DISPLAY_WIDTH
    default_height = DISPLAY_HEIGHT
    default_max_image_bytes = MAX_IMAGE_SIZE
    supports_animations = True
    writes_to_flash = True
    respects_manual_screen_switch = False

    def __init__(
        self,
        transport: DeviceTransport,
        *,
        profile_id: str | None = None,
        model_name: str | None = None,
        firmware_version: str | None = None,
    ) -> None:
        """Initialize the firmware profile adapter."""
        self.transport = transport
        self._profile_id = profile_id or self.profile_id
        self.model_name = model_name
        self.firmware_version = firmware_version
        self._width = self.default_width
        self._height = self.default_height
        self._max_image_bytes = self.default_max_image_bytes
        self._last_theme: int | None = None
        self._last_image: str | None = None
        self._image_select_rejected = False

    @property
    def capabilities(self) -> FirmwareCapabilities:
        """Return firmware capabilities for runtime/UI callers."""
        return FirmwareCapabilities(
            profile_id=self._profile_id,
            display_name=self.model_name or self.default_display_name,
            firmware_version=self.firmware_version,
            supports_rendered_dashboard=self.supports_rendered_dashboard,
            supports_reboot=self.supports_reboot,
            builtin_modes=dict(self.default_builtin_modes),
            custom_image_theme=self.custom_image_theme,
            display_mechanism=self.display_mechanism,
            brightness_range=self.brightness_range,
            user_warnings=self.user_warnings,
            requires_managed_album=self.requires_managed_album,
            width=self._width,
            height=self._height,
            max_image_bytes=self._max_image_bytes,
            supports_animations=self.supports_animations,
            writes_to_flash=self.writes_to_flash,
            respects_manual_screen_switch=self.respects_manual_screen_switch,
        )

    @property
    def last_theme(self) -> int | None:
        """Return the last theme selected by this profile adapter."""
        return self._last_theme

    @last_theme.setter
    def last_theme(self, value: int | None) -> None:
        self._last_theme = value

    @property
    def last_image(self) -> str | None:
        """Return the last image selected by this profile adapter."""
        return self._last_image

    @last_image.setter
    def last_image(self, value: str | None) -> None:
        self._last_image = value

    @property
    def builtin_modes(self) -> dict[str, int]:
        """Return built-in display modes."""
        return self.capabilities.builtin_modes

    async def get_state(self) -> DeviceState:
        """Get current device state."""
        data = await self.transport.get_json("/app.json")
        state = state_from_stock_data(data)
        _LOGGER.debug(
            "Device state: theme=%s, brightness=%s, image=%s",
            state.theme,
            state.brightness,
            state.current_image,
        )
        return state

    async def get_space(self) -> SpaceInfo:
        """Get device storage information."""
        data = await self.transport.get_json("/space.json")
        space = SpaceInfo(
            total=optional_int(data.get("total")) or 0,
            free=optional_int(data.get("free")) or 0,
        )
        _LOGGER.debug(
            "Storage info: total=%d, free=%d (%.1f%% free)",
            space.total,
            space.free,
            (space.free / space.total * 100) if space.total > 0 else 0,
        )
        return space

    async def get_brightness(self) -> int:
        """Get current brightness from device."""
        data = await self.transport.get_json("/brt.json")
        brightness = optional_int(data.get("brt")) or 0
        _LOGGER.debug("Device brightness: %d", brightness)
        return brightness

    async def set_brightness(self, value: int) -> None:
        """Set display brightness."""
        low, high = self.brightness_range
        value = max(low, min(high, value))
        await self.transport.get_checked(f"/set?brt={value}", "brightness update")
        _LOGGER.debug("Set brightness to %d", value)

    async def set_theme(self, theme: int) -> None:
        """Set device theme."""
        await self.transport.get_checked(f"/set?theme={theme}", "theme update")
        self._last_theme = theme
        _LOGGER.debug("Set theme to %d", theme)

    async def set_theme_custom(self) -> None:
        """Set device to custom image mode."""
        if self.custom_image_theme is None:
            raise RuntimeError("Firmware profile has no custom image theme")
        await self.set_theme(self.custom_image_theme)

    async def get_album_settings(self) -> AlbumSettings:
        """Get photo album settings when exposed by stock firmware."""
        data = await self.transport.get_json("/album.json")
        return AlbumSettings(
            interval=optional_int(data.get("i_i")),
            gif_loop=optional_int(data.get("gif_loop")),
            autoplay=optional_int(data.get("autoplay")),
        )

    async def set_album_display(
        self,
        interval: int | None = 1,
        gif_loop: int | None = 1,
        autoplay: int | None = 1,
    ) -> None:
        """Enable album display behavior used for uploaded images."""
        query_parts: list[str] = []
        if interval is not None:
            query_parts.append(f"i_i={max(1, interval)}")
        if gif_loop is not None:
            query_parts.append(f"gif_loop={max(1, gif_loop)}")
        if autoplay is not None:
            query_parts.append(f"autoplay={1 if autoplay else 0}")
        if not query_parts:
            return

        await self.transport.get_checked(
            f"/set?{'&'.join(query_parts)}",
            "album display update",
        )
        _LOGGER.debug(
            "Updated album display interval=%s gif_loop=%s autoplay=%s",
            interval,
            gif_loop,
            autoplay,
        )

    async def get_image_files(self) -> list[DeviceFile]:
        """List files in the stock firmware image album."""
        html = await self.transport.get_text("/filelist?dir=/image/")
        pattern = re.compile(
            r"<a href='(?P<path>[^']+)'>(?P<name>[^<]+)</a></td><td>(?P<size>[^<]+)</td>"
        )
        return [
            DeviceFile(
                name=match.group("name"),
                path=match.group("path"),
                size_kb=optional_int(match.group("size")),
            )
            for match in pattern.finditer(html)
        ]

    async def backup_image_files(self) -> list[DeviceFileBackup]:
        """Download the current stock firmware image album for later restore."""
        return [
            DeviceFileBackup(file=file, data=await self.transport.get_bytes(file.path))
            for file in await self.get_image_files()
        ]

    async def restore_image_files(self, backups: list[DeviceFileBackup]) -> None:
        """Restore a previously backed-up stock firmware image album."""
        await self.clear_images()
        for backup in backups:
            await self.upload(backup.data, backup.file.name)

    async def clear_album_files(self) -> None:
        """Clear stock firmware images, including files clear=image leaves behind."""
        await self.clear_images()
        for file in await self.get_image_files():
            await self.delete_file(file.path)

    async def image_exists(self, filename: str) -> bool:
        """Return whether the stock firmware image album contains filename."""
        return any(file.name == filename for file in await self.get_image_files())

    async def keep_only_image(self, filename: str) -> None:
        """Delete every album file except filename.

        The uploaded file is looked for BEFORE anything is deleted. The
        listing is scraped from an undocumented HTML page and can lag an
        upload, or miss it entirely; deleting first wiped the user's own
        pictures and then raised, so the push failed with the album empty.
        """
        files = await self.get_image_files()
        if not any(file.name == filename for file in files):
            raise RuntimeError(f"Uploaded image {filename} was not found in the album")

        for file in files:
            if file.name != filename:
                await self.delete_file(file.path)

    async def upload(self, image_data: bytes, filename: str) -> None:
        """Upload an image to stock firmware storage."""
        await self._stock_upload(image_data, filename)

    async def _stock_upload(self, image_data: bytes, filename: str) -> None:
        """Upload through the stock /doUpload endpoint.

        Malformed firmware responses to the POST are tolerated by
        ``DeviceTransport.post_file`` itself.
        """
        await self.transport.post_file(
            "/doUpload?dir=/image/",
            "file",
            image_data,
            filename,
            content_type_for_filename(filename),
        )
        _LOGGER.debug("Uploaded %s (%d bytes)", filename, len(image_data))

    async def set_image(self, filename: str, try_menu_navigation: bool = False) -> None:
        """Set the displayed image."""
        await self.set_theme_custom()
        await self.select_image_path(f"/image/{filename}")
        _LOGGER.debug("Set image to %s", filename)

    async def select_image_path(self, image_path: str) -> None:
        """Select an uploaded image path on firmware that supports it."""
        try:
            await self.transport.get_checked(
                f"/set?img={image_path}",
                f"image selection for {image_path}",
            )
        except DeviceRejectedError as err:
            # Some firmwares (e.g. SmallTV-PRO V3.4.82EN) answer FAIL to
            # /set?img= even in custom image mode, where uploading to the
            # same filename already refreshes the display. Keep the update
            # loop alive instead of failing setup (issue #155).
            _LOGGER.log(
                logging.DEBUG if self._image_select_rejected else logging.WARNING,
                "%s; continuing because the upload already replaced the displayed image",
                err,
            )
            self._image_select_rejected = True
        self._last_image = image_path
        _LOGGER.debug("Set image path to %s", image_path)

    async def display_rendered_dashboard(self, request: RenderedDashboardRequest) -> None:
        """Upload and display a rendered dashboard."""
        await self.upload(request.image_data, request.filename)
        await self.set_image(request.filename, try_menu_navigation=request.try_menu_navigation)
        _LOGGER.debug("Upload and display completed for %s", request.filename)

    async def delete_file(self, path: str) -> None:
        """Delete a file from the device."""
        await self.transport.get_checked(f"/delete?file={path}", f"delete {path}")
        _LOGGER.debug("Deleted %s", path)

    async def clear_images(self) -> None:
        """Clear all images from the device."""
        await self.transport.get_checked("/set?clear=image", "clear images")
        _LOGGER.debug("Cleared all images")

    async def navigate_next(self) -> None:
        """Navigate to next page."""
        await self.transport.get_checked("/set?page=1", "navigate next")
        _LOGGER.debug("Navigated to next page")

    async def navigate_previous(self) -> None:
        """Navigate to previous page."""
        await self.transport.get_checked("/set?page=-1", "navigate previous")
        _LOGGER.debug("Navigated to previous page")

    async def navigate_enter(self) -> None:
        """Press enter/exit button."""
        await self.transport.get_checked("/set?enter=-1", "navigate enter")
        _LOGGER.debug("Pressed enter button")

    async def reboot(self) -> None:
        """Reboot the device."""
        await self._send_reboot("/set?reboot=1")

    async def _send_reboot(self, path: str) -> None:
        """Send a reboot request, accepting a device that restarts mid-answer.

        Firmware may restart before it answers (the SD_PRO web UI says so
        outright), so once the request reached the device a dropped, reset
        or silent connection means it was taken. A connection that never
        opened, an HTTP error, or a FAIL body means it was not, and raises.
        A short timeout keeps a silent device from holding the caller.
        """
        try:
            await self.transport.get_checked(path, "reboot", request_timeout=REBOOT_TIMEOUT)
        except aiohttp.ClientError as err:
            if not _reboot_request_reached_device(err):
                raise
            _LOGGER.debug("Device dropped the reboot request's connection: %r", err)
        _LOGGER.debug("Rebooting device")

    async def get_sdpro_photo_settings(self) -> SdProPhotoSettings:
        """Read SD_PRO photo slideshow settings."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO photo settings")

    async def get_sdpro_theme_settings(self) -> SdProThemeSettings:
        """Read SD_PRO theme rotation settings."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO theme settings")

    async def set_sdpro_photo_enabled(self, name: str, enabled: bool) -> None:
        """Enable or disable a SD_PRO photo."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO photo settings")

    async def set_sdpro_photo_interval(self, interval: int) -> None:
        """Set SD_PRO photo interval."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO photo settings")

    async def set_sdpro_theme_enabled(self, theme_id: int, enabled: bool) -> None:
        """Enable or disable a SD_PRO theme."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO theme settings")

    async def set_sdpro_theme_interval(self, interval: int) -> None:
        """Set SD_PRO theme interval."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO theme settings")

    async def delete_sdpro_photo(self, name: str) -> None:
        """Delete a SD_PRO photo."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO photo settings")

    async def prepare_exclusive_photo(self, filename: str) -> None:
        """Make one photo active on firmware that exposes slideshow settings."""
        raise NotImplementedError("Firmware profile does not expose SD_PRO photo settings")


class UnknownStockProfile(FirmwareProfile):
    """Ultra-compatible fallback used before detection."""

    profile_id = MODEL_UNKNOWN
    default_display_name = "SmallTV"
    supports_rendered_dashboard = False
    # Unrecognised firmware: no evidence it serves /set?reboot=1.
    supports_reboot = False


class StockUltraProfile(FirmwareProfile):
    """Adapter for stock SmallTV Ultra firmware."""

    profile_id = MODEL_ULTRA
    default_display_name = "SmallTV Ultra"
    default_builtin_modes = ULTRA_BUILTIN_MODES
    custom_image_theme = 3
    display_mechanism = "direct_image"
    # The stock web UI slider stops at 100, but the backlight keeps getting
    # brighter up to 255 (values above saturate, negatives match 0).
    brightness_range = (0, 255)
    supports_rendered_dashboard = True


class StockProProfile(FirmwareProfile):
    """Adapter for stock SmallTV-PRO firmware."""

    profile_id = MODEL_PRO
    default_display_name = "SmallTV Pro"
    default_builtin_modes = PRO_BUILTIN_MODES
    custom_image_theme = 4
    display_mechanism = "picture_album"
    supports_rendered_dashboard = True
    requires_managed_album = True
    user_warnings = (PRO_PICTURE_WARNING,)
    # Set once the album's Auto display setting has been read (and written if
    # the device had none); see _ensure_album_display.
    _album_display_checked = False

    async def get_state(self) -> DeviceState:
        """Get current Pro state, tolerating missing app state paths."""
        last_404: aiohttp.ClientResponseError | None = None
        for path in ("/.sys/app.json", "/app.json"):
            try:
                data = await self.transport.get_json(path)
            except aiohttp.ClientResponseError as err:
                if err.status == 404:
                    last_404 = err
                    continue
                raise
            else:
                state = state_from_stock_data(data)
                _LOGGER.debug(
                    "Device state: theme=%s, brightness=%s, image=%s",
                    state.theme,
                    state.brightness,
                    state.current_image,
                )
                return state

        if last_404 is not None:
            _LOGGER.debug("Pro firmware has no state path; using last known state")
            return DeviceState(
                theme=self._last_theme,
                brightness=None,
                current_image=self._last_image,
            )

        raise RuntimeError("Device state was not read")

    async def get_brightness(self) -> int:
        """Get Pro brightness from /.sys, undoing the firmware's inversion.

        The Pro settings page fills its 0-100 slider with ``255 - brt``, so
        ``/set?brt=66`` is stored and read back as 189 (issue #172). A reading
        already inside 0-100 is a percentage the device reported directly; the
        new-pro report captured one (brt=85).
        """
        data = await self.transport.get_json("/.sys/brt.json")
        raw = optional_int(data.get("brt")) or 0
        percent = 255 - raw if raw > 100 else raw
        brightness = max(0, min(100, percent))
        _LOGGER.debug("Device brightness: %d (raw: %d)", brightness, raw)
        return brightness

    async def get_album_settings(self) -> AlbumSettings:
        """Get Pro photo album settings."""
        data = await self.transport.get_json("/.sys/album.json")
        return AlbumSettings(
            interval=optional_int(data.get("i_i")),
            gif_loop=optional_int(data.get("gif_loop")),
            autoplay=optional_int(data.get("autoplay")),
        )

    async def upload(self, image_data: bytes, filename: str) -> None:
        """Upload to Pro, tolerating connection errors after a successful write."""
        try:
            await self._stock_upload(image_data, filename)
        except aiohttp.ClientError as err:
            try:
                if await self.image_exists(filename):
                    _LOGGER.debug(
                        "Treating Pro upload connection error as success; %s is present: %s",
                        filename,
                        err,
                    )
                    return
            except Exception as verify_err:
                _LOGGER.debug("Could not verify Pro upload after error: %s", verify_err)
            raise

    async def _ensure_album_display(self) -> None:
        """Give a never-configured Picture album Auto display, once per profile.

        Pro V3.3.x only repaints an overwritten dashboard image while the
        Picture slideshow cycles, so the integration used to send
        ``i_i=1&gif_loop=1&autoplay=1`` on every refresh (issue #8). That
        rewrote the user's own Auto display choice each time and restarted
        the slideshow through their other pictures (issue #158). The setting
        persists in ``/.sys/album.json``: write it only when the device has
        none yet, and never again in this profile's lifetime.
        """
        if self._album_display_checked:
            return
        try:
            album = await self.get_album_settings()
        except aiohttp.ClientResponseError as err:
            if err.status != 404:
                _LOGGER.debug("Could not read Pro album settings, retrying next refresh: %s", err)
                return
            album = None
        except (aiohttp.ClientError, TimeoutError, TypeError, ValueError) as err:
            # Never guess: a failed read leaves the user's setting untouched.
            _LOGGER.debug("Could not read Pro album settings, retrying next refresh: %s", err)
            return

        if album is None or album.autoplay is None:
            await self.set_album_display()
        self._album_display_checked = True

    async def set_image(self, filename: str, try_menu_navigation: bool = False) -> None:
        """Prepare Pro Picture album mode for the uploaded image."""
        await self._ensure_album_display()
        await self.set_theme_custom()
        if try_menu_navigation:
            await self.navigate_enter()
            await asyncio.sleep(0.5)
            await self.navigate_next()
            await asyncio.sleep(0.5)
            await self.navigate_enter()
        self._last_image = f"/image/{filename}"
        _LOGGER.debug("Set Pro album image mode for %s", filename)

    async def display_rendered_dashboard(self, request: RenderedDashboardRequest) -> None:
        """Upload and display a Pro rendered dashboard."""
        await self.upload(request.image_data, request.filename)
        if request.allow_destructive_album_management:
            await self.keep_only_image(request.filename)
        await self.set_image(request.filename, try_menu_navigation=request.try_menu_navigation)
        _LOGGER.debug("Upload and display completed for %s", request.filename)


class SdProProfile(FirmwareProfile):
    """Adapter for SD_PRO community-style firmware."""

    profile_id = MODEL_SD_PRO
    default_display_name = "SD_PRO Community Firmware"
    default_builtin_modes = SD_PRO_BUILTIN_MODES
    custom_image_theme = 2
    display_mechanism = "photo_slideshow"
    brightness_range = (2, 99)
    supports_rendered_dashboard = True
    user_warnings = ("This firmware displays rendered dashboards through the Photo slideshow.",)

    async def get_state(self) -> DeviceState:
        """Get current SD_PRO state from /config."""
        data = await self.transport.get_json("/config")
        return DeviceState(
            theme=optional_int(data.get("theme")),
            brightness=optional_int(data.get("brightness")),
            current_image=None,
        )

    async def get_space(self) -> SpaceInfo:
        """Get SD_PRO photo storage information."""
        photos = await self.get_sdpro_photo_settings()
        return SpaceInfo(total=photos.total, free=max(0, photos.total - photos.used))

    async def get_brightness(self) -> int:
        """Get SD_PRO brightness from /config."""
        data = await self.transport.get_json("/config")
        brightness = optional_int(data.get("brightness"))
        return brightness or 0

    async def set_brightness(self, value: int) -> None:
        """Set SD_PRO brightness."""
        low, high = self.brightness_range
        value = max(low, min(high, value))
        await self.transport.get_checked(
            f"/api/set?key=lcd_brightness&value={value}",
            "brightness update",
        )
        _LOGGER.debug("Set SD_PRO brightness to %d", value)

    async def set_theme(self, theme: int) -> None:
        """Set SD_PRO active theme."""
        await self.transport.get_checked(
            f"/api/set?key=theme&value={theme}",
            "theme update",
        )
        self._last_theme = theme
        _LOGGER.debug("Set SD_PRO theme to %d", theme)

    async def upload(self, image_data: bytes, filename: str) -> None:
        """Upload a photo to the SD_PRO slideshow."""
        await self.transport.post_file(
            "/photo/upload",
            "file",
            image_data,
            filename,
            content_type_for_filename(filename),
        )
        _LOGGER.debug("Uploaded SD_PRO photo %s (%d bytes)", filename, len(image_data))

    async def set_image(self, filename: str, try_menu_navigation: bool = False) -> None:
        """Make one SD_PRO photo and the Photo theme active."""
        await self.prepare_exclusive_photo(filename)
        self._last_image = f"/photo/{filename}"
        _LOGGER.debug("Set SD_PRO photo slideshow mode for %s", filename)

    async def prepare_exclusive_photo(self, filename: str) -> None:
        """Make one SD_PRO photo and the Photo theme active."""
        target_theme = self.custom_image_theme if self.custom_image_theme is not None else 2

        photos = await self.get_sdpro_photo_settings()
        # Enable the target photo before disabling others, and skip no-op toggles.
        for photo in sorted(photos.files, key=lambda p: p.name != filename):
            want = photo.name == filename
            if photo.enabled != want:
                await self.set_sdpro_photo_enabled(photo.name, want)

        themes = await self.get_sdpro_theme_settings()
        # SD_PRO firmware rejects disabling the last enabled theme with HTTP 403,
        # so enable the target theme before disabling any others.
        for theme in sorted(themes.themes, key=lambda t: t.id != target_theme):
            want = theme.id == target_theme
            if theme.enabled != want:
                await self.set_sdpro_theme_enabled(theme.id, want)

        await self.set_sdpro_photo_interval(1)
        await self.set_theme(target_theme)

    async def get_sdpro_photo_settings(self) -> SdProPhotoSettings:
        """Read SD_PRO photo slideshow settings."""
        data = await self.transport.get_json("/photo/list")
        files_data = data.get("files", [])
        files: list[SdProPhoto] = []
        if isinstance(files_data, list):
            for item in files_data:
                if isinstance(item, Mapping):
                    item_data = cast("Mapping[str, object]", item)
                    name = item_data.get("name")
                    if name is not None:
                        files.append(
                            SdProPhoto(
                                name=str(name),
                                size=optional_int(item_data.get("size")) or 0,
                                enabled=bool(item_data.get("enabled")),
                            )
                        )
        return SdProPhotoSettings(
            files=files,
            total=optional_int(data.get("total")) or 0,
            used=optional_int(data.get("used")) or 0,
            interval=optional_int(data.get("interval")),
        )

    async def get_sdpro_theme_settings(self) -> SdProThemeSettings:
        """Read SD_PRO theme rotation settings."""
        data = await self.transport.get_json("/theme/list")
        themes_data = data.get("themes", [])
        themes: list[SdProTheme] = []
        if isinstance(themes_data, list):
            for item in themes_data:
                if isinstance(item, Mapping):
                    item_data = cast("Mapping[str, object]", item)
                    theme_id = optional_int(item_data.get("id"))
                    if theme_id is not None:
                        themes.append(
                            SdProTheme(
                                id=theme_id,
                                name=str(item_data.get("name", theme_id)),
                                enabled=bool(item_data.get("enabled")),
                            )
                        )
        return SdProThemeSettings(
            themes=themes,
            interval=optional_int(data.get("interval")),
        )

    async def set_sdpro_photo_enabled(self, name: str, enabled: bool) -> None:
        """Enable or disable a photo in the SD_PRO slideshow."""
        await self.transport.get_checked(
            f"/photo/toggle?name={quote(name)}&state={1 if enabled else 0}",
            f"photo toggle {name}",
        )

    async def set_sdpro_photo_interval(self, interval: int) -> None:
        """Set SD_PRO photo slideshow interval."""
        await self.transport.get_checked(
            f"/photo/interval?val={max(1, interval)}",
            "photo interval update",
        )

    async def set_sdpro_theme_enabled(self, theme_id: int, enabled: bool) -> None:
        """Enable or disable a theme in the SD_PRO rotation."""
        await self.transport.get_checked(
            f"/theme/toggle?id={theme_id}&state={1 if enabled else 0}",
            f"theme toggle {theme_id}",
        )

    async def set_sdpro_theme_interval(self, interval: int) -> None:
        """Set SD_PRO theme rotation interval."""
        await self.transport.get_checked(
            f"/theme/interval?val={max(0, interval)}",
            "theme interval update",
        )

    async def delete_sdpro_photo(self, name: str) -> None:
        """Delete a photo from the SD_PRO slideshow."""
        await self.transport.get_checked(
            f"/photo/delete?name={quote(name)}",
            f"photo delete {name}",
        )

    async def reboot(self) -> None:
        """Reboot the device via /restart; SD_PRO has no /set?reboot=1."""
        await self._send_reboot("/restart")


WEATHER_CLOCK_LEGACY_PHOTO_SLOTS = ("file1", "file2", "file3", "file4", "file5")


class WeatherClockLegacyProfile(FirmwareProfile):
    """Adapter for the legacy 'Smart Weather Clock' web-form firmware.

    This firmware has no JSON identification or `/set?key=value` control
    console, and its top-level display mode ("theme" here) is a *separate*
    selector (`themeselect`: Classic/Simple/Photo/Dial) from the decorative
    GIF picker (`giflist`) -- confirmed live: setting `giflist` alone does
    nothing visible while the device is outside Photo mode. This profile
    uses the Photo mode + its 5 fixed photo slots (/file1-/file5) as the
    custom-image mechanism, mirroring one image at a time into slot 1 the
    same way StockProProfile/SdProProfile manage a single canonical file.

    Every path below comes from reading `javascript.js` /
    `javascriptphoto.js` directly (see
    docs/devices/smart-weather-clock-legacy/report.md), not a documented
    API. The Photo-mode mechanism has been confirmed against real hardware;
    report issues against that doc's "Things to verify manually" section
    for anything not explicitly noted as verified below.
    """

    profile_id = MODEL_WEATHER_CLOCK_LEGACY
    default_display_name = "GeekMagic Smart Weather Clock (legacy firmware)"
    default_builtin_modes = WEATHER_CLOCK_LEGACY_BUILTIN_MODES
    # themeselect: 0=Classic, 1=Simple, 2=Photo, 3=Dial. Photo is where the
    # device shows the uploaded photo slots -- confirmed live on hardware.
    custom_image_theme = 2
    display_mechanism = "photo_slideshow"
    brightness_range = (2, 99)
    supports_rendered_dashboard = True
    user_warnings = WEATHER_CLOCK_LEGACY_WARNINGS
    # Whether this adapter has pinned the slideshow to slot 1 yet.
    _photo_slots_isolated = False

    async def get_state(self) -> DeviceState:
        """Get current state from the /home?num= field-readback endpoint."""
        theme_text = await self.transport.get_text("/home?num=1")
        brightness_text = await self.transport.get_text("/home?num=8")
        state = DeviceState(
            theme=optional_int(theme_text),
            brightness=optional_int(brightness_text),
            current_image=None,
        )
        # set_image() skips the slot-isolation + Photo-mode round-trips
        # while it believes the device is already in Photo mode. Refresh
        # that belief from the device itself so a reboot or a manual mode
        # change on the web UI is picked up on the next push instead of
        # leaving the integration uploading into an invisible slot.
        if state.theme is not None:
            self._last_theme = state.theme
        _LOGGER.debug(
            "Device state: theme=%s, brightness=%s",
            state.theme,
            state.brightness,
        )
        return state

    async def get_space(self) -> SpaceInfo:
        """Probe the device and return a synthesized storage value.

        This firmware has no storage endpoint, but ``get_space()`` doubles
        as the connectivity check behind ``test_connection()`` (config
        flow, setup, and the coordinator's offline backoff). Returning a
        constant without touching the network would report the device as
        "back online" on every retry and defeat the backoff, so read a
        cheap field first and let its errors propagate.
        """
        await self.transport.get_text("/home?num=1")
        return SpaceInfo(total=0, free=0)

    async def get_brightness(self) -> int:
        """Get current brightness from the /home?num=8 field-readback endpoint."""
        text = await self.transport.get_text("/home?num=8")
        brightness = optional_int(text) or 0
        _LOGGER.debug("Device brightness: %d", brightness)
        return brightness

    async def set_brightness(self, value: int) -> None:
        """Set display brightness via /updateLEDBrightness."""
        low, high = self.brightness_range
        value = max(low, min(high, value))
        await self.transport.get_checked(
            f"/updateLEDBrightness?ledBrightness={value}",
            "brightness update",
        )
        _LOGGER.debug("Set brightness to %d", value)

    async def set_theme(self, theme: int) -> None:
        """Select the top-level display mode via /themeselect?getstate=."""
        await self.transport.get_checked(f"/themeselect?getstate={theme}", "theme update")
        self._last_theme = theme
        _LOGGER.debug("Set theme to %d", theme)

    async def upload(self, image_data: bytes, filename: str) -> None:
        """Upload an image into photo slot 1, matching this firmware's own JS.

        The device's photo-page JS always renames uploads to a fixed
        "fileN.jpg" per slot before posting; this always targets slot 1 as
        the single canonical slot, the same "one managed file" pattern
        StockProProfile and SdProProfile use.
        """
        await self.transport.post_file(
            "/upload",
            "imageFile",
            image_data,
            "file1.jpg",
            content_type_for_filename(filename),
        )
        _LOGGER.debug("Uploaded %d bytes to photo slot 1", len(image_data))

    async def set_image(self, filename: str, try_menu_navigation: bool = False) -> None:
        """Show slot 1 exclusively and switch to Photo mode.

        Confirmed against real hardware: enabling only slot 1 and disabling
        the other four keeps a single-slot "slideshow" pinned on that image,
        and Photo mode is required for any slot to be visible at all.

        The coordinator calls this on every refresh cycle (as often as every
        few seconds), but re-uploading to slot 1 alone refreshes what's
        shown, so the extra round-trips are skipped when they are not
        needed: slot isolation runs once per adapter lifetime (the device
        may already sit in Photo mode with other slots enabled), and the
        mode switch runs whenever the last readback or push says the
        device is not in Photo mode.
        """
        if not self._photo_slots_isolated:
            await self.transport.get_checked("/file1-switch?getstate=1", "enable photo slot 1")
            for slot in WEATHER_CLOCK_LEGACY_PHOTO_SLOTS[1:]:
                await self.transport.get_checked(f"/{slot}-switch?getstate=0", f"disable {slot}")
            self._photo_slots_isolated = True
        if self._last_theme != self.custom_image_theme:
            await self.set_theme_custom()
        # Uploads always land in slot 1 as file1.jpg regardless of the
        # filename the caller asked for; record what the device actually shows.
        self._last_image = "file1.jpg"
        _LOGGER.debug("Set image mode to photo slot 1 for requested %s", filename)

    async def reboot(self) -> None:
        """Reboot the device via /restart.

        Slot isolation runs once per adapter lifetime on the assumption
        that the device keeps it; redo it after a reboot rather than trust
        that the firmware persisted the slot switches.
        """
        self._photo_slots_isolated = False
        await self._send_reboot("/restart")

    async def navigate_next(self) -> None:
        """Not supported: this firmware has no page-navigation API."""
        raise NotImplementedError(
            "This device has no page-navigation API; change pages manually on the device's web UI."
        )

    async def navigate_previous(self) -> None:
        """Not supported: this firmware has no page-navigation API."""
        raise NotImplementedError(
            "This device has no page-navigation API; change pages manually on the device's web UI."
        )

    async def navigate_enter(self) -> None:
        """Not supported: this firmware has no page-navigation API."""
        raise NotImplementedError(
            "This device has no page-navigation API; change pages manually on the device's web UI."
        )

    async def get_album_settings(self) -> AlbumSettings:
        """Not supported: this firmware has no album-settings JSON API."""
        raise NotImplementedError(
            "This device has no album settings API; only the five fixed "
            "photo slots (/file1-/file5), managed one at a time, are "
            "supported."
        )

    async def set_album_display(
        self,
        interval: int | None = 1,
        gif_loop: int | None = 1,
        autoplay: int | None = 1,
    ) -> None:
        """Not supported: this firmware has no album-settings JSON API."""
        raise NotImplementedError(
            "This device has no album settings API; only the five fixed "
            "photo slots (/file1-/file5), managed one at a time, are "
            "supported."
        )

    async def get_image_files(self) -> list[DeviceFile]:
        """Not supported: this firmware has no file-listing API."""
        raise NotImplementedError(
            "This device has no image-listing API; it exposes five fixed "
            "photo slots (/file1-/file5) toggled individually rather than "
            "a named file list."
        )

    async def clear_images(self) -> None:
        """Not supported: this firmware has no bulk-clear API."""
        raise NotImplementedError(
            "This device has no bulk image-clear API; photo slot 1 is "
            "simply overwritten by the next upload."
        )


class SmallTvMaxProfile(FirmwareProfile):
    """Adapter for GeekMagic SmallTV-Max (ESP32-S3, 480x272) HA Frame API.

    Uses the dedicated in-memory JPEG frame endpoint (``POST /api/frame``),
    state/screen endpoints (``GET /api/state``, ``POST /api/screen/switch``),
    HA screen toggle (``GET/POST /api/ha``), and system endpoints
    (``GET /api/system``, ``POST /api/display/brightness``,
    ``POST /api/system/reboot``).
    """

    profile_id = MODEL_MAX
    default_display_name = "SmallTV Max"
    default_builtin_modes = MAX_BUILTIN_MODES
    custom_image_theme = MAX_CUSTOM_THEME
    display_mechanism = "frame_api"
    brightness_range = (0, 100)
    supports_rendered_dashboard = True
    supports_reboot = True
    default_width = MAX_DEFAULT_WIDTH
    default_height = MAX_DEFAULT_HEIGHT
    default_max_image_bytes = MAX_DEFAULT_FRAME_BYTES
    supports_animations = False
    writes_to_flash = False
    respects_manual_screen_switch = True

    def __init__(
        self,
        transport: DeviceTransport,
        *,
        profile_id: str | None = None,
        model_name: str | None = None,
        firmware_version: str | None = None,
        width: int = MAX_DEFAULT_WIDTH,
        height: int = MAX_DEFAULT_HEIGHT,
        max_image_bytes: int = MAX_DEFAULT_FRAME_BYTES,
    ) -> None:
        """Initialize SmallTV-Max profile with detected display geometry."""
        super().__init__(
            transport,
            profile_id=profile_id,
            model_name=model_name,
            firmware_version=firmware_version,
        )
        self._width = width
        self._height = height
        self._max_image_bytes = max_image_bytes

    @staticmethod
    def _error_code(body: dict[str, object] | str) -> str | None:
        if isinstance(body, dict) and isinstance(body.get("error"), str):
            return str(body["error"])
        return None

    async def get_ha_enabled(self) -> bool:
        """Return whether the HA Screen is enabled on the device."""
        data = await self.transport.get_json("/api/ha")
        return bool(data.get("enabled", False))

    async def set_ha_enabled(self, enabled: bool) -> None:
        """Enable or disable the HA Screen on the device."""
        status, body = await self.transport.post_json("/api/ha", {"enabled": enabled})
        if status != 200:
            raise RuntimeError(f"Failed to set HA screen enabled={enabled}: HTTP {status} ({body})")
        _LOGGER.debug("Set SmallTV-Max HA screen enabled=%s", enabled)

    async def get_state(self) -> DeviceState:
        """Get current SmallTV-Max screen and brightness state."""
        data = await self.transport.get_json("/api/state")
        screen = str(data.get("screen", ""))
        # Unknown stock screen names map to -1 (still a non-custom built-in theme)
        # so the coordinator never confuses an unfamiliar stock screen for HA Screen.
        theme = _MAX_SCREEN_TO_THEME.get(screen, -1 if screen else None)
        brightness = optional_int(data.get("brightness"))
        has_frame = bool(data.get("has_frame", False))
        asleep = bool(data["asleep"]) if isinstance(data.get("asleep"), bool) else None
        psram_free = optional_int(data.get("psram_free"))
        receive_ms = data.get("receive_ms")
        decode_ms = data.get("decode_ms")
        commit_ms = data.get("commit_ms")
        frame_total_ms: float | None = None
        if (
            isinstance(receive_ms, (int, float))
            and isinstance(decode_ms, (int, float))
            and isinstance(commit_ms, (int, float))
        ):
            frame_total_ms = round(float(receive_ms) + float(decode_ms) + float(commit_ms), 1)
        state = DeviceState(
            theme=theme,
            brightness=brightness,
            current_image=MAX_SCREEN_FRAME if has_frame else None,
            asleep=asleep,
            psram_free=psram_free,
            frame_total_ms=frame_total_ms,
        )
        _LOGGER.debug(
            "SmallTV-Max state: screen=%s (theme=%s), brightness=%s, asleep=%s, has_frame=%s",
            screen,
            state.theme,
            state.brightness,
            asleep,
            has_frame,
        )
        return state

    async def get_max_config(self) -> MaxDeviceConfig:
        """Read SmallTV-Max startup screen, auto-sleep, OTA auto, and buzzer config."""
        cfg = MaxDeviceConfig(buzzer_presets=dict(MAX_DEFAULT_BUZZER_PRESETS))
        try:
            sys_data = await self.transport.get_json("/api/system")
            if isinstance(sys_data.get("startup_screen"), str):
                cfg.startup_screen = str(sys_data["startup_screen"])
        except Exception as err:
            _LOGGER.debug("Failed to read /api/system startup_screen: %s", err)
        try:
            disp = await self.transport.get_json("/api/display")
            if isinstance(disp.get("auto_sleep"), bool):
                cfg.auto_sleep = bool(disp["auto_sleep"])
        except Exception as err:
            _LOGGER.debug("Failed to read /api/display: %s", err)
        try:
            sys_cfg = await self.transport.get_json("/api/system/config")
            if isinstance(sys_cfg.get("ota_auto"), bool):
                cfg.ota_auto = bool(sys_cfg["ota_auto"])
        except Exception as err:
            _LOGGER.debug("Failed to read /api/system/config: %s", err)
        try:
            buz = await self.transport.get_json("/api/buzzer")
            cfg.buzzer_profile = optional_int(buz.get("profile"))
        except Exception as err:
            _LOGGER.debug("Failed to read /api/buzzer: %s", err)
        try:
            presets = await self.transport.get_json("/api/buzzer/presets")
            raw_list = presets.get("profiles")
            if isinstance(raw_list, list):
                parsed = {
                    str(item["name"]): int(item["id"])
                    for item in raw_list
                    if isinstance(item, dict)
                    and isinstance(item.get("name"), str)
                    and isinstance(item.get("id"), int)
                }
                if parsed:
                    cfg.buzzer_presets = parsed
        except Exception as err:
            _LOGGER.debug("Failed to read /api/buzzer/presets: %s", err)
        return cfg

    async def set_startup_screen(self, screen: str) -> None:
        """Set the boot startup screen on SmallTV-Max."""
        status, body = await self.transport.post_form("/api/system/startup", {"screen": screen})
        if status != 200:
            raise RuntimeError(f"Failed to set startup screen to {screen}: HTTP {status} ({body})")

    async def set_auto_sleep(self, enabled: bool) -> None:
        """Toggle display auto-sleep while preserving existing schedule/brightness."""
        disp = await self.transport.get_json("/api/display")
        payload = {
            "brightness": str(optional_int(disp.get("brightness")) or 80),
            "auto_sleep": "true" if enabled else "false",
            "sleep_start": str(disp.get("sleep_start") or "23:00"),
            "sleep_end": str(disp.get("sleep_end") or "07:00"),
            "sleep_brightness": str(optional_int(disp.get("sleep_brightness")) or 10),
        }
        status, body = await self.transport.post_form("/api/display", payload)
        if status != 200:
            raise RuntimeError(f"Failed to set auto_sleep={enabled}: HTTP {status} ({body})")

    async def set_ota_auto(self, enabled: bool) -> None:
        """Enable or disable automatic remote OTA checks on boot."""
        status, body = await self.transport.post_form(
            "/api/system/config",
            {"ota_auto": "1" if enabled else "0"},
        )
        if status != 200:
            raise RuntimeError(f"Failed to set ota_auto={enabled}: HTTP {status} ({body})")

    async def set_buzzer_profile(self, profile_id: int) -> None:
        """Select and persist a SmallTV-Max buzzer click profile."""
        data = await self.transport.get_json(
            f"/api/buzzer/set?profile={profile_id}&preview=1&persist=1"
        )
        if not data.get("ok"):
            raise RuntimeError(f"Failed to set buzzer profile {profile_id}: {data}")

    async def get_space(self) -> SpaceInfo:
        """Get SmallTV-Max system info (NVS space) and verify reachability."""
        data = await self.transport.get_json("/api/system")
        return SpaceInfo(
            total=optional_int(data.get("nvs_total")) or 0,
            free=optional_int(data.get("nvs_free")) or 0,
        )

    async def get_brightness(self) -> int:
        """Get current display brightness (0-100)."""
        data = await self.transport.get_json("/api/state")
        return optional_int(data.get("brightness")) or 0

    async def set_brightness(self, value: int) -> None:
        """Set display brightness without disturbing other display settings."""
        low, high = self.brightness_range
        value = max(low, min(high, value))
        status, body = await self.transport.post_form(
            "/api/display/brightness",
            {"brightness": str(value), "commit": "1"},
        )
        if status != 200:
            raise RuntimeError(f"Brightness update failed: HTTP {status} ({body})")
        _LOGGER.debug("Set SmallTV-Max brightness to %d", value)

    async def _switch_screen(self, screen: str) -> None:
        """Switch the active screen, auto-enabling HA Screen on 409 and retrying 503 ui_busy."""
        for attempt in range(3):
            status, body = await self.transport.post_form(
                "/api/screen/switch",
                {"screen": screen},
            )
            if status == 200:
                return
            err = self._error_code(body)
            if status == 409 and screen == MAX_SCREEN_FRAME and attempt == 0:
                _LOGGER.info("HA Screen disabled on SmallTV-Max; enabling via /api/ha")
                await self.set_ha_enabled(True)
                await asyncio.sleep(0.2)
                continue
            if status == 503 and err == "ui_busy" and attempt < 2:
                _LOGGER.debug("SmallTV-Max UI busy switching to %s; retrying", screen)
                await asyncio.sleep(0.25)
                continue
            raise RuntimeError(f"Failed to switch screen to {screen}: HTTP {status} ({body})")

    async def set_theme(self, theme: int) -> None:
        """Switch SmallTV-Max to the screen matching theme."""
        screen = _MAX_THEME_TO_SCREEN.get(theme)
        if screen is None:
            raise ValueError(f"Unknown SmallTV-Max theme id: {theme}")
        await self._switch_screen(screen)
        self._last_theme = theme
        _LOGGER.debug("Switched SmallTV-Max screen to %s (theme=%d)", screen, theme)

    async def set_theme_custom(self) -> None:
        """Enable HA Screen (if needed) and switch to it."""
        await self.set_theme(MAX_CUSTOM_THEME)

    async def upload(self, image_data: bytes, filename: str) -> None:
        """Push a 480x272 baseline JPEG frame into SmallTV-Max PSRAM."""
        for attempt in range(3):
            status, body = await self.transport.post_bytes(
                "/api/frame",
                image_data,
                "image/jpeg",
            )
            if status == 200:
                self._last_image = MAX_SCREEN_FRAME
                _LOGGER.debug("Pushed %d-byte frame to SmallTV-Max", len(image_data))
                return
            err = self._error_code(body)
            if status == 409 and attempt == 0:
                _LOGGER.info("HA Screen disabled on SmallTV-Max; enabling via /api/ha")
                await self.set_ha_enabled(True)
                await asyncio.sleep(0.2)
                continue
            if status == 503 and err == "ui_busy" and attempt < 2:
                _LOGGER.debug("SmallTV-Max UI busy on /api/frame; retrying")
                await asyncio.sleep(0.25)
                continue
            raise RuntimeError(f"Frame upload failed: HTTP {status} ({body})")

    async def set_image(self, filename: str, try_menu_navigation: bool = False) -> None:
        """Ensure HA Screen is active (POST /api/frame never switches screens)."""
        await self.set_theme_custom()

    async def display_rendered_dashboard(self, request: RenderedDashboardRequest) -> None:
        """Push a rendered JPEG frame without stealing screen focus.

        By design, ``POST /api/frame`` updates the in-memory HA Screen image
        without switching away from whatever screen the user selected with
        the rotary knob. Explicit screen switches happen via ``set_theme_custom``.
        """
        await self.upload(request.image_data, request.filename)

    async def reboot(self) -> None:
        """Reboot SmallTV-Max via POST /api/system/reboot."""
        try:
            status, body = await self.transport.post_json(
                "/api/system/reboot",
                request_timeout=REBOOT_TIMEOUT,
            )
            if status != 200:
                raise RuntimeError(f"Reboot failed: HTTP {status} ({body})")
        except aiohttp.ClientError as err:
            if not _reboot_request_reached_device(err):
                raise
            _LOGGER.debug("SmallTV-Max dropped the reboot request's connection: %r", err)
        _LOGGER.debug("Rebooting SmallTV-Max")

    async def navigate_next(self) -> None:
        """Not supported: SmallTV-Max uses a physical rotary knob."""
        raise NotImplementedError("SmallTV-Max does not expose a page-navigation API.")

    async def navigate_previous(self) -> None:
        """Not supported: SmallTV-Max uses a physical rotary knob."""
        raise NotImplementedError("SmallTV-Max does not expose a page-navigation API.")

    async def navigate_enter(self) -> None:
        """Not supported: SmallTV-Max uses a physical rotary knob."""
        raise NotImplementedError("SmallTV-Max does not expose a page-navigation API.")

    async def get_album_settings(self) -> AlbumSettings:
        """Not supported: SmallTV-Max renders frames in memory."""
        raise NotImplementedError("SmallTV-Max does not use photo album settings.")

    async def set_album_display(
        self,
        interval: int | None = 1,
        gif_loop: int | None = 1,
        autoplay: int | None = 1,
    ) -> None:
        """Not supported: SmallTV-Max renders frames in memory."""
        raise NotImplementedError("SmallTV-Max does not use photo album settings.")

    async def get_image_files(self) -> list[DeviceFile]:
        """Not supported: SmallTV-Max renders frames in memory."""
        raise NotImplementedError("SmallTV-Max does not store HA frames in an image album.")

    async def clear_images(self) -> None:
        """Not supported: SmallTV-Max renders frames in memory."""
        raise NotImplementedError("SmallTV-Max does not store HA frames in an image album.")


def profile_for_model(
    model: str,
    transport: DeviceTransport,
    *,
    model_name: str | None = None,
    firmware_version: str | None = None,
) -> FirmwareProfile:
    """Create a profile adapter for a model/profile id."""
    if model == MODEL_MAX:
        return SmallTvMaxProfile(
            transport,
            model_name=model_name,
            firmware_version=firmware_version,
        )
    if model == MODEL_PRO:
        return StockProProfile(
            transport,
            model_name=model_name,
            firmware_version=firmware_version,
        )
    if model == MODEL_SD_PRO:
        return SdProProfile(
            transport,
            model_name=model_name,
            firmware_version=firmware_version,
        )
    if model == MODEL_ULTRA:
        return StockUltraProfile(
            transport,
            model_name=model_name,
            firmware_version=firmware_version,
        )
    if model == MODEL_WEATHER_CLOCK_LEGACY:
        return WeatherClockLegacyProfile(
            transport,
            model_name=model_name,
            firmware_version=firmware_version,
        )
    return UnknownStockProfile(
        transport,
        profile_id=MODEL_UNKNOWN,
        model_name=model_name,
        firmware_version=firmware_version,
    )


async def detect_firmware_profile(transport: DeviceTransport) -> FirmwareProfile:  # noqa: PLR0911
    """Detect the firmware profile exposed by a device."""
    timeout = aiohttp.ClientTimeout(total=5)

    try:
        data = await transport.get_json("/v.json", request_timeout=timeout)
        model_name = str(data.get("m", ""))
        firmware_value = data.get("v")
        firmware_version = str(firmware_value) if firmware_value is not None else None
        model_key = model_name.lower()
        if "pro" in model_key:
            return StockProProfile(
                transport,
                model_name=model_name or None,
                firmware_version=firmware_version,
            )
        if "ultra" in model_key:
            return StockUltraProfile(
                transport,
                model_name=model_name or None,
                firmware_version=firmware_version,
            )
    except Exception as err:
        _LOGGER.debug("Identity path /v.json not available: %s", err)

    try:
        await transport.get_json("/.sys/app.json", request_timeout=timeout)
        return StockProProfile(transport, model_name="SmallTV Pro")
    except Exception as err:
        _LOGGER.debug("Pro path /.sys/app.json not available: %s", err)

    try:
        await transport.get_json("/app.json", request_timeout=timeout)
        return StockUltraProfile(transport, model_name="SmallTV Ultra")
    except Exception as err:
        _LOGGER.debug("Ultra path /app.json not available: %s", err)

    try:
        data = await transport.get_json("/theme/list", request_timeout=timeout)
        if isinstance(data.get("themes"), list):
            return SdProProfile(transport, model_name="SD_PRO Community Firmware")
    except Exception as err:
        _LOGGER.debug("SD_PRO path /theme/list not available: %s", err)

    try:
        data = await transport.get_json("/api/system", request_timeout=timeout)
        model_name = str(data.get("model", ""))
        fw_value = data.get("fw_version")
        firmware_version = str(fw_value) if fw_value is not None else None
        model_key = model_name.lower()
        if data.get("api_version") is not None or ("smalltv" in model_key and "max" in model_key):
            width = optional_int(data.get("width")) or MAX_DEFAULT_WIDTH
            height = optional_int(data.get("height")) or MAX_DEFAULT_HEIGHT
            max_bytes = optional_int(data.get("frame_max_bytes")) or MAX_DEFAULT_FRAME_BYTES
            return SmallTvMaxProfile(
                transport,
                model_name=model_name or "SmallTV Max",
                firmware_version=firmware_version,
                width=width,
                height=height,
                max_image_bytes=max_bytes,
            )
    except Exception as err:
        _LOGGER.debug("SmallTV-Max path /api/system not available: %s", err)

    try:
        html = await transport.get_text("/", request_timeout=timeout)
        # No JSON identification exists on this firmware; fingerprint the
        # root page against two independently-quoted markers unique to it
        # (see docs/devices/smart-weather-clock-legacy/report.md).
        if 'id="giflist"' in html and "action='/connect'" in html:
            return WeatherClockLegacyProfile(
                transport,
                model_name="GeekMagic Smart Weather Clock (legacy firmware)",
            )
    except Exception as err:
        _LOGGER.debug("Weather Clock legacy fingerprint not found at /: %s", err)

    _LOGGER.warning("Could not detect device model for %s", transport.host)
    return UnknownStockProfile(transport)
