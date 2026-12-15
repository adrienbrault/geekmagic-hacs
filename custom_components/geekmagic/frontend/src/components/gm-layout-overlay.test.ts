// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from "vitest";
import "./gm-screen";
import "./gm-layout-overlay";
import type { GmScreen } from "./gm-screen";
import type { GmLayoutOverlay } from "./gm-layout-overlay";
import type { Rect, ViewConfig } from "../types";

const TWO_SLOTS: Rect[] = [
  [0, 0, 0.5, 1],
  [0.5, 0, 0.5, 1],
];

const ONE_SLOT: Rect[] = [[0, 0, 1, 1]];

function makeTwoSlotDraft(): ViewConfig {
  return {
    id: "v1",
    name: "Two slots",
    layout: "custom",
    theme: "classic",
    custom_slots: TWO_SLOTS,
    widgets: [
      { type: "clock", slot: 0 },
      { type: "entity", slot: 1, entity_id: "sensor.temp" },
    ],
  };
}

async function mountOverlay(): Promise<{ screen: GmScreen; overlay: GmLayoutOverlay }> {
  const screen = document.createElement("gm-screen");
  const overlay = document.createElement("gm-layout-overlay");
  overlay.draft = makeTwoSlotDraft();
  overlay.logicalRects = TWO_SLOTS;
  overlay.rects = TWO_SLOTS;
  overlay.count = 2;
  overlay.slotNames = ["Slot 1: Clock", "Slot 2: Entity"];
  screen.appendChild(overlay);
  document.body.appendChild(screen);
  await Promise.all([screen.updateComplete, overlay.updateComplete]);
  return { screen, overlay };
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("gm-layout-overlay", () => {
  it("dims gm-screen on divider hover and clears dim when draft removes the divider", async () => {
    const { screen, overlay } = await mountOverlay();

    expect(screen.dim).toBe(false);

    const divider = overlay.renderRoot.querySelector<HTMLElement>(".layout-divider");
    expect(divider).not.toBeNull();

    divider!.dispatchEvent(new MouseEvent("mouseenter"));
    await overlay.updateComplete;

    expect(screen.dim).toBe(true);

    // Simulate a merge or undo replacing the draft so the divider disappears
    // without a mouseleave event firing.
    overlay.draft = {
      ...overlay.draft,
      custom_slots: ONE_SLOT,
      widgets: [{ type: "clock", slot: 0 }],
    };
    overlay.logicalRects = ONE_SLOT;
    overlay.rects = ONE_SLOT;
    overlay.count = 1;
    overlay.slotNames = ["Slot 1: Clock"];
    await overlay.updateComplete;

    expect(overlay.renderRoot.querySelector(".layout-divider")).toBeNull();
    expect(screen.dim).toBe(false);
  });

  it("emits select-slot with the clicked slot index", async () => {
    const { overlay } = await mountOverlay();
    const selected: number[] = [];
    overlay.addEventListener("select-slot", (e) => {
      selected.push((e as CustomEvent<{ slot: number }>).detail.slot);
    });

    const hits = overlay.renderRoot.querySelectorAll<HTMLButtonElement>(".slot-hit");
    expect(hits).toHaveLength(2);

    hits[1].click();
    hits[0].click();

    expect(selected).toEqual([1, 0]);
  });
});
