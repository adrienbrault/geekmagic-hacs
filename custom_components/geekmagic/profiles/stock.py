"""Stock GeekMagic HTTP firmware profile adapters (Ultra, Pro, Unknown)."""

from __future__ import annotations

import asyncio
import logging
import re
from urllib.parse import quote

import aiohttp

from ..const import MODEL_PRO, MODEL_ULTRA, MODEL_UNKNOWN
from ..models import (
    AlbumSettings,
    DeviceFile,
    DeviceFileBackup,
    DeviceState,
    RenderedDashboardRequest,
    SpaceInfo,
)
from ..transport import DeviceRejectedError, DeviceTransport
from .base import FirmwareProfile, content_type_for_filename, optional_int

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

PRO_PICTURE_WARNING = (
    "SmallTV Pro Picture mode is a slideshow. Manually select the Picture app "
    "on the device; the integration will not press menu buttons automatically."
)


def state_from_stock_data(data: dict[str, object]) -> DeviceState:
    """Build DeviceState from a stock firmware state payload."""
    return DeviceState(
        theme=optional_int(data.get("theme")),
        brightness=optional_int(data.get("brt")),
        current_image=str(data["img"]) if data.get("img") else None,
    )


class StockFirmwareProfile(FirmwareProfile):
    """Shared HTTP adapter for stock GeekMagic firmwares (/app.json, /set, /doUpload)."""

    default_builtin_modes = ULTRA_BUILTIN_MODES
    custom_image_theme: int | None = 3

    def __init__(
        self,
        transport: DeviceTransport,
        *,
        profile_id: str | None = None,
        model_name: str | None = None,
        firmware_version: str | None = None,
    ) -> None:
        """Initialize the stock firmware profile adapter."""
        super().__init__(
            transport,
            profile_id=profile_id,
            model_name=model_name,
            firmware_version=firmware_version,
        )
        self._image_select_rejected = False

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

    async def keep_only_image(self, filename: str, keep_prefix: str | None = None) -> None:
        """Delete every album file except filename (and those named ``keep_prefix``...).

        The uploaded file is looked for BEFORE anything is deleted. The
        listing is scraped from an undocumented HTML page and can lag an
        upload, or miss it entirely; deleting first wiped the user's own
        pictures and then raised, so the push failed with the album empty.
        """
        files = await self.get_image_files()
        if not any(file.name == filename for file in files):
            raise RuntimeError(f"Uploaded image {filename} was not found in the album")

        for file in files:
            if file.name != filename and not (keep_prefix and file.name.startswith(keep_prefix)):
                await self.delete_file(file.path)

    async def select_album_image(self, filename: str) -> None:
        """Show one album picture, loaded again, and stop the slideshow.

        What "Set cover image" on the Pro's web page sends. The path comes
        from the listing, which spells it the firmware's way (``/image//x.jpg``).
        """
        for file in await self.get_image_files():
            if file.name == filename:
                await self.transport.get_checked(
                    f"/set?album_path={quote(file.path)}&album_autoplay=0",
                    "album picture selection",
                )
                return
        raise RuntimeError(f"{filename} was not found in the album")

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


class UnknownStockProfile(StockFirmwareProfile):
    """Ultra-compatible fallback used before detection."""

    profile_id = MODEL_UNKNOWN
    default_display_name = "SmallTV"
    supports_rendered_dashboard = False
    # Unrecognised firmware: no evidence it serves /set?reboot=1.
    supports_reboot = False


class StockUltraProfile(StockFirmwareProfile):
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


class StockProProfile(StockFirmwareProfile):
    """Adapter for stock SmallTV-PRO firmware."""

    profile_id = MODEL_PRO
    default_display_name = "SmallTV Pro"
    default_builtin_modes = PRO_BUILTIN_MODES
    custom_image_theme = 4
    display_mechanism = "picture_album"
    supports_rendered_dashboard = True
    requires_managed_album = True
    supports_send_all_views = True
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
            await self.keep_only_image(request.filename, request.keep_prefix)
        await self.set_image(request.filename, try_menu_navigation=request.try_menu_navigation)
        _LOGGER.debug("Upload and display completed for %s", request.filename)
