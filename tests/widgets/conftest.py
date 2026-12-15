"""Shared helpers for GeekMagic widget tests."""

from __future__ import annotations

from typing import Any

from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.widgets.theme import DEFAULT_THEME, Theme, get_theme


def ctx_for(
    width: int = 240,
    height: int = 240,
    *,
    theme: Theme | str = DEFAULT_THEME,
    slot_index: int = 0,
    extra: dict[str, Any] | None = None,
) -> CellContext:
    """Build a CellContext with sensible widget-test defaults."""
    resolved_theme = get_theme(theme) if isinstance(theme, str) else theme
    return CellContext(
        width=width,
        height=height,
        slot_index=slot_index,
        theme=resolved_theme,
        extra=extra or {},
    )
