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

import logging
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import CONF_SKIPPED_VIEWS, CONF_VIEW_OVERRIDES, DOMAIN
from .coordinator import CONF_ASSIGNED_VIEWS
from .runtime import get_coordinator, get_store

if TYPE_CHECKING:
    from collections.abc import Iterable

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant, ServiceCall

    from .coordinator import GeekMagicCoordinator
    from .store import GeekMagicStore

_LOGGER = logging.getLogger(__name__)

SERVICE_NOTIFY = "notify"
SERVICE_ADD_VIEW_TO_ROTATION = "add_view_to_rotation"
SERVICE_REMOVE_VIEW_FROM_ROTATION = "remove_view_from_rotation"
SERVICE_SHOW_VIEW = "show_view"
SERVICE_SET_VIEW_CYCLING = "set_view_cycling"

_DEVICES = vol.All(cv.ensure_list, [cv.string])

NOTIFY_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): _DEVICES,
        vol.Optional("title"): cv.string,
        vol.Optional("message"): cv.string,
        vol.Optional("icon"): cv.string,
        vol.Optional("image"): cv.string,
        vol.Optional("image_url"): cv.string,
        vol.Optional("color"): cv.string,
        vol.Optional("duration"): vol.All(vol.Coerce(float), vol.Range(min=0, min_included=False)),
        vol.Optional("theme"): cv.string,
    }
)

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


def normalize_view_overrides(
    overrides: Mapping[str, Any] | None,
) -> dict[str, dict[str, dict[str, str]]]:
    """Normalize per-display view overrides, dropping empty slots and views.

    Shape: ``{view_id: {"0": {"entity_id": "...", "label": "..."}}}``.
    """
    if not isinstance(overrides, Mapping):
        return {}
    cleaned: dict[str, dict[str, dict[str, str]]] = {}
    for view_id, slots in overrides.items():
        if not isinstance(view_id, str) or not isinstance(slots, Mapping):
            continue
        cleaned_slots = normalize_slot_overrides(slots)
        if cleaned_slots:
            cleaned[view_id] = cleaned_slots
    return cleaned


def normalize_slot_overrides(
    slots: Mapping[Any, Any] | None,
) -> dict[str, dict[str, str]]:
    """Normalize one view's slot override map (``slot -> {entity_id, label}``)."""
    if not isinstance(slots, Mapping):
        return {}
    cleaned_slots: dict[str, dict[str, str]] = {}
    for slot_key, raw in slots.items():
        if not isinstance(raw, Mapping):
            continue
        try:
            slot_str = str(int(slot_key))
        except (TypeError, ValueError):
            continue
        if int(slot_str) < 0:
            continue
        entry: dict[str, str] = {}
        entity_id = raw.get("entity_id")
        if isinstance(entity_id, str) and entity_id.strip():
            entry["entity_id"] = entity_id.strip()
        label = raw.get("label")
        if isinstance(label, str) and label.strip():
            entry["label"] = label.strip()
        if entry:
            cleaned_slots[slot_str] = entry
    return cleaned_slots


def with_view_overrides(
    options: Mapping[str, Any], overrides: Mapping[str, Any] | None
) -> dict[str, Any]:
    """``options`` with ``overrides`` pruned to assigned views."""
    assigned = set(options.get(CONF_ASSIGNED_VIEWS, []))
    cleaned = {
        view_id: slots
        for view_id, slots in normalize_view_overrides(overrides).items()
        if view_id in assigned
    }
    if cleaned:
        return {**options, CONF_VIEW_OVERRIDES: cleaned}
    result = dict(options)
    result.pop(CONF_VIEW_OVERRIDES, None)
    return result


def with_assigned_views(options: Mapping[str, Any], assigned: Iterable[str]) -> dict[str, Any]:
    """``options`` with ``assigned`` as its views; skipped views and overrides it dropped go too."""
    deduped = list(dict.fromkeys(assigned))
    updated = with_skipped_views(
        {**options, CONF_ASSIGNED_VIEWS: deduped}, options.get(CONF_SKIPPED_VIEWS, [])
    )
    return with_view_overrides(updated, options.get(CONF_VIEW_OVERRIDES))


def set_view_overrides(
    hass: HomeAssistant,
    entry: ConfigEntry,
    view_id: str,
    slot_overrides: Mapping[Any, Any],
) -> dict[str, dict[str, dict[str, str]]]:
    """Persist per-display slot overrides for one assigned view."""
    current = normalize_view_overrides(entry.options.get(CONF_VIEW_OVERRIDES))
    cleaned_slots = normalize_slot_overrides(slot_overrides)
    if cleaned_slots:
        current[view_id] = cleaned_slots
    else:
        current.pop(view_id, None)
    options = with_view_overrides(entry.options, current)
    if options.get(CONF_VIEW_OVERRIDES) != entry.options.get(CONF_VIEW_OVERRIDES):
        hass.config_entries.async_update_entry(entry, options=options)
    return normalize_view_overrides(options.get(CONF_VIEW_OVERRIDES))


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
    store = get_store(hass)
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
    coordinator = get_coordinator(hass, entry.entry_id)
    if coordinator is None:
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
    """Register the GeekMagic services (once per Home Assistant)."""

    async def notify(call: ServiceCall) -> None:
        dev_reg = dr.async_get(hass)
        for device_id in call.data["device_id"]:
            device = dev_reg.async_get(device_id)
            if not device:
                continue
            for entry_id in device.config_entries:
                coordinator = get_coordinator(hass, entry_id)
                if coordinator is not None:
                    try:
                        await coordinator.trigger_notification(dict(call.data))
                    except Exception:
                        _LOGGER.exception(
                            "Failed to send notification to device %s",
                            device_id,
                        )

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
        (SERVICE_NOTIFY, notify, NOTIFY_SCHEMA),
        (SERVICE_ADD_VIEW_TO_ROTATION, add_view_to_rotation, ROTATION_SCHEMA),
        (SERVICE_REMOVE_VIEW_FROM_ROTATION, remove_view_from_rotation, ROTATION_SCHEMA),
        (SERVICE_SHOW_VIEW, show_view, SHOW_VIEW_SCHEMA),
        (SERVICE_SET_VIEW_CYCLING, set_view_cycling, SET_VIEW_CYCLING_SCHEMA),
    ):
        hass.services.async_register(DOMAIN, name, handler, schema=schema)
