"""Binary sensor platform - re-exports from entities submodule."""

from .entities.binary_sensor import async_setup_entry

__all__ = ["async_setup_entry"]
