/**
 * The cell geometry the editor draws its screen overlay on.
 *
 * Shared by the editor (the picker's preview size, the minimap) and the
 * overlay itself, which re-lays the hit targets mid divider-drag, before any
 * preview of the new geometry exists.
 */
import type { Rect } from "./types";

/**
 * Apply the same visual outer padding & inter-cell gap that CustomLayout
 * paints, so a cell built from the layout's numbers lands where the device
 * draws it. ``width``/``height`` are the display's pixels (0 falls back to the
 * device's own 240).
 */
export function insetCustomRects(rects: Rect[], width: number, height: number): Rect[] {
  const pw = width || 240;
  const ph = height || 240;
  const padX = 2 / pw;
  const padY = 2 / ph;
  const aw = 1 - 2 * padX;
  const ah = 1 - 2 * padY;
  const halfGapX = 4 / pw;
  const halfGapY = 4 / ph;
  const eps = 0.002;
  return rects.map(([rx, ry, rw, rh]) => {
    const x1 = padX + rx * aw + (rx > eps ? halfGapX : 0);
    const y1 = padY + ry * ah + (ry > eps ? halfGapY : 0);
    const x2 = padX + (rx + rw) * aw - (rx + rw < 1 - eps ? halfGapX : 0);
    const y2 = padY + (ry + rh) * ah - (ry + rh < 1 - eps ? halfGapY : 0);
    return [x1, y1, Math.max(0.01, x2 - x1), Math.max(0.01, y2 - y1)];
  });
}