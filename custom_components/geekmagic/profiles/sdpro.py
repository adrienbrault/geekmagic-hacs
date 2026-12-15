"""SD_PRO community firmware profile adapter."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import cast
from urllib.parse import quote

from ..const import MODEL_SD_PRO
from ..models import (
    DeviceState,
    SdProPhoto,
    SdProPhotoSettings,
    SdProTheme,
    SdProThemeSettings,
    SpaceInfo,
)
from .base import FirmwareProfile, content_type_for_filename, optional_int

_LOGGER = logging.getLogger(__name__)

SD_PRO_BUILTIN_MODES: dict[str, int] = {
    "Classic": 0,
    "Weather": 1,
    "Photo": 2,
    "Dial": 3,
    "Simple": 4,
    "Weather Forecast": 5,
    "Flip Clock": 6,
}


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
        # "Exclusive" only means anything when the target is on the card:
        # with it missing from the listing, every photo would be disabled
        # and the screen left blank. Same for the theme below.
        if any(photo.name == filename for photo in photos.files):
            # Enable the target photo before disabling others, and skip no-op toggles.
            for photo in sorted(photos.files, key=lambda p: p.name != filename):
                want = photo.name == filename
                if photo.enabled != want:
                    await self.set_sdpro_photo_enabled(photo.name, want)

        themes = await self.get_sdpro_theme_settings()
        if any(theme.id == target_theme for theme in themes.themes):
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
