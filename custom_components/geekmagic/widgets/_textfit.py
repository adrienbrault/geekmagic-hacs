"""Real font metrics for Python-side text fitting.

Blitz draws no ``text-overflow`` ellipsis and does not clip text to
``overflow: hidden``, so anything that might not fit has to be measured
and truncated before it reaches the markup. Measurement goes through
``blitz_py.measure_text`` (>= 0.3.0) — the engine's own shaper over the
same embedded font collection it rasterizes with, one source of truth
for layout math done in Python. It measures with the themes' font
stacks (``_FAMILY_CSS``), so CJK, Thai, Arabic and Devanagari shape in
the embedded Noto faces exactly as drawn. Characters no embedded face
covers (rare hanzi) fall back to the host's fonts, and HAOS has none:
they measure and draw as missing-glyph boxes.

Measurement is theme-aware, which matters more than it sounds: themes
are full stylesheets. ``retro`` and ``minimal`` render in DejaVu Sans
(markedly wider than Nunito) and ``retro`` additionally uppercases the
kit's label class. Measuring Nunito mixed-case for a cell that will
draw DejaVu caps is how captions end up bleeding off the edge of a
240px panel.

The module also answers the inverse question — "how big can this string
be and still fit?" — which is how hero values get sized to their cell
instead of to a one-size-fits-all ``clamp()``.

The true fix remains native ``text-overflow: ellipsis`` in blitz-dom,
tracked upstream in the blitz-py repo (docs/UPSTREAM.md there).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from ..const import SCRIPT_FAMILIES
from ..engine import get_engine
from ..typography import FONT_OPTIONS, font_stack
from .helpers import truncate_text

_LOGGER = logging.getLogger(__name__)

if TYPE_CHECKING:
    from .theme import Theme

# The themes' font stacks (theme.font_stack) without the generic family:
# measuring a lone "Nunito" shapes what Nunito lacks through the host's
# fonts, while the document draws it in the stack's next embedded face.
_FAMILY_CSS = {
    "nunito": f'"Nunito", {SCRIPT_FAMILIES}, "DejaVu Sans"',
    "dejavu": f'"DejaVu Sans", {SCRIPT_FAMILIES}',
    "serif": font_stack("serif"),
    "mono": font_stack("mono"),
}
# Kit weight names -> CSS numeric weights. DejaVu only embeds 400/700;
# the engine's font matching collapses the rest onto the nearest face,
# the same way the rendered document does.
_WEIGHT_NUM = {"regular": 400.0, "semibold": 600.0, "bold": 700.0, "extrabold": 800.0}

# Measure once at this size and scale linearly — glyph advances are
# linear in size, so one cached measurement per (text, family, weight)
# covers every render size.
_REF_PX = 200

# Fallback average glyph width (em) when blitz-py is unavailable (the
# integration then only ever draws the install-hint screen anyway) or a
# measurement comes back degenerate.
_FALLBACK_EM = 0.60


def _measure_text(text: str, **kwargs: Any) -> tuple[float, float]:
    """The engine's ``measure_text`` (>= 0.3.0) — the single measuring seam."""
    return get_engine().measure_text(text, **kwargs)


def _ellipsize() -> Any:
    """The engine's ``ellipsize`` (>= 0.4.0), or None without it."""
    return getattr(get_engine(), "ellipsize", None)


def _fonts() -> list[bytes] | None:
    """Per-call fonts, or None once the process-wide registry is live."""
    from ..htmldoc import font_param  # noqa: PLC0415 (avoid import cycle at module load)

    return font_param()


# Letter-spacing assumptions for the kit's .t-label. The kit ships
# 0.06em (tight on purpose: tracking is horizontal space that could be
# letters on a 240px panel); the Swiss/CRT themes (DejaVu and/or
# uppercase chrome) widen it to 0.12em. Prefer
# ``TextMetrics.label_tracking`` (theme-aware) — measuring every theme
# at the widest override costs Nunito themes caption characters.
LABEL_TRACKING = 0.12  # worst case, kept for callers without a theme
KIT_LABEL_TRACKING = 0.06
HERO_TRACKING = 0.0  # minimal resets the kit's -0.035em to 0


def _ref_width(text: str, family: str, weight: str) -> float:
    """Advance width of ``text`` at the reference size, in px.

    Shaped by the engine itself (Parley over the embedded collection and
    the same font stack the document draws with), so the number IS what
    lands on the panel.

    The whole fitting system is open-loop: Python predicts, the engine
    draws, and Blitz paints any overflow straight over the panel edge.
    Every prediction funnels through here, so a degenerate measurement
    (NaN or <= 0 for non-empty text — seen in the field when an
    engine's font state goes wrong) must not pass through: comparisons
    against NaN are all False, which makes ``fit_hero`` skip both the
    width bound and truncation and paint the value at the height cap,
    massively overflowing the cell. Fall back to a conservative
    per-character estimate instead — slightly small text beats text
    clipped at the bezel.

    Without an engine (missing, or not cleared yet by the self-test)
    the estimate is returned but not cached: the gate may still open,
    and a cached estimate would outlive it.
    """
    if get_engine() is None:
        return len(text) * _REF_PX * _FALLBACK_EM
    return _measured_ref_width(text, family, weight)


@lru_cache(maxsize=4096)
def _measured_ref_width(text: str, family: str, weight: str) -> float:
    """:func:`_ref_width` through the engine, memoized per string."""
    width, _height = _measure_text(
        text,
        font_size=float(_REF_PX),
        font_family=_FAMILY_CSS.get(family, _FAMILY_CSS["nunito"]),
        font_weight=_WEIGHT_NUM.get(weight, 600.0),
        fonts=_fonts(),
    )
    width = float(width)
    if not math.isfinite(width) or width <= 0.0:
        _warn_measurement_broken()
        _LOGGER.debug("measure_text returned %r for %r; using the estimate", width, text)
        return len(text) * _REF_PX * _FALLBACK_EM
    return width


@lru_cache(maxsize=1)
def _warn_measurement_broken() -> None:
    """One loud warning per process; per-string details go to debug."""
    _LOGGER.warning(
        "blitz-py text measurement returned degenerate widths; falling back to "
        "estimated glyph widths (text may render slightly smaller than optimal)"
    )


@dataclass(frozen=True)
class TextMetrics:
    """Measures text the way the active theme will actually draw it."""

    family: str = "nunito"
    uppercase: bool = False
    # The .t-label letter-spacing this theme actually renders — use this
    # for caption budgets instead of the worst-case LABEL_TRACKING.
    label_tracking: float = KIT_LABEL_TRACKING

    def _measured(self, text: str) -> str:
        return text.upper() if self.uppercase else text

    def width(self, text: str, px: float, weight: str = "semibold", tracking: float = 0.0) -> float:
        """Rendered width of ``text`` at ``px``.

        ``tracking`` is CSS ``letter-spacing`` in em; browsers add one
        gap per character (including a trailing one), so that is what is
        modelled here. Other scripts are shaped in the embedded Noto
        faces the document draws them in, so their advances are the
        rendered ones.
        """
        if not text:
            return 0.0
        measured = self._measured(text)
        base = _ref_width(measured, self.family, weight) * px / _REF_PX
        return base + tracking * px * len(measured)

    def fit_font_size(
        self,
        text: str,
        max_width: float,
        max_px: float,
        weight: str = "extrabold",
        *,
        tracking: float = 0.0,
        min_px: float = 10.0,
    ) -> float:
        """Largest font size at which ``text`` still fits ``max_width``.

        Capped by ``max_px`` (the caller's height budget) and floored at
        ``min_px`` so a pathological string never collapses to nothing.
        """
        if not text:
            return max_px
        unit = self.width(text, 1.0, weight, tracking)
        px = max_width / unit if unit > 0 else max_px
        return max(min_px, min(px, max_px))

    def truncate(
        self,
        text: str,
        px: float,
        max_width: float,
        weight: str = "semibold",
        *,
        tracking: float = 0.0,
        style: str = "end",
        min_chars: int = 2,
    ) -> str:
        """Shorten ``text`` until it fits ``max_width`` at ``px``.

        End-truncation goes through the engine's ``ellipsize`` (>= 0.4.0)
        — one shaper pass, exact for rendering. Middle/start styles keep
        the measured loop, delegating the ellipsis to
        :func:`~.helpers.truncate_text` so the style stays consistent.
        """
        if not text or self.width(text, px, weight, tracking) <= max_width:
            return text
        ellipsize = _ellipsize() if style == "end" else None
        if ellipsize is not None:
            fitted = ellipsize(
                self._measured(text),
                max_width=max_width,
                font_size=px,
                font_family=_FAMILY_CSS.get(self.family, _FAMILY_CSS["nunito"]),
                font_weight=_WEIGHT_NUM.get(weight, 600.0),
                # CSS letter-spacing in px (the engine's unit).
                letter_spacing=tracking * px,
                fonts=_fonts(),
            )
            # Shaped at ``px`` itself, the whole text can fit where the
            # estimate scaled from the reference size said it didn't: an
            # ellipsis added to it would push it past ``max_width``.
            if not fitted.endswith("…"):
                return text
            # Map the kept length back onto the ORIGINAL string so the
            # caller's casing survives (the measurer may have uppercased
            # for measurement only), and never leave a space hanging
            # before the mark.
            kept = len(fitted.rstrip("…"))
            if kept >= min_chars:
                return text[: min(kept, len(text))].rstrip() + "…"
            return truncate_text(text, min_chars + 1, style=style)
        for n in range(len(text) - 1, min_chars, -1):
            candidate = truncate_text(text, n, style=style)
            if self.width(candidate, px, weight, tracking) <= max_width:
                return candidate
        return truncate_text(text, min_chars, style=style)


_DEFAULT_METRICS = TextMetrics()


def metrics_for(theme: Theme | None) -> TextMetrics:
    """Build a measurer matching how ``theme`` renders the KIT classes.

    ``uppercase`` reflects the theme's ``text-transform`` on the kit
    text classes (retro uppercases them all). Widgets measuring plain
    non-kit divs should neutralise it —
    ``replace(metrics_for(theme), uppercase=False)`` — or they will
    over-reserve for text that renders mixed-case.
    """
    if theme is None:
        return _DEFAULT_METRICS
    stack = (getattr(theme, "font_stack", "") or "").lower()
    first_family = stack.split(",")[0].strip().strip('"')
    family = next(
        (key for key, name in FONT_OPTIONS.items() if name.lower() == first_family),
        "nunito",
    )
    chrome = (getattr(theme, "chrome_css", "") or "").lower()
    uppercase = "text-transform: uppercase" in chrome
    wide_labels = family != "nunito" or uppercase
    return TextMetrics(
        family=family,
        uppercase=uppercase,
        label_tracking=LABEL_TRACKING if wide_labels else KIT_LABEL_TRACKING,
    )
