"""Legacy Smart Weather Clock firmware profile adapter."""

from __future__ import annotations

import logging

from ..const import MODEL_WEATHER_CLOCK_LEGACY
from ..models import DeviceState, SpaceInfo
from .base import FirmwareProfile, content_type_for_filename, optional_int

_LOGGER = logging.getLogger(__name__)

# themeselect values, excluding Photo (2) which is the custom-image slot.
WEATHER_CLOCK_LEGACY_BUILTIN_MODES: dict[str, int] = {
    "Classic": 0,
    "Simple": 1,
    "Dial": 3,
}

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
