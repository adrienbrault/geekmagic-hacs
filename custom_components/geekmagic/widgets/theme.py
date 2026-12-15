"""Theme system for GeekMagic display.

A theme is a complete design system, not a palette swap: it owns the
color roles, the text-opacity hierarchy, the per-cell chrome, the
fullscreen backdrop, and (rarely) an overlay pass.

Design rules every theme in this file follows:

* **Curated accents.** ``accent_colors`` is a small, harmonised rotation
  (2-5 hues at comparable chroma/lightness), never a grab-bag of
  default-web colors. Slots cycle it, so repetition reads intentional.
* **Derived text hierarchy.** Dark themes composite white over their own
  background at ~95% / ~62% / ~40% for primary / secondary / tertiary;
  light themes do the same with ink. That keeps the three steps evenly
  spaced whatever the backdrop is.
* **Restraint in chrome.** Hairlines over heavy borders, one consistent
  radius per theme, and — for elevated themes — a 1px inner top
  highlight (``inset 0 1px 0 rgba(255,255,255,0.06)``) plus a y-offset
  shadow. That reads as depth; glows read as decoration.
* **Backdrops are atmosphere.** Multi-stop gradients that place a light
  source, kept dark/desaturated enough that cell content stays the
  brightest thing on screen.
* **Overlays only where they are the identity.** Retro (scanlines +
  CRT vignette) and neon (glow band + vignette). Clean themes ship none.

The default theme (``watchos``) is modelled on Apple's watchOS Human
Interface Guidelines: true-black background, system-color tints,
opacity-based text hierarchy, tinted (not gray) gauge tracks, and no
card chrome at all.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..const import SCRIPT_FAMILIES

# Type aliases
Color = tuple[int, int, int]


# =============================================================================
# Level fills vs. the error colour
# =============================================================================
# A gauge ring/arc/bar or a progress bar with no colour of its own fills in
# its slot's accent. When that accent looks like the theme's error colour,
# the fill says "this value is bad" while nothing is wrong (watchOS pink,
# slot 1 of the default rotation, is a hair from system red), so
# ``Theme.get_level_accent`` skips such accents. Never the theme's own
# primary, though: that is its identity, which everything uncoloured
# already wears (sunset's coral, candy's hot pink, ink's vermilion), so
# on that theme it reads as the theme, not as an alarm.
#
# Closeness is the "redmean" weighted RGB distance, a cheap approximation of
# perceived difference that counts green, the channel the eye resolves best,
# four times. Plain Euclidean RGB can't draw this line: it puts candy's hot
# pink, a look-alike, 43 from candy's strawberry error, and soft's peach
# accent, which IS soft's warning colour, 44 from soft's rose error. Redmean
# distance from each accent to its theme's error (monochrome night left out):
#
#   look-alikes:  0  aurora 2, blueprint 3, brutal 1, ink 0 (the error itself)
#                29  classic rose      40  light crimson
#                59  watchos/standby pink, soft pink
#                61  candy hot pink    72  sunset coral
#   distinct:    87  soft peach (its warning)
#               115  candy orange     119  sunset rose     125  ink ochre
#               139  neon magenta, then 143 and up (watchOS orange: 192)
#
# The threshold sits mid-gap, about 7 from the nearest colour on each side.
_ERROR_LOOKALIKE_DISTANCE = 80.0


def _color_distance(a: Color, b: Color) -> float:
    """Approximate perceived difference between two colours ("redmean").

    Euclidean RGB with per-channel weights: green always counts 4x, red
    counts more than blue between reddish colours and less between bluish
    ones.
    """
    r_mean = (a[0] + b[0]) / 2
    dr, dg, db = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return math.sqrt(
        (2 + r_mean / 256) * dr * dr + 4 * dg * dg + (2 + (255 - r_mean) / 256) * db * db
    )


# =============================================================================
# watchOS-inspired system color palette
# =============================================================================
# Sourced from Apple's system color set used across watchOS / iOS dark mode.
# Each tint pairs with a meaningful semantic role; widgets should pick a tint
# based on what the data *means*, not just to add color.

SYSTEM_RED = (255, 69, 58)
SYSTEM_ORANGE = (255, 159, 10)
SYSTEM_YELLOW = (255, 214, 10)
SYSTEM_GREEN = (50, 215, 75)
SYSTEM_MINT = (102, 212, 207)
SYSTEM_TEAL = (90, 200, 245)
SYSTEM_CYAN = (100, 210, 255)
SYSTEM_BLUE = (10, 132, 255)
SYSTEM_INDIGO = (94, 92, 230)
SYSTEM_PURPLE = (191, 90, 242)
SYSTEM_PINK = (255, 55, 95)


@dataclass(frozen=True)
class Theme:
    """Theme configuration affecting all visual aspects.

    Design System Colors:
        primary: Main accent color for key elements, values, highlights
        secondary: Supporting accent for less prominent elements
        success: Positive states (on, connected, complete)
        warning: Caution states (low battery, pending)
        error: Negative states (off, disconnected, failed)
        muted: Subtle elements, disabled states

    Surface Colors:
        background: Screen/canvas background
        surface: Widget/panel background
        surface_variant: Alternate surface (cards, elevated elements)
        border: Border/divider color

    Text Colors (opacity hierarchy):
        text_primary: Hero values and key content (~95% white over bg)
        text_secondary: Supporting info, labels (~62% white over bg)
        text_tertiary: Captions, hints (~40% white over bg)

    Light themes derive the same three steps from ink instead of white,
    so ``--chip-bg`` / ``--hairline`` / ``--track`` (built from
    ``text_primary`` in :func:`htmldoc.theme_css_variables`) stay correct
    on both polarities.
    """

    name: str

    # Design system colors
    primary: Color = SYSTEM_CYAN
    secondary: Color = SYSTEM_INDIGO
    success: Color = SYSTEM_GREEN
    warning: Color = SYSTEM_ORANGE
    error: Color = SYSTEM_RED
    info: Color = SYSTEM_BLUE  # Cool / cold / data / water / rain
    muted: Color = (100, 100, 100)

    # Surface colors
    background: Color = (0, 0, 0)
    surface: Color = (14, 14, 14)
    surface_variant: Color = (24, 24, 24)
    border: Color = (38, 38, 38)

    # Text colors
    text_primary: Color = (240, 240, 242)
    text_secondary: Color = (158, 158, 161)
    text_tertiary: Color = (102, 102, 105)

    # Accent color palette for widgets (cycles through for variety).
    # Default = the watchOS Activity rotation: cyan, pink, green, orange.
    accent_colors: tuple[Color, ...] = (
        SYSTEM_CYAN,
        SYSTEM_PINK,
        SYSTEM_GREEN,
        SYSTEM_ORANGE,
    )

    # Shape styling
    corner_radius: int = 10

    # Spacing. The panel is 27mm wide and read from arm's length or
    # further, so the outer margin is a hair — the screen is used edge to
    # edge — and the gap between widgets does the visual separation.
    layout_padding: int = 3
    gap: int = 8

    # Typography
    # Whether the theme prefers the rounded font family (Nunito).
    # When False, the renderer falls back to DejaVu Sans.
    rounded_font: bool = True

    # Visual effects
    glow_effect: bool = False

    # ------------------------------------------------------------------
    # CSS-first styling (Blitz pipeline). Themes are full stylesheets,
    # not just palettes: distinct fonts, chrome, backdrops, and effects.
    # ------------------------------------------------------------------

    # font-family stack for all cell documents. Families resolve against
    # the embedded fonts: "Nunito", "DejaVu Sans", the Noto script faces
    # (SCRIPT_FAMILIES, right after the stack's own face), "Material
    # Design Icons".
    font_stack: str = f'"Nunito", {SCRIPT_FAMILIES}, "DejaVu Sans", sans-serif'

    # Per-cell chrome: styles applied inside every cell document.
    # ``.root`` fills the cell — paint cards/borders on it here.
    chrome_css: str = ""

    # Fullscreen backdrop document body CSS. Empty = solid var(--bg).
    backdrop_css: str = ""

    # Fullscreen overlay document body CSS + HTML, composited on top of
    # everything (scanlines, vignettes). Empty = no overlay pass.
    overlay_css: str = ""

    # Track styling for bars/rings/arcs: the track is the accent color
    # blended toward black at `tint_track_opacity`.
    tint_track: bool = True
    tint_track_opacity: float = 0.18  # 18% — soft tinted track

    # Monochrome themes own every colour on screen: per-widget colour
    # options (a green battery ring, a cyan chart) are dropped by the
    # layout so the palette's ramp is all that renders. Night mode is
    # pointless if one widget can still glow green.
    monochrome: bool = False

    def get_accent_color(self, index: int) -> Color:
        """Get accent color for a slot index, cycling through available colors."""
        return self.accent_colors[index % len(self.accent_colors)]

    @property
    def level_accent_colors(self) -> tuple[Color, ...]:
        """The accents a level fill (gauge, progress bar) may default to.

        The rotation minus the colours that look like the theme's error,
        which on a fill read as "this value is bad", except the theme's
        own primary (its identity, not an alarm). Never empty: with every
        accent too close it is ``primary``. Monochrome themes keep the
        plain rotation: their whole palette is one ramp, error included,
        so a fill's hue says nothing.
        """
        if self.monochrome:
            return self.accent_colors
        kept = tuple(
            c for c in self.accent_colors if c == self.primary or not self._looks_like_error(c)
        )
        return kept or (self.primary,)

    def get_level_accent(self, index: int) -> Color:
        """Default colour of a level fill in slot ``index``.

        The slot's accent when it is one of ``level_accent_colors``, else
        the next accent in the rotation that is, so every other slot keeps
        the colour ``get_accent_color`` gives it.
        """
        allowed = self.level_accent_colors
        for step in range(len(self.accent_colors)):
            candidate = self.get_accent_color(index + step)
            if candidate in allowed:
                return candidate
        return allowed[0]

    def _looks_like_error(self, color: Color) -> bool:
        """Whether ``color`` would read as this theme's error colour."""
        return _color_distance(color, self.error) < _ERROR_LOOKALIKE_DISTANCE


from ._themes_data import (  # noqa: E402
    THEME_AURORA,
    THEME_BEDSIDE,
    THEME_BLUEPRINT,
    THEME_BRUTAL,
    THEME_CANDY,
    THEME_CLASSIC,
    THEME_FOREST,
    THEME_INK,
    THEME_LIGHT,
    THEME_MINIMAL,
    THEME_NEON,
    THEME_NIGHT,
    THEME_OCEAN,
    THEME_RETRO,
    THEME_SOFT,
    THEME_STANDBY,
    THEME_SUNSET,
    THEME_WATCHOS,
)

# =============================================================================
# Theme Registry
# =============================================================================

THEMES: dict[str, Theme] = {
    "watchos": THEME_WATCHOS,
    "standby": THEME_STANDBY,
    "night": THEME_NIGHT,
    "bedside": THEME_BEDSIDE,
    "classic": THEME_CLASSIC,
    "minimal": THEME_MINIMAL,
    "neon": THEME_NEON,
    "retro": THEME_RETRO,
    "soft": THEME_SOFT,
    "light": THEME_LIGHT,
    "ocean": THEME_OCEAN,
    "sunset": THEME_SUNSET,
    "forest": THEME_FOREST,
    "candy": THEME_CANDY,
    "blueprint": THEME_BLUEPRINT,
    "ink": THEME_INK,
    "aurora": THEME_AURORA,
    "brutal": THEME_BRUTAL,
}

DEFAULT_THEME = THEME_WATCHOS


def get_theme(name: str) -> Theme:
    """Get a theme by name, defaulting to watchOS if not found."""
    return THEMES.get(name, DEFAULT_THEME)


__all__ = [
    "DEFAULT_THEME",
    "SYSTEM_BLUE",
    "SYSTEM_CYAN",
    "SYSTEM_GREEN",
    "SYSTEM_INDIGO",
    "SYSTEM_MINT",
    "SYSTEM_ORANGE",
    "SYSTEM_PINK",
    "SYSTEM_PURPLE",
    "SYSTEM_RED",
    "SYSTEM_TEAL",
    "SYSTEM_YELLOW",
    "THEMES",
    "THEME_AURORA",
    "THEME_BEDSIDE",
    "THEME_BLUEPRINT",
    "THEME_BRUTAL",
    "THEME_CANDY",
    "THEME_CLASSIC",
    "THEME_FOREST",
    "THEME_INK",
    "THEME_LIGHT",
    "THEME_MINIMAL",
    "THEME_NEON",
    "THEME_NIGHT",
    "THEME_OCEAN",
    "THEME_RETRO",
    "THEME_SOFT",
    "THEME_STANDBY",
    "THEME_SUNSET",
    "THEME_WATCHOS",
    "Color",
    "Theme",
    "get_theme",
]
