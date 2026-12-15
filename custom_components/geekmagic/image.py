"""Image platform - re-exports from entities submodule."""

from .entities.image import GeekMagicPreviewImage, async_setup_entry

__all__ = ["GeekMagicPreviewImage", "async_setup_entry"]
