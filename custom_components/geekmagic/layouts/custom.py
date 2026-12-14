"""Custom declarative grid layout with normalized cell rectangles."""

from __future__ import annotations

from collections.abc import Sequence

from .base import Layout, Slot

# Guardrails: keep every cell large enough for legible text/icons at 1x scale.
MIN_CUSTOM_CELL_WIDTH = 70
MIN_CUSTOM_CELL_HEIGHT = 64
MAX_CUSTOM_SLOTS = 12
_EDGE_EPS = 1e-3

DEFAULT_CUSTOM_SLOTS: tuple[tuple[float, float, float, float], ...] = (
    (0.0, 0.0, 0.5, 0.5),
    (0.5, 0.0, 0.5, 0.5),
    (0.0, 0.5, 0.5, 0.5),
    (0.5, 0.5, 0.5, 0.5),
)


def normalize_custom_slots(
    raw: object,
) -> list[tuple[float, float, float, float]]:
    """Validate and clamp a list of normalized [x, y, w, h] rects."""
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return list(DEFAULT_CUSTOM_SLOTS)

    cleaned: list[tuple[float, float, float, float]] = []
    for item in raw:
        if len(cleaned) >= MAX_CUSTOM_SLOTS:
            break
        if not isinstance(item, Sequence) or len(item) != 4:
            continue
        try:
            x, y, w, h = (float(item[0]), float(item[1]), float(item[2]), float(item[3]))
        except (TypeError, ValueError):
            continue
        if not (0.0 <= x < 1.0 and 0.0 <= y < 1.0 and w > 0.0 and h > 0.0):
            continue
        x2 = min(1.0, x + w)
        y2 = min(1.0, y + h)
        if x2 <= x or y2 <= y:
            continue
        cleaned.append((x, y, x2 - x, y2 - y))

    return cleaned or list(DEFAULT_CUSTOM_SLOTS)


class CustomLayout(Layout):
    """User-defined layout built from normalized [x, y, w, h] rectangles.

    Applies theme-aware outer padding and inter-cell gaps proportionally
    across any display resolution (240x240, 480x272, etc.).
    """

    def __init__(
        self,
        custom_slots: Sequence[Sequence[float]] | None = None,
        padding: int | None = None,
        gap: int | None = None,
    ) -> None:
        """Initialize custom layout with normalized slot rectangles."""
        self._normalized_slots: list[tuple[float, float, float, float]] = normalize_custom_slots(
            custom_slots
        )
        super().__init__(padding=padding, gap=gap)

    @property
    def normalized_slots(self) -> list[tuple[float, float, float, float]]:
        """Return the normalized [x, y, w, h] rectangles."""
        return list(self._normalized_slots)

    def _calculate_slots(self) -> None:
        """Convert normalized [x, y, w, h] rects into pixel Slot rects with theme gap/padding."""
        aw, ah = self._available_space()
        pad = self.padding
        gap = self.gap
        half_lo = gap // 2
        half_hi = gap - half_lo

        self.slots = []
        for idx, (rx, ry, rw, rh) in enumerate(self._normalized_slots):
            x1 = pad + round(rx * aw) + (half_lo if rx > _EDGE_EPS else 0)
            y1 = pad + round(ry * ah) + (half_lo if ry > _EDGE_EPS else 0)
            x2 = pad + round((rx + rw) * aw) - (half_hi if rx + rw < 1.0 - _EDGE_EPS else 0)
            y2 = pad + round((ry + rh) * ah) - (half_hi if ry + rh < 1.0 - _EDGE_EPS else 0)
            x2 = max(x1 + 1, x2)
            y2 = max(y1 + 1, y2)
            self.slots.append(Slot(index=idx, rect=(x1, y1, x2, y2)))
