"""Firmware profile adapters for GeekMagic devices."""

from __future__ import annotations

import logging

import aiohttp

from ..const import (
    MODEL_PRO,
    MODEL_SD_PRO,
    MODEL_ULTRA,
    MODEL_UNKNOWN,
    MODEL_WEATHER_CLOCK_LEGACY,
)
from ..transport import DeviceTransport
from .base import (
    REBOOT_TIMEOUT,
    FirmwareProfile,
    content_type_for_filename,
    optional_int,
)
from .legacy import (
    WEATHER_CLOCK_LEGACY_BUILTIN_MODES,
    WEATHER_CLOCK_LEGACY_PHOTO_SLOTS,
    WEATHER_CLOCK_LEGACY_WARNINGS,
    WeatherClockLegacyProfile,
)
from .sdpro import SD_PRO_BUILTIN_MODES, SdProProfile
from .stock import (
    PRO_BUILTIN_MODES,
    PRO_PICTURE_WARNING,
    ULTRA_BUILTIN_MODES,
    StockFirmwareProfile,
    StockProProfile,
    StockUltraProfile,
    UnknownStockProfile,
    state_from_stock_data,
)

_LOGGER = logging.getLogger(__name__)


def profile_for_model(
    model: str,
    transport: DeviceTransport,
    *,
    model_name: str | None = None,
    firmware_version: str | None = None,
) -> FirmwareProfile:
    """Create a profile adapter for a model/profile id."""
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


__all__ = [
    "PRO_BUILTIN_MODES",
    "PRO_PICTURE_WARNING",
    "REBOOT_TIMEOUT",
    "SD_PRO_BUILTIN_MODES",
    "ULTRA_BUILTIN_MODES",
    "WEATHER_CLOCK_LEGACY_BUILTIN_MODES",
    "WEATHER_CLOCK_LEGACY_PHOTO_SLOTS",
    "WEATHER_CLOCK_LEGACY_WARNINGS",
    "FirmwareProfile",
    "SdProProfile",
    "StockFirmwareProfile",
    "StockProProfile",
    "StockUltraProfile",
    "UnknownStockProfile",
    "WeatherClockLegacyProfile",
    "content_type_for_filename",
    "detect_firmware_profile",
    "optional_int",
    "profile_for_model",
    "state_from_stock_data",
]
