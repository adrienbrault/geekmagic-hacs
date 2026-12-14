"""Fetch the pictures widgets draw (album art, image entities).

Shared by the coordinator (the image uploaded to the device) and the
panel's websocket preview, so both resolve a player's ``entity_picture``
(and read an ``image`` entity) through the exact same rules and can't
drift apart.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from aiohttp import ClientResponse, ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.network import get_url

from .image_decode import MAX_SOURCE_BYTES

if TYPE_CHECKING:
    from homeassistant.components.media_player import MediaPlayerEntity
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

# Read size for the capped media-art download (as image_source.async_download).
_CHUNK_BYTES = 64 * 1024

# Path of HA's media-player image proxy (``MediaPlayerImageView``); the
# ``entity_picture`` of a player whose art isn't remotely accessible.
MEDIA_PROXY_PREFIX = "/api/media_player_proxy/"
# Upper bound, in seconds, for one picture fetch (in-process or over HTTP).
IMAGE_FETCH_TIMEOUT = 10


class PictureFetchError(Exception):
    """A picture could not be fetched.

    ``url`` is what was tried — the picture itself for an in-process
    read, the full URL for an HTTP fetch — and ``reason`` says why.
    """

    def __init__(self, url: str, reason: str) -> None:
        """Initialize with the URL that was tried and the failure reason."""
        super().__init__(reason)
        self.url = url
        self.reason = reason


def media_proxy_player(hass: HomeAssistant, picture: str) -> MediaPlayerEntity | None:
    """Return the player behind a ``/api/media_player_proxy/<id>`` picture.

    The player is taken from the path, not from the widget's entity: a
    wrapper (universal / group player) republishes its child's proxy
    path, and only the child can serve that art. Returns None for any
    other picture (browse-media proxy paths included), or when the
    media_player component or the entity isn't loaded — callers then
    fall back to fetching the picture over HTTP.
    """
    # Lazy, like the camera fetch: media_player loads only when used.
    from homeassistant.components.media_player import DATA_COMPONENT  # noqa: PLC0415

    path = urlsplit(picture).path
    if not path.startswith(MEDIA_PROXY_PREFIX):
        return None
    player_id = path.removeprefix(MEDIA_PROXY_PREFIX)
    if not player_id or "/" in player_id:
        return None
    if (component := hass.data.get(DATA_COMPONENT)) is None:
        return None
    return component.get_entity(player_id)


async def async_read_player_art(player: MediaPlayerEntity) -> bytes | None:
    """Read a player's current art the way HA's media-player proxy does."""
    async with asyncio.timeout(IMAGE_FETCH_TIMEOUT):
        image_data, _content_type = await player.async_get_media_image()
    return image_data


async def async_read_image_entity(hass: HomeAssistant, entity_id: str) -> bytes:
    """Read an ``image`` entity's current picture in-process.

    This is what HA's ``/api/image_proxy`` view does (the entity's own
    ``async_image()``), so no base URL is needed (issue #98). The image
    component's public ``async_get_image`` helper would be the obvious
    call, but HA 2025.1 (still supported and tested) doesn't have it;
    the component's ``DATA_COMPONENT`` key exists on every core from
    2024.10 on, and the helper itself is just this lookup.

    Raises ``PictureFetchError`` when the entity isn't loaded, fails or
    has no picture.
    """
    # Lazy, like the camera fetch: the image component loads only when used.
    from homeassistant.components.image.const import (  # noqa: PLC0415
        DATA_COMPONENT as IMAGE_COMPONENT,
    )

    component = hass.data.get(IMAGE_COMPONENT)
    if component is None or (entity := component.get_entity(entity_id)) is None:
        raise PictureFetchError(entity_id, "image entity not loaded")
    try:
        async with asyncio.timeout(IMAGE_FETCH_TIMEOUT):
            image_data = await entity.async_image()
    except Exception as e:
        raise PictureFetchError(entity_id, str(e) or type(e).__name__) from e
    if not image_data:
        raise PictureFetchError(entity_id, "image entity returned no picture")
    return image_data


async def async_fetch_media_art(hass: HomeAssistant, picture: str) -> bytes:
    """Fetch the album art a media player publishes as ``entity_picture``.

    - HA's own media-player proxy path is read in-process from the player
      entity, exactly as the proxy view does. Going over HTTP instead
      needs a base URL HA can reach itself on, which ``get_url()`` cannot
      always provide (issue #98).
    - Absolute ``http(s)://`` pictures (Music Assistant, certain
      Spotify/Sonos configs) are fetched directly.
    - Other internal paths are joined with HA's base URL and fetched.

    Raises ``NoURLAvailableError`` when an internal path has no base URL
    to join, and ``PictureFetchError`` for every other failure.
    """
    if (player := media_proxy_player(hass, picture)) is not None:
        try:
            image_data = await async_read_player_art(player)
        except Exception as e:
            raise PictureFetchError(picture, str(e) or type(e).__name__) from e
        if not image_data:
            raise PictureFetchError(picture, "player returned no image")
        _LOGGER.debug(
            "Read album art in-process from %s: %d bytes", player.entity_id, len(image_data)
        )
        return image_data

    if picture.startswith(("http://", "https://")):
        image_url = picture
    elif picture.startswith("/"):
        image_url = f"{get_url(hass).rstrip('/')}/{picture.lstrip('/')}"
    else:
        raise PictureFetchError(picture, f"unsupported entity_picture scheme: {picture[:40]!r}")

    image_data: bytes | None = None
    status = 0
    try:
        # HA's managed session, so media proxy requests carry the right
        # auth/cookies and SSL handling.
        session = async_get_clientsession(hass)
        async with session.get(
            image_url, timeout=ClientTimeout(total=IMAGE_FETCH_TIMEOUT)
        ) as response:
            status = response.status
            if status == 200:
                image_data = await _read_capped(response, image_url)
    except Exception as e:
        raise PictureFetchError(image_url, str(e) or type(e).__name__) from e
    if status != 200:
        raise PictureFetchError(image_url, f"HTTP {status}")
    if image_data is None:
        raise PictureFetchError(image_url, f"larger than {MAX_SOURCE_BYTES} bytes")
    return image_data


async def _read_capped(response: ClientResponse, image_url: str) -> bytes:
    """A response body under ``MAX_SOURCE_BYTES``.

    Streamed, not ``response.read()``: an art URL's body is buffered whole
    otherwise, whatever its Content-Length advertises. The same cap
    ``image_source.async_download`` enforces, for the same reason.
    """
    data = bytearray()
    async for chunk in response.content.iter_chunked(_CHUNK_BYTES):
        data += chunk
        if len(data) > MAX_SOURCE_BYTES:
            raise PictureFetchError(image_url, f"larger than {MAX_SOURCE_BYTES} bytes")
    return bytes(data)
