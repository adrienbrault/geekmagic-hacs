"""The view actions: which views a display cycles through, and what it shows.

- ``geekmagic.add_view_to_rotation`` / ``geekmagic.remove_view_from_rotation``
  change a display's views (any view in the store can be added).
- ``geekmagic.set_view_cycling`` skips assigned views from View Cycling, or
  includes them again, without removing them.
- ``geekmagic.show_view`` shows one of a display's views now, optionally
  for a while.

Each names a view the way a person does, by its name (case and surrounding
spaces ignored) or its id (issue #160), and resolves every target before
changing anything: a typo fails the call, not half of it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import CONF_SKIPPED_VIEWS, DOMAIN
from .coordinator import CONF_ASSIGNED_VIEWS, GeekMagicCoordinator

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant, ServiceCall

    from .store import GeekMagicStore

SERVICE_ADD_VIEW_TO_ROTATION = "add_view_to_rotation"
SERVICE_REMOVE_VIEW_FROM_ROTATION = "remove_view_from_rotation"
SERVICE_SHOW_VIEW = "show_view"
SERVICE_SET_VIEW_CYCLING = "set_view_cycling"

_DEVICES = vol.All(cv.ensure_list, [cv.string])

ROTATION_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): _DEVICES,
        vol.Required("view"): cv.string,
    }
)

SHOW_VIEW_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): _DEVICES,
        vol.Required("view"): cv.string,
        vol.Optional("duration"): cv.positive_time_period,
    }
)

SET_VIEW_CYCLING_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): _DEVICES,
        vol.Required("view"): vol.All(cv.ensure_list, [cv.string]),
        vol.Required("cycle"): cv.boolean,
    }
)


def with_skipped_views(options: Mapping[str, Any], skipped: Iterable[str]) -> dict[str, Any]:
    """``options`` with ``skipped`` as its skipped views.

    Kept to assigned views, in assigned order: a view removed from the
    display must not come back skipped when it is assigned again.
    """
    keep = set(skipped)
    assigned = options.get(CONF_ASSIGNED_VIEWS, [])
    return {**options, CONF_SKIPPED_VIEWS: [v for v in assigned if v in keep]}


def with_assigned_views(options: Mapping[str, Any], assigned: Iterable[str]) -> dict[str, Any]:
    """``options`` with ``assigned`` as its views; skipped views it dropped go too."""
    return with_skipped_views(
        {**options, CONF_ASSIGNED_VIEWS: list(assigned)}, options.get(CONF_SKIPPED_VIEWS, [])
    )


def set_views_cycling(
    hass: HomeAssistant, entry: ConfigEntry, view_ids: Iterable[str], cycle: bool
) -> None:
    """Include views in (``cycle``) or skip them from a display's View Cycling.

    An entry option, like the assignment itself: it persists, and applies
    to a display that isn't loaded once it is.
    """
    current = set(entry.options.get(CONF_SKIPPED_VIEWS, []))
    skipped = current - set(view_ids) if cycle else current | set(view_ids)
    options = with_skipped_views(entry.options, skipped)
    if options.get(CONF_SKIPPED_VIEWS) != entry.options.get(CONF_SKIPPED_VIEWS, []):
        hass.config_entries.async_update_entry(entry, options=options)


def _entries(hass: HomeAssistant, device_ids: list[str]) -> list[ConfigEntry]:
    """The GeekMagic config entry of each device (once each), or a validation error."""
    registry = dr.async_get(hass)
    entries: dict[str, ConfigEntry] = {}
    for device_id in device_ids:
        device = registry.async_get(device_id)
        if device is None:
            raise ServiceValidationError(f"Device {device_id} was not found")
        entry = next(
            (
                found
                for entry_id in device.config_entries
                if (found := hass.config_entries.async_get_entry(entry_id))
                and found.domain == DOMAIN
            ),
            None,
        )
        if entry is None:
            raise ServiceValidationError(f"Device {device_id} is not a GeekMagic display")
        entries.setdefault(entry.entry_id, entry)
    return list(entries.values())


def _store(hass: HomeAssistant) -> GeekMagicStore:
    store = hass.data.get(DOMAIN, {}).get("store")
    if store is None:
        raise ServiceValidationError("GeekMagic is not set up")
    return store


def _named(store: GeekMagicStore, view_ids: Iterable[str], ref: str) -> list[str]:
    """The ids among ``view_ids`` of the views named ``ref`` (case and spaces ignored)."""
    wanted = ref.strip().casefold()
    return [
        view_id
        for view_id in view_ids
        if (view := store.get_view(view_id))
        and str(view.get("name", "")).strip().casefold() == wanted
    ]


def _resolve_any_view(hass: HomeAssistant, ref: str) -> str:
    """The id of the view ``ref`` names (id or name) among all views."""
    store = _store(hass)
    if store.get_view(ref):
        return ref
    matches = _named(store, store.views, ref)
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise ServiceValidationError(
            f'View name "{ref}" is ambiguous ({len(matches)} views have it): use the view id'
        )
    raise ServiceValidationError(f'View "{ref}" was not found')


def _resolve_view(hass: HomeAssistant, entry: ConfigEntry, ref: str) -> str:
    """The id of the view ``ref`` names (id or name) among the display's own."""
    assigned: list[str] = entry.options.get(CONF_ASSIGNED_VIEWS, [])
    if ref in assigned:
        return ref
    matches = _named(_store(hass), assigned, ref)
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise ServiceValidationError(
            f'{entry.title} has {len(matches)} views named "{ref}": rename one of them'
        )
    raise ServiceValidationError(f'{entry.title} has no view named "{ref}"')


def _coordinator(hass: HomeAssistant, entry: ConfigEntry) -> GeekMagicCoordinator:
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if not isinstance(coordinator, GeekMagicCoordinator):
        raise ServiceValidationError(f"{entry.title} is not loaded")
    return coordinator


def _set_assigned(hass: HomeAssistant, entry: ConfigEntry, assigned: list[str]) -> None:
    """Save a display's views, unless they are what it already has."""
    if assigned != entry.options.get(CONF_ASSIGNED_VIEWS, []):
        # The options listener applies it to a loaded display; one that
        # isn't loaded picks it up once its setup succeeds
        hass.config_entries.async_update_entry(
            entry, options=with_assigned_views(entry.options, assigned)
        )


def async_register_services(hass: HomeAssistant) -> None:
    """Register the view actions (once per Home Assistant)."""

    async def add_view_to_rotation(call: ServiceCall) -> None:
        view_id = _resolve_any_view(hass, call.data["view"])
        for entry in _entries(hass, call.data["device_id"]):
            assigned = list(entry.options.get(CONF_ASSIGNED_VIEWS, []))
            if view_id not in assigned:
                _set_assigned(hass, entry, [*assigned, view_id])

    async def remove_view_from_rotation(call: ServiceCall) -> None:
        ref = call.data["view"]
        entries = _entries(hass, call.data["device_id"])
        # An id a display still has is removed even once its view is deleted
        view_id = (
            ref
            if any(ref in entry.options.get(CONF_ASSIGNED_VIEWS, []) for entry in entries)
            else _resolve_any_view(hass, ref)
        )
        for entry in entries:
            assigned = entry.options.get(CONF_ASSIGNED_VIEWS, [])
            _set_assigned(hass, entry, [v for v in assigned if v != view_id])

    async def show_view(call: ServiceCall) -> None:
        targets = [
            (_coordinator(hass, entry), _resolve_view(hass, entry, call.data["view"]))
            for entry in _entries(hass, call.data["device_id"])
        ]
        duration = call.data.get("duration")
        seconds = duration.total_seconds() if duration else None
        for coordinator, view_id in targets:
            try:
                await coordinator.async_show_view_for(view_id, seconds)
            except ValueError as err:  # the view store no longer has it
                raise ServiceValidationError(str(err)) from err

    async def set_view_cycling(call: ServiceCall) -> None:
        targets = [
            (entry, [_resolve_view(hass, entry, ref) for ref in call.data["view"]])
            for entry in _entries(hass, call.data["device_id"])
        ]
        for entry, view_ids in targets:
            set_views_cycling(hass, entry, view_ids, call.data["cycle"])

    for name, handler, schema in (
        (SERVICE_ADD_VIEW_TO_ROTATION, add_view_to_rotation, ROTATION_SCHEMA),
        (SERVICE_REMOVE_VIEW_FROM_ROTATION, remove_view_from_rotation, ROTATION_SCHEMA),
        (SERVICE_SHOW_VIEW, show_view, SHOW_VIEW_SCHEMA),
        (SERVICE_SET_VIEW_CYCLING, set_view_cycling, SET_VIEW_CYCLING_SCHEMA),
    ):
        hass.services.async_register(DOMAIN, name, handler, schema=schema)
