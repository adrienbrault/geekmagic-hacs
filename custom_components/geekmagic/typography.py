"""Font choices shared by the theme renderer and the configuration UI."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any

from .const import SCRIPT_FAMILIES, THEME_OPTIONS

if TYPE_CHECKING:
    from .widgets.theme import Theme

FONT_OPTIONS = {
    "nunito": "Nunito",
    "dejavu": "DejaVu Sans",
    "serif": "DejaVu Serif",
    "mono": "DejaVu Sans Mono",
}
THEME_DEFAULT = "theme"


def font_stack(font: str) -> str:
    """Return a stack using embedded fonts, including script fallbacks."""
    family = FONT_OPTIONS[font]
    return f'"{family}", {SCRIPT_FAMILIES}, "DejaVu Sans", sans-serif'


def default_font_settings() -> dict[str, Any]:
    """Preserve each theme's original typography until explicitly changed."""
    return {"global": THEME_DEFAULT, "themes": {}}


def validate_font_settings(value: Any) -> dict[str, Any]:
    """Validate persisted settings without accepting arbitrary CSS or font names."""
    if not isinstance(value, dict) or set(value) != {"global", "themes"}:
        raise ValueError("Expected global and themes font settings")
    global_font = value["global"]
    themes = value["themes"]
    if not isinstance(global_font, str) or global_font not in (*FONT_OPTIONS, THEME_DEFAULT):
        raise ValueError("Unknown global font")
    if not isinstance(themes, dict):
        raise TypeError("Expected theme font overrides")
    for theme, font in themes.items():
        if (
            theme not in THEME_OPTIONS
            or not isinstance(font, str)
            or font not in (*FONT_OPTIONS, THEME_DEFAULT)
        ):
            raise ValueError("Unknown theme or font")
    return {"global": global_font, "themes": dict(themes)}


def resolve_theme_font(theme: Theme, settings: dict[str, Any] | None) -> Theme:
    """Apply a theme override, then the global choice, then the theme default."""
    if not settings:
        return theme
    try:
        clean = validate_font_settings(settings)
    except (TypeError, ValueError):
        return theme
    font = clean["themes"].get(theme.name, clean["global"])
    if font == THEME_DEFAULT:
        return theme
    return replace(theme, font_stack=font_stack(font), rounded_font=font == "nunito")
