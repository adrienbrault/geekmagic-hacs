"""Base firmware profile adapter and shared helpers."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, ClassVar, cast

import aiohttp

from ..const import MODEL_UNKNOWN
from ..models import (
    DeviceState,
    FirmwareCapabilities,
    RenderedDashboardRequest,
    SpaceInfo,
)
from ..transport import DeviceTransport

_LOGGER = logging.getLogger(__name__)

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


class FirmwareProfile(ABC):
    """Base adapter for a GeekMagic firmware profile."""

    profile_id = MODEL_UNKNOWN
    default_display_name = "SmallTV"
    default_builtin_modes: ClassVar[dict[str, int]] = {}
    custom_image_theme: int | None = None
    display_mechanism = "direct_image"
    brightness_range = (0, 100)
    user_warnings: tuple[str, ...] = ()
    supports_rendered_dashboard = False
    supports_reboot = True
    requires_managed_album = False
    supports_send_all_views = False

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
        self._last_theme: int | None = None
        self._last_image: str | None = None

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
            supports_send_all_views=self.supports_send_all_views,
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

    @abstractmethod
    async def get_state(self) -> DeviceState:
        """Get current device state."""

    @abstractmethod
    async def get_space(self) -> SpaceInfo:
        """Get device storage information."""

    @abstractmethod
    async def get_brightness(self) -> int:
        """Get current brightness from device."""

    @abstractmethod
    async def set_brightness(self, value: int) -> None:
        """Set display brightness."""

    @abstractmethod
    async def set_theme(self, theme: int) -> None:
        """Set device theme."""

    async def set_theme_custom(self) -> None:
        """Set device to custom image mode."""
        if self.custom_image_theme is None:
            raise RuntimeError("Firmware profile has no custom image theme")
        await self.set_theme(self.custom_image_theme)

    @abstractmethod
    async def upload(self, image_data: bytes, filename: str) -> None:
        """Upload an image to device storage."""

    @abstractmethod
    async def set_image(self, filename: str, try_menu_navigation: bool = False) -> None:
        """Set the displayed image."""

    async def display_rendered_dashboard(self, request: RenderedDashboardRequest) -> None:
        """Upload and display a rendered dashboard."""
        await self.upload(request.image_data, request.filename)
        await self.set_image(request.filename, try_menu_navigation=request.try_menu_navigation)
        _LOGGER.debug("Upload and display completed for %s", request.filename)

    @abstractmethod
    async def reboot(self) -> None:
        """Reboot the device."""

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
