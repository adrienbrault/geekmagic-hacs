import { describe, expect, it } from "vitest";
import {
  canSplitHorizontal,
  canSplitVertical,
  crampedDevices,
  findDividers,
  mergeSlots,
  mergeableNeighbors,
  moveDivider,
  normalizeBaseRects,
  splitSlot,
} from "./custom-layout";
import type { Rect, ViewConfig } from "./types";

const baseView = (): ViewConfig => ({
  id: "v1",
  name: "Desk",
  layout: "fullscreen",
  theme: "watchos",
  widgets: [{ type: "clock", slot: 0 }],
});

describe("custom-layout split/merge guardrails", () => {
  it("enforces minimum cell size differently for 240x240 vs 480x272", () => {
    const fourCols: Rect[] = [
      [0, 0, 0.25, 1],
      [0.25, 0, 0.25, 1],
      [0.5, 0, 0.25, 1],
      [0.75, 0, 0.25, 1],
    ];
    // 25% of 480 = 120px (half = 60 < 70 -> cannot split again); 50% of 480 = 240px (half = 120 >= 70)
    expect(canSplitHorizontal([[0, 0, 0.5, 1], [0.5, 0, 0.5, 1]], 0, 480)).toBe(true);
    expect(canSplitHorizontal([[0, 0, 0.5, 1], [0.5, 0, 0.5, 1]], 0, 240)).toBe(false);
    expect(canSplitHorizontal(fourCols, 0, 480)).toBe(false);
    expect(canSplitVertical([[0, 0, 1, 0.5], [0, 0.5, 1, 0.5]], 0, 272)).toBe(true);
    expect(canSplitVertical([[0, 0, 1, 0.25]], 0, 272)).toBe(false);
  });

  it("splits a cell and shifts later widget slots cleanly", () => {
    const view: ViewConfig = {
      ...baseView(),
      layout: "split_horizontal",
      widgets: [
        { type: "clock", slot: 0 },
        { type: "entity", slot: 1, entity_id: "sensor.temp" },
      ],
    };
    const rects: Rect[] = [
      [0, 0, 0.5, 1],
      [0.5, 0, 0.5, 1],
    ];
    const next = splitSlot(view, rects, 0, "v");
    expect(next.layout).toBe("custom");
    expect(next.custom_slots).toEqual([
      [0, 0, 0.5, 0.5],
      [0, 0.5, 0.5, 0.5],
      [0.5, 0, 0.5, 1],
    ]);
    expect(next.widgets).toEqual([
      { type: "clock", slot: 0 },
      { type: "entity", slot: 2, entity_id: "sensor.temp" },
    ]);
  });

  it("finds full-edge neighbors and merges back to a clean rectangle", () => {
    const rects: Rect[] = [
      [0, 0, 0.5, 0.5],
      [0, 0.5, 0.5, 0.5],
      [0.5, 0, 0.5, 1],
    ];
    expect(mergeableNeighbors(rects, 0)).toEqual([{ neighbor: 1, direction: "down" }]);
    // Slot 2 spans full height, so neither slot 0 nor slot 1 shares its full left edge
    expect(mergeableNeighbors(rects, 2)).toEqual([]);

    const view: ViewConfig = {
      ...baseView(),
      layout: "custom",
      custom_slots: rects,
      widgets: [
        { type: "clock", slot: 0 },
        { type: "entity", slot: 2, entity_id: "sensor.temp" },
      ],
    };
    const { view: merged, selectedSlot } = mergeSlots(view, rects, 0, 1);
    expect(selectedSlot).toBe(0);
    expect(merged.custom_slots).toEqual([
      [0, 0, 0.5, 1],
      [0.5, 0, 0.5, 1],
    ]);
    expect(merged.widgets.find((w) => w.entity_id === "sensor.temp")?.slot).toBe(1);
    expect(merged.widgets.find((w) => w.type === "clock")?.slot).toBe(0);
  });

  it("flags small 240x240 devices when a custom layout has cramped cells", () => {
    const rects: Rect[] = [
      [0, 0, 0.25, 0.5],
      [0.25, 0, 0.25, 0.5],
      [0.5, 0, 0.5, 1],
    ];
    const devices = [
      { name: "SmallTV Ultra", width: 240, height: 240, assigned_views: ["v1"] },
      { name: "SmallTV Max", width: 480, height: 272, assigned_views: ["v1"] },
    ];
    expect(crampedDevices(rects, devices, "v1")).toEqual(["SmallTV Ultra"]);
  });

  it("supports 3-way splits and shifts widgets by +2", () => {
    const view: ViewConfig = {
      ...baseView(),
      widgets: [
        { type: "clock", slot: 0 },
        { type: "entity", slot: 1, entity_id: "sensor.temp" },
      ],
    };
    const next = splitSlot(view, [[0, 0, 1, 1]], 0, "h", 3);
    expect(next.layout).toBe("custom");
    expect(next.custom_slots).toHaveLength(3);
    expect(next.custom_slots![0][2]).toBeCloseTo(1 / 3, 3);
    expect(next.custom_slots![2][0] + next.custom_slots![2][2]).toBeCloseTo(1, 3);
    expect(next.widgets.find((w) => w.entity_id === "sensor.temp")?.slot).toBe(3);
  });

  it("finds shared dividers and clamps drag to the 70x64px guardrail", () => {
    const rects: Rect[] = [
      [0, 0, 0.5, 1],
      [0.5, 0, 0.5, 0.5],
      [0.5, 0.5, 0.5, 0.5],
    ];
    const divs = findDividers(rects);
    const vDiv = divs.find((d) => d.axis === "v")!;
    const hDiv = divs.find((d) => d.axis === "h")!;
    expect(vDiv).toBeDefined();
    expect(vDiv.before).toEqual([0]);
    expect(vDiv.after).toEqual([1, 2]);
    expect(hDiv.before).toEqual([1]);
    expect(hDiv.after).toEqual([2]);

    // Move vertical divider to 0.65 (65/35 Hero+Sidebar)
    const { view: moved, pos } = moveDivider(baseView(), rects, vDiv, 0.64, 480, 272);
    expect(pos).toBe(0.65);
    expect(moved.custom_slots![0]).toEqual([0, 0, 0.65, 1]);
    expect(moved.custom_slots![1]).toEqual([0.65, 0, 0.35, 0.5]);

    // Attempting to drag all the way to 0.99 clamps so right side stays >= 70px on 480px
    const { pos: clamped } = moveDivider(baseView(), rects, vDiv, 0.99, 480, 272);
    expect((1 - clamped) * 480).toBeGreaterThanOrEqual(70 - 0.5);
  });

  it("clusters aligned seams that differ only by rounding into one divider", () => {
    // Rounding left the two sides of the seam a hair apart (0.4999 / 0.5001).
    const rects: Rect[] = [
      [0, 0, 0.4999, 0.5],
      [0.5001, 0, 0.4999, 0.5],
      [0, 0.5, 0.5001, 0.5],
      [0.5001, 0.5, 0.4999, 0.5],
    ];
    const vertical = findDividers(rects).filter((d) => d.axis === "v");
    expect(vertical).toHaveLength(1);
    expect(vertical[0].pos).toBe(0.5);
    expect(vertical[0].before).toEqual([0, 2]);
    expect(vertical[0].after).toEqual([1, 3]);
    expect(vertical[0].span).toEqual([0, 1]);
  });

  it("splits an aligned seam into one divider per contiguous run of cells", () => {
    // Rows 0 and 2 are split at x = 0.5; row 1 spans the full width between
    // them, so the seam is two dividers, not one drawn through row 1.
    const rects: Rect[] = [
      [0, 0, 0.5, 0.33],
      [0.5, 0, 0.5, 0.33],
      [0, 0.33, 1, 0.34],
      [0, 0.67, 0.5, 0.33],
      [0.5, 0.67, 0.5, 0.33],
    ];
    const vertical = findDividers(rects).filter((d) => d.axis === "v");
    expect(vertical.map((d) => d.span)).toEqual([
      [0, 0.33],
      [0.67, 1],
    ]);
    expect(vertical.map((d) => [d.before, d.after])).toEqual([
      [[0], [1]],
      [[3], [4]],
    ]);
    // Moving one leaves the other row where it was.
    const { view } = moveDivider(baseView(), rects, vertical[0], 0.65, 480, 272);
    expect(view.custom_slots![2]).toEqual([0, 0.33, 1, 0.34]);
  });

  it("collapses preset inter-cell gaps so grid_2x2 has draggable dividers and merge targets", () => {
    // Exact output of backend _layout_rects("grid_2x2") with theme padding & gap
    const presetGrid2x2: Rect[] = [
      [0.0083, 0.0083, 0.475, 0.475],
      [0.5167, 0.0083, 0.475, 0.475],
      [0.0083, 0.5167, 0.475, 0.475],
      [0.5167, 0.5167, 0.475, 0.475],
    ];
    const norm = normalizeBaseRects(presetGrid2x2);
    expect(norm).toEqual([
      [0, 0, 0.5, 0.5],
      [0.5, 0, 0.5, 0.5],
      [0, 0.5, 0.5, 0.5],
      [0.5, 0.5, 0.5, 0.5],
    ]);
    expect(findDividers(norm)).toHaveLength(2);
    expect(mergeableNeighbors(norm, 0)).toEqual([
      { neighbor: 1, direction: "right" },
      { neighbor: 2, direction: "down" },
    ]);

    // In "cell" mode, dragging between slot 0 and slot 1 moves ONLY the top row
    const cellDivs = findDividers(norm, "cell");
    const topV = cellDivs.find((d) => d.axis === "v" && d.before[0] === 0 && d.after[0] === 1)!;
    expect(topV.span).toEqual([0, 0.5]);
    const { view: moved } = moveDivider(baseView(), norm, topV, 0.65, 480, 272);
    expect(moved.custom_slots![0]).toEqual([0, 0, 0.65, 0.5]);
    expect(moved.custom_slots![1]).toEqual([0.65, 0, 0.35, 0.5]);
    // Bottom row untouched at 50/50
    expect(moved.custom_slots![2]).toEqual([0, 0.5, 0.5, 0.5]);
    expect(moved.custom_slots![3]).toEqual([0.5, 0.5, 0.5, 0.5]);
  });
});
