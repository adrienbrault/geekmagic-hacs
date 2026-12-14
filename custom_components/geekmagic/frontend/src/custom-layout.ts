/**
 * Pure operations and guardrails for user-defined split/merge custom layouts.
 *
 * Each cell is stored as a normalized [x, y, w, h] rectangle in [0, 1].
 * Splitting divides a cell cleanly along its midpoint; merging combines two
 * cells that share an exact full edge, so the partition stays rectangular
 * with zero gaps or overlaps.
 */
import type { DeviceConfig, Rect, ViewConfig } from "./types";

export const MIN_CELL_WIDTH = 70;
export const MIN_CELL_HEIGHT = 64;
export const MAX_CUSTOM_SLOTS = 12;

const EPS = 0.015;

export type MergeDirection = "left" | "right" | "up" | "down";

export interface MergeTarget {
  neighbor: number;
  direction: MergeDirection;
}

export interface Divider {
  axis: "v" | "h";
  pos: number;
  before: number[];
  after: number[];
  span: [number, number];
}

const round4 = (n: number) => Math.round(n * 10000) / 10000;

const GAP_SNAP = 0.05;

/** Collapse nearby internal edges (e.g. 0.4833 and 0.5167 across a theme gap) to their midpoint. */
function snapEdges(values: number[]): Map<number, number> {
  const sorted = [...new Set(values)].sort((a, b) => a - b);
  const map = new Map<number, number>();
  let i = 0;
  while (i < sorted.length) {
    let j = i;
    while (j + 1 < sorted.length && sorted[j + 1] - sorted[i] <= GAP_SNAP) j++;
    const cluster = sorted.slice(i, j + 1);
    const min = cluster[0];
    const max = cluster[cluster.length - 1];
    let target = (min + max) / 2;
    if (min <= 0.02) target = 0;
    else if (max >= 0.98) target = 1;
    target = round4(target);
    for (const v of cluster) map.set(v, target);
    i = j + 1;
  }
  return map;
}

/** Snap theme-padded/gapped preset rects into a flush [0, 1] tiling with exact shared seams. */
export function normalizeBaseRects(rects: Rect[]): Rect[] {
  if (!rects.length) return [[0, 0, 1, 1]];
  const minX = Math.min(...rects.map(([x]) => x));
  const minY = Math.min(...rects.map(([, y]) => y));
  const maxX = Math.max(...rects.map(([x, , w]) => x + w));
  const maxY = Math.max(...rects.map(([, y, , h]) => y + h));
  const spanX = maxX - minX || 1;
  const spanY = maxY - minY || 1;

  const rescaled = rects.map(([x, y, w, h]) => {
    const x1 = round4((x - minX) / spanX);
    const y1 = round4((y - minY) / spanY);
    const x2 = round4((x + w - minX) / spanX);
    const y2 = round4((y + h - minY) / spanY);
    return [x1, y1, x2, y2] as const;
  });

  const xMap = snapEdges(rescaled.flatMap(([x1, , x2]) => [x1, x2]));
  const yMap = snapEdges(rescaled.flatMap(([, y1, , y2]) => [y1, y2]));

  return rescaled.map(([x1, y1, x2, y2]) => {
    const nx1 = xMap.get(x1) ?? x1;
    const ny1 = yMap.get(y1) ?? y1;
    const nx2 = xMap.get(x2) ?? x2;
    const ny2 = yMap.get(y2) ?? y2;
    return [nx1, ny1, round4(Math.max(0.01, nx2 - nx1)), round4(Math.max(0.01, ny2 - ny1))];
  });
}

export function canSplitHorizontal(
  rects: Rect[],
  slot: number,
  displayWidth: number,
  parts: 2 | 3 = 2
): boolean {
  const rect = rects[slot];
  if (!rect || rects.length + (parts - 1) > MAX_CUSTOM_SLOTS) return false;
  return (rect[2] * displayWidth) / parts >= MIN_CELL_WIDTH;
}

export function canSplitVertical(
  rects: Rect[],
  slot: number,
  displayHeight: number,
  parts: 2 | 3 = 2
): boolean {
  const rect = rects[slot];
  if (!rect || rects.length + (parts - 1) > MAX_CUSTOM_SLOTS) return false;
  return (rect[3] * displayHeight) / parts >= MIN_CELL_HEIGHT;
}

export function splitSlot(
  view: ViewConfig,
  baseRects: Rect[],
  slot: number,
  axis: "h" | "v",
  parts: 2 | 3 = 2
): ViewConfig {
  const rect = baseRects[slot];
  if (!rect) return view;
  const [x, y, w, h] = rect;
  const children: Rect[] = [];
  for (let i = 0; i < parts; i++) {
    if (axis === "h") {
      const start = round4(x + (w * i) / parts);
      const end = i === parts - 1 ? round4(x + w) : round4(x + (w * (i + 1)) / parts);
      children.push([start, y, round4(end - start), h]);
    } else {
      const start = round4(y + (h * i) / parts);
      const end = i === parts - 1 ? round4(y + h) : round4(y + (h * (i + 1)) / parts);
      children.push([x, start, w, round4(end - start)]);
    }
  }

  const delta = parts - 1;
  const nextRects = [...baseRects.slice(0, slot), ...children, ...baseRects.slice(slot + 1)];
  const widgets = view.widgets.map((widget) =>
    widget.slot > slot ? { ...widget, slot: widget.slot + delta } : widget
  );
  return {
    ...view,
    layout: "custom",
    custom_slots: nextRects,
    widgets,
  };
}

/** Where a rect starts along the axis a ``"v"``/``"h"`` seam runs across. */
const alongStart = (r: Rect, axis: "v" | "h"): number => (axis === "v" ? r[0] : r[1]);

/** Where a rect ends along that same axis (the edge a seam can sit on). */
const alongEnd = (r: Rect, axis: "v" | "h"): number =>
  axis === "v" ? r[0] + r[2] : r[1] + r[3];

/** What the seam runs across: a vertical divider spans cells' heights. */
const across = (r: Rect, axis: "v" | "h"): [number, number] =>
  axis === "v" ? [r[1], r[1] + r[3]] : [r[0], r[0] + r[2]];

/**
 * Internal seam candidates along one axis, clustered so positions that differ
 * only by rounding share one divider instead of painting two on top of each
 * other (a ``Set`` of numbers would keep both).
 */
function seamPositions(rects: Rect[], axis: "v" | "h"): number[] {
  const sorted = rects
    .map((r) => alongEnd(r, axis))
    .filter((end) => end < 1 - EPS)
    .sort((a, b) => a - b);
  const clusters: number[][] = [];
  for (const value of sorted) {
    const last = clusters[clusters.length - 1];
    if (last && value - last[last.length - 1] <= EPS) last.push(value);
    else clusters.push([value]);
  }
  return clusters.map((cluster) =>
    round4(cluster.reduce((sum, value) => sum + value, 0) / cluster.length)
  );
}

/** A cell a seam touches, with the extent it runs across. */
interface SeamCell {
  idx: number;
  from: number;
  to: number;
}

/**
 * Contiguous runs of the cells a seam at ``pos`` actually separates. A seam
 * shared by two rows with an unsplit row between them is two dividers, not
 * one drawn straight through the row it doesn't cross.
 */
function seamGroups(rects: Rect[], axis: "v" | "h", pos: number): number[][] {
  const touching: SeamCell[] = rects
    .map((r, idx) => {
      const [from, to] = across(r, axis);
      return { idx, from, to };
    })
    .filter(({ idx }) => {
      const r = rects[idx];
      return (
        Math.abs(alongEnd(r, axis) - pos) < EPS || Math.abs(alongStart(r, axis) - pos) < EPS
      );
    })
    .sort((a, b) => a.from - b.from || a.idx - b.idx);

  const groups: SeamCell[][] = [];
  for (const cell of touching) {
    const last = groups[groups.length - 1];
    const reach = last ? Math.max(...last.map((c) => c.to)) : -Infinity;
    if (last && cell.from <= reach + EPS) last.push(cell);
    else groups.push([cell]);
  }
  return groups.map((group) => group.map((c) => c.idx).sort((a, b) => a - b));
}

/**
 * Find internal shared borders between adjacent cells.
 *
 * - ``"aligned"``: groups every cell touching the same full seam (moving it
 *   keeps rows/columns aligned).
 * - ``"cell"``: emits per-pair borders between two directly adjacent cells
 *   sharing an exact edge (moving it resizes only those two cells).
 */
export function findDividers(
  rects: Rect[],
  mode: "aligned" | "cell" = "aligned"
): Divider[] {
  if (mode === "cell") {
    const dividers: Divider[] = [];
    for (let i = 0; i < rects.length; i++) {
      const [x, y, w, h] = rects[i];
      for (let j = 0; j < rects.length; j++) {
        if (i === j) continue;
        const [ox, oy, ow, oh] = rects[j];
        const sameY = Math.abs(y - oy) < EPS && Math.abs(h - oh) < EPS;
        const sameX = Math.abs(x - ox) < EPS && Math.abs(w - ow) < EPS;
        if (sameY && Math.abs(x + w - ox) < EPS) {
          dividers.push({ axis: "v", pos: round4(x + w), before: [i], after: [j], span: [y, round4(y + h)] });
        } else if (sameX && Math.abs(y + h - oy) < EPS) {
          dividers.push({ axis: "h", pos: round4(y + h), before: [i], after: [j], span: [x, round4(x + w)] });
        }
      }
    }
    return dividers;
  }

  const forAxis = (axis: "v" | "h") => {
    const dividers: Divider[] = [];
    for (const pos of seamPositions(rects, axis)) {
      for (const indices of seamGroups(rects, axis, pos)) {
        const before: number[] = [];
        const after: number[] = [];
        for (const idx of indices) {
          if (Math.abs(alongEnd(rects[idx], axis) - pos) < EPS) before.push(idx);
          else after.push(idx);
        }
        if (!before.length || !after.length) continue;
        const extents = indices.map((idx) => across(rects[idx], axis));
        dividers.push({
          axis,
          pos,
          before,
          after,
          span: [
            round4(Math.min(...extents.map(([from]) => from))),
            round4(Math.max(...extents.map(([, to]) => to))),
          ],
        });
      }
    }
    return dividers;
  };

  return [...forAxis("v"), ...forAxis("h")];
}

/**
 * Move a shared divider to ``targetFrac`` (0..1), snapped to 5% increments and
 * clamped so every touching cell stays at least MIN_CELL_WIDTH x MIN_CELL_HEIGHT.
 */
export function moveDivider(
  view: ViewConfig,
  baseRects: Rect[],
  divider: Divider,
  targetFrac: number,
  displayWidth: number,
  displayHeight: number
): { view: ViewConfig; pos: number } {
  const minFrac =
    divider.axis === "v" ? MIN_CELL_WIDTH / displayWidth : MIN_CELL_HEIGHT / displayHeight;
  let lo = 0;
  let hi = 1;
  for (const i of divider.before) {
    const start = divider.axis === "v" ? baseRects[i][0] : baseRects[i][1];
    lo = Math.max(lo, start + minFrac);
  }
  for (const i of divider.after) {
    const end =
      divider.axis === "v"
        ? baseRects[i][0] + baseRects[i][2]
        : baseRects[i][1] + baseRects[i][3];
    hi = Math.min(hi, end - minFrac);
  }
  if (lo > hi) return { view, pos: divider.pos };

  const snapped = Math.round(targetFrac * 20) / 20;
  const next = round4(Math.max(lo, Math.min(hi, snapped)));
  const nextRects: Rect[] = baseRects.map((r) => [...r] as Rect);

  for (const i of divider.before) {
    if (divider.axis === "v") {
      nextRects[i][2] = round4(next - nextRects[i][0]);
    } else {
      nextRects[i][3] = round4(next - nextRects[i][1]);
    }
  }
  for (const i of divider.after) {
    if (divider.axis === "v") {
      const end = nextRects[i][0] + nextRects[i][2];
      nextRects[i][0] = next;
      nextRects[i][2] = round4(end - next);
    } else {
      const end = nextRects[i][1] + nextRects[i][3];
      nextRects[i][1] = next;
      nextRects[i][3] = round4(end - next);
    }
  }

  return {
    view: {
      ...view,
      layout: "custom",
      custom_slots: nextRects,
    },
    pos: next,
  };
}

export function mergeableNeighbors(rects: Rect[], slot: number): MergeTarget[] {
  const rect = rects[slot];
  if (!rect || rects.length <= 1) return [];
  const [x, y, w, h] = rect;
  const x2 = x + w;
  const y2 = y + h;
  const targets: MergeTarget[] = [];

  rects.forEach(([ox, oy, ow, oh], idx) => {
    if (idx === slot) return;
    const ox2 = ox + ow;
    const oy2 = oy + oh;
    const sameY = Math.abs(y - oy) < EPS && Math.abs(h - oh) < EPS;
    const sameX = Math.abs(x - ox) < EPS && Math.abs(w - ow) < EPS;
    if (sameY && Math.abs(x2 - ox) < EPS) targets.push({ neighbor: idx, direction: "right" });
    else if (sameY && Math.abs(ox2 - x) < EPS) targets.push({ neighbor: idx, direction: "left" });
    else if (sameX && Math.abs(y2 - oy) < EPS) targets.push({ neighbor: idx, direction: "down" });
    else if (sameX && Math.abs(oy2 - y) < EPS) targets.push({ neighbor: idx, direction: "up" });
  });
  return targets;
}

export function mergeSlots(
  view: ViewConfig,
  baseRects: Rect[],
  slot: number,
  neighbor: number
): { view: ViewConfig; selectedSlot: number } {
  const a = baseRects[slot];
  const b = baseRects[neighbor];
  if (!a || !b || slot === neighbor) return { view, selectedSlot: slot };

  const keep = Math.min(slot, neighbor);
  const drop = Math.max(slot, neighbor);
  const x = round4(Math.min(a[0], b[0]));
  const y = round4(Math.min(a[1], b[1]));
  const x2 = round4(Math.max(a[0] + a[2], b[0] + b[2]));
  const y2 = round4(Math.max(a[1] + a[3], b[1] + b[3]));
  const merged: Rect = [x, y, round4(x2 - x), round4(y2 - y)];

  const nextRects = baseRects
    .map((r, idx) => (idx === keep ? merged : r))
    .filter((_, idx) => idx !== drop);

  // Prefer the selected slot's widget; if empty, keep the neighbor's widget.
  const selectedWidget = view.widgets.find((w) => w.slot === slot && w.type);
  const neighborWidget = view.widgets.find((w) => w.slot === neighbor && w.type);
  const keptWidget = selectedWidget ?? neighborWidget;

  const widgets = view.widgets
    .filter((w) => w.slot !== slot && w.slot !== neighbor)
    .map((w) => (w.slot > drop ? { ...w, slot: w.slot - 1 } : w));
  if (keptWidget) {
    widgets.push({ ...keptWidget, slot: keep });
  }

  return {
    view: {
      ...view,
      layout: "custom",
      custom_slots: nextRects,
      widgets,
    },
    selectedSlot: keep,
  };
}

export type DisplayBounds = Pick<DeviceConfig, "name" | "assigned_views"> & {
  width?: number;
  height?: number;
};

/** Devices assigned to ``viewId`` where any cell would fall below the readable floor. */
export function crampedDevices(rects: Rect[], devices: DisplayBounds[], viewId: string): string[] {
  return devices
    .filter((d) => d.assigned_views.includes(viewId))
    .filter((d) => {
      const dw = d.width ?? 240;
      const dh = d.height ?? 240;
      return rects.some(([, , rw, rh]) => rw * dw < MIN_CELL_WIDTH || rh * dh < MIN_CELL_HEIGHT);
    })
    .map((d) => d.name);
}
