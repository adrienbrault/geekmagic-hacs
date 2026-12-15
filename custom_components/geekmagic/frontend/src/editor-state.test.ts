import { describe, expect, it } from "vitest";
import { EditorState } from "./editor-state";
import type { DeviceConfig, ViewConfig, ViewOverrides } from "./types";
import { mergeSlots, normalizeBaseRects, splitSlot } from "./custom-layout";
import { setWidget, swapSlots } from "./view-ops";

const baseView = (): ViewConfig => ({
  id: "v1",
  name: "Living Room",
  layout: "grid_2x2",
  theme: "watchos",
  widgets: [
    { slot: 0, type: "clock" },
    { slot: 1, type: "entity", entity_id: "sensor.temp", label: "Temp" },
    { slot: 2, type: "entity", entity_id: "sensor.hum", label: "Humidity" },
    { slot: 3, type: "text", label: "Note" },
  ],
});

const makeDevice = (
  entryId: string,
  name: string,
  assignedViews: string[] = ["v1"],
  overrides?: Record<string, ViewOverrides>
): DeviceConfig => ({
  entry_id: entryId,
  name,
  host: `${entryId}.local`,
  assigned_views: assignedViews,
  skipped_views: [],
  view_overrides: overrides,
  current_view_index: 0,
  brightness: 80,
  refresh_interval: 10,
  cycle_interval: 30,
  online: true,
});

const GRID_2X2_RECTS = normalizeBaseRects([
  [0, 0, 0.5, 0.5],
  [0.5, 0, 0.5, 0.5],
  [0, 0.5, 0.5, 0.5],
  [0.5, 0.5, 0.5, 0.5],
]);

describe("EditorState", () => {
  it("initializes cleanly, clones input view, and ignores unassigned devices", () => {
    const view = baseView();
    const devices = [
      makeDevice("d1", "Desk", ["v1"], { v1: { "1": { label: "Desk Temp" } } }),
      makeDevice("d2", "Other", ["v2"], { v1: { "0": { label: "Ignored" } } }),
    ];
    const state = new EditorState(view, devices);

    view.name = "Mutated externally";
    expect(state.draft.name).toBe("Living Room");
    expect(state.overrides).toEqual({ d1: { "1": { label: "Desk Temp" } } });
    expect(state.canUndo).toBe(false);
    expect(state.undoCount).toBe(0);
    expect(state.undo()).toBeNull();
    expect(state.dirty(devices)).toBe(false);
    expect(state.isViewDirty()).toBe(false);
    expect(state.changedOverrideDevices(devices)).toEqual([]);
  });

  describe("editText typing-burst coalescing", () => {
    it("coalesces consecutive keystrokes in the same field into one undo snapshot", () => {
      const state = new EditorState(baseView());

      state.editText({ ...state.draft, name: "Living Room 1" }, "title");
      state.editText({ ...state.draft, name: "Living Room 12" }, "title");
      state.editText({ ...state.draft, name: "Living Room 123" }, "title");

      expect(state.draft.name).toBe("Living Room 123");
      expect(state.undoCount).toBe(1);
      expect(state.canUndo).toBe(true);

      const undone = state.undo();
      expect(undone?.view.name).toBe("Living Room");
      expect(state.draft.name).toBe("Living Room");
      expect(state.undoCount).toBe(0);
    });

    it("starts a new undo snapshot after flushTyping()", () => {
      const state = new EditorState(baseView());

      state.editText({ ...state.draft, name: "A" }, "title");
      state.editText({ ...state.draft, name: "AB" }, "title");
      state.flushTyping();
      state.editText({ ...state.draft, name: "ABC" }, "title");
      state.editText({ ...state.draft, name: "ABCD" }, "title");

      expect(state.undoCount).toBe(2);

      state.undo();
      expect(state.draft.name).toBe("AB");

      state.undo();
      expect(state.draft.name).toBe("Living Room");
    });

    it("starts a new undo snapshot when switching fields", () => {
      const state = new EditorState(baseView());

      state.editText({ ...state.draft, name: "Renamed" }, "title");
      state.editText({ ...state.draft, name: "Renamed!" }, "title");
      state.editText(setWidget(state.draft, 1, { label: "T" }), "label:1");
      state.editText(setWidget(state.draft, 1, { label: "Te" }), "label:1");
      state.editText({ ...state.draft, name: "Renamed!!" }, "title");

      expect(state.undoCount).toBe(3);

      state.undo();
      expect(state.draft.name).toBe("Renamed!");
      expect(state.draft.widgets.find((w) => w.slot === 1)?.label).toBe("Te");

      state.undo();
      expect(state.draft.name).toBe("Renamed!");
      expect(state.draft.widgets.find((w) => w.slot === 1)?.label).toBe("Temp");

      state.undo();
      expect(state.draft.name).toBe("Living Room");
    });
  });

  describe("applyLayoutChange + undo", () => {
    it("restores both draft and pre-remap overrides after split", () => {
      const devices = [
        makeDevice("d1", "Desk", ["v1"], {
          v1: {
            "0": { label: "Clock Override" },
            "2": { entity_id: "sensor.desk_hum", label: "Desk Hum" },
          },
        }),
      ];
      const state = new EditorState(baseView(), devices);
      const beforeDraft = JSON.stringify(state.draft);
      const beforeOverrides = JSON.stringify(state.overrides);

      const next = splitSlot(state.draft, GRID_2X2_RECTS, 0, "h", 2);
      state.applyLayoutChange(next, (old) => (old <= 0 ? old : old + 1));

      // Slot 0 stays at 0; slot 2 shifts to 3.
      expect(state.draft.layout).toBe("custom");
      expect(state.overrides.d1).toEqual({
        "0": { label: "Clock Override" },
        "3": { entity_id: "sensor.desk_hum", label: "Desk Hum" },
      });

      const undone = state.undo();
      expect(undone).not.toBeNull();
      expect(JSON.stringify(state.draft)).toBe(beforeDraft);
      expect(JSON.stringify(state.overrides)).toBe(beforeOverrides);
    });

    it("restores both draft and pre-remap overrides after merge (survivor wins)", () => {
      const devices = [
        makeDevice("d1", "Desk", ["v1"], {
          v1: {
            "0": { label: "Keep Label" },
            "1": { label: "Drop Label" },
            "3": { label: "Tail Label" },
          },
        }),
        makeDevice("d2", "Kitchen", ["v1"], {
          v1: {
            "1": { label: "Inherited Label" },
          },
        }),
      ];
      const state = new EditorState(baseView(), devices);
      const beforeDraft = JSON.stringify(state.draft);
      const beforeOverrides = JSON.stringify(state.overrides);

      const { view } = mergeSlots(state.draft, GRID_2X2_RECTS, 0, 1);
      state.applyLayoutChange(view, (old) => (old === 1 ? 0 : old < 1 ? old : old - 1));

      // d1 had both 0 and 1 -> survivor 0 wins; slot 3 shifts to 2.
      expect(state.overrides.d1).toEqual({
        "0": { label: "Keep Label" },
        "2": { label: "Tail Label" },
      });
      // d2 only had drop slot 1 -> survivor 0 inherits it.
      expect(state.overrides.d2).toEqual({
        "0": { label: "Inherited Label" },
      });

      state.undo();
      expect(JSON.stringify(state.draft)).toBe(beforeDraft);
      expect(JSON.stringify(state.overrides)).toBe(beforeOverrides);
    });

    it("restores both draft and pre-remap overrides after swap", () => {
      const devices = [
        makeDevice("d1", "Desk", ["v1"], {
          v1: {
            "1": { entity_id: "sensor.desk_temp" },
            "2": { label: "Desk Hum" },
          },
        }),
      ];
      const state = new EditorState(baseView(), devices);
      const beforeDraft = JSON.stringify(state.draft);
      const beforeOverrides = JSON.stringify(state.overrides);

      state.applyLayoutChange(
        swapSlots(state.draft, 1, 2),
        (old) => (old === 1 ? 2 : old === 2 ? 1 : old)
      );

      expect(state.overrides.d1).toEqual({
        "2": { entity_id: "sensor.desk_temp" },
        "1": { label: "Desk Hum" },
      });

      state.undo();
      expect(JSON.stringify(state.draft)).toBe(beforeDraft);
      expect(JSON.stringify(state.overrides)).toBe(beforeOverrides);
    });
  });

  describe("save bookkeeping & key order", () => {
    it("markDeviceOverridesSaved preserves assignedDevices key order when saved out of order", () => {
      const d1 = makeDevice("d1", "First", ["v1"]);
      const d2 = makeDevice("d2", "Second", ["v1"]);
      const d3 = makeDevice("d3", "Third", ["v1"]);
      const devices = [d1, d2, d3];
      const state = new EditorState(baseView(), devices);

      // Modify in reverse order: d3, then d1.
      state.setSlotOverride("d3", 0, { label: "Three" });
      state.setSlotOverride("d1", 1, { label: "One" });
      expect(state.dirty(devices)).toBe(true);
      expect(state.changedOverrideDevices(devices).map((d) => d.entry_id)).toEqual(["d1", "d3"]);

      // Save in reverse order (d3 first, then d1).
      const current = state.allCleanedOverrides(devices);
      state.markDeviceOverridesSaved(devices, "d3", current.d3);
      expect(state.dirty(devices)).toBe(true);
      expect(state.changedOverrideDevices(devices).map((d) => d.entry_id)).toEqual(["d1"]);

      state.markDeviceOverridesSaved(devices, "d1", current.d1);
      expect(state.changedOverrideDevices(devices)).toEqual([]);
      expect(state.dirty(devices)).toBe(false);
    });

    it("partial save failure keeps failed device dirty while clearing succeeded device", () => {
      const d1 = makeDevice("d1", "Desk", ["v1"]);
      const d2 = makeDevice("d2", "Kitchen", ["v1"]);
      const devices = [d1, d2];
      const state = new EditorState(baseView(), devices);

      state.edit({ ...state.draft, theme: "cyber" });
      state.setSlotOverride("d1", 1, { label: "Desk Temp" });
      state.setSlotOverride("d2", 1, { label: "Kitchen Temp" });

      expect(state.isViewDirty()).toBe(true);
      expect(state.changedOverrideDevices(devices).map((d) => d.entry_id)).toEqual(["d1", "d2"]);

      // View and d1 succeed, d2 fails.
      state.markViewSaved(state.draft);
      const current = state.allCleanedOverrides(devices);
      state.markDeviceOverridesSaved(devices, "d1", current.d1);

      expect(state.isViewDirty()).toBe(false);
      expect(state.changedOverrideDevices(devices).map((d) => d.entry_id)).toEqual(["d2"]);
      expect(state.dirty(devices)).toBe(true);

      // Retrying d2 clears dirty completely.
      state.markDeviceOverridesSaved(devices, "d2", current.d2);
      expect(state.changedOverrideDevices(devices)).toEqual([]);
      expect(state.dirty(devices)).toBe(false);
    });

    it("clearing all overrides on a device and saving marks it clean", () => {
      const d1 = makeDevice("d1", "Desk", ["v1"], { v1: { "1": { label: "Desk" } } });
      const devices = [d1];
      const state = new EditorState(baseView(), devices);

      state.resetDeviceOverrides("d1");
      expect(state.dirty(devices)).toBe(true);
      expect(state.changedOverrideDevices(devices).map((d) => d.entry_id)).toEqual(["d1"]);

      state.markDeviceOverridesSaved(devices, "d1", undefined);
      expect(state.dirty(devices)).toBe(false);
      expect(state.changedOverrideDevices(devices)).toEqual([]);
    });
  });

  describe("commitResize", () => {
    it("records one undo step with cloned before-view and ends an active typing burst", () => {
      const state = new EditorState(baseView());

      // Start a typing burst.
      state.editText({ ...state.draft, name: "Typing..." }, "title");
      expect(state.undoCount).toBe(1);

      const before: ViewConfig = {
        ...state.draft,
        layout: "custom",
        custom_slots: [
          [0, 0, 0.5, 1],
          [0.5, 0, 0.5, 1],
        ],
      };
      const after: ViewConfig = {
        ...before,
        custom_slots: [
          [0, 0, 0.6, 1],
          [0.6, 0, 0.4, 1],
        ],
      };

      state.commitResize(after, before);
      expect(state.undoCount).toBe(2);
      expect(state.draft.custom_slots).toEqual([
        [0, 0, 0.6, 1],
        [0.6, 0, 0.4, 1],
      ]);

      // Mutating `before` afterwards must not corrupt the recorded snapshot.
      before.custom_slots![0][2] = 0.99;

      // Subsequent typing in the same field must start a NEW undo step because
      // commitResize ended the previous typing burst.
      state.editText({ ...state.draft, name: "Typing... more" }, "title");
      expect(state.undoCount).toBe(3);

      state.undo(); // undoes the post-resize typing
      expect(state.draft.name).toBe("Typing...");

      state.undo(); // undoes the resize
      expect(state.draft.custom_slots).toEqual([
        [0, 0, 0.5, 1],
        [0.5, 0, 0.5, 1],
      ]);
    });
  });

  describe("setSlotOverride", () => {
    it("preserves raw spaces while typing, trims in cleanedOverrides, and drops empty overrides", () => {
      const devices = [makeDevice("d1", "Desk", ["v1"])];
      const state = new EditorState(baseView(), devices);

      // Whitespace-only values are kept raw while typing but ignored by cleanedOverrides & dirty.
      state.setSlotOverride("d1", 1, { entity_id: "   ", label: "\t \n" });
      expect(state.cleanedOverrides("d1")).toEqual({});
      expect(state.dirty(devices)).toBe(false);

      // Trailing/leading spaces are preserved in raw overrides (so users can type multi-word labels),
      // while cleanedOverrides() trims them.
      state.setSlotOverride("d1", 1, {
        entity_id: "  sensor.desk_temp  ",
        label: "Living ",
      });
      expect(state.overrides).toEqual({
        d1: { "1": { entity_id: "  sensor.desk_temp  ", label: "Living " } },
      });
      expect(state.cleanedOverrides("d1")).toEqual({
        "1": { entity_id: "sensor.desk_temp", label: "Living" },
      });
      expect(state.dirty(devices)).toBe(true);

      // Clearing one field keeps the other.
      state.setSlotOverride("d1", 1, { label: "" });
      expect(state.overrides).toEqual({
        d1: { "1": { entity_id: "  sensor.desk_temp  " } },
      });
      expect(state.cleanedOverrides("d1")).toEqual({
        "1": { entity_id: "sensor.desk_temp" },
      });

      // Clearing the remaining field removes both slot and device entry.
      state.setSlotOverride("d1", 1, { entity_id: undefined });
      expect(state.overrides).toEqual({});
      expect(state.dirty(devices)).toBe(false);
    });
  });

  describe("edit history bounds & dirty cache", () => {
    it("caps undo history at 40 entries and supports record: false", () => {
      const state = new EditorState(baseView());

      state.edit({ ...state.draft, name: "Unrecorded" }, { record: false });
      expect(state.undoCount).toBe(0);

      for (let i = 1; i <= 50; i++) {
        state.edit({ ...state.draft, name: `Step ${i}` });
      }
      expect(state.undoCount).toBe(40);
    });

    it("caches dirty() across repeated calls and invalidates on state or devices change", () => {
      const devices = [makeDevice("d1", "Desk", ["v1"])];
      const state = new EditorState(baseView(), devices);

      expect(state.dirty(devices)).toBe(false);
      expect(state.dirty(devices)).toBe(false);

      state.edit({ ...state.draft, theme: "neon" });
      expect(state.dirty(devices)).toBe(true);
      expect(state.dirty(devices)).toBe(true);

      state.markViewSaved(state.draft);
      expect(state.dirty(devices)).toBe(false);
    });
  });
});
