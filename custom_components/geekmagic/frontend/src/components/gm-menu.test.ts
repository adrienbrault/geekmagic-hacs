// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from "vitest";
import "./gm-menu";
import type { GmMenu, MenuItem } from "./gm-menu";

const ITEMS: MenuItem[] = [
  { key: "duplicate", label: "Duplicate" },
  { key: "delete", label: "Delete", danger: true },
];

type ListenerCall = [
  type: string,
  listener: EventListenerOrEventListenerObject | null,
  ...rest: unknown[],
];

function spyGlobalListeners() {
  const docAdd = vi.spyOn(document, "addEventListener");
  const docRemove = vi.spyOn(document, "removeEventListener");
  const winAdd = vi.spyOn(window, "addEventListener");
  const winRemove = vi.spyOn(window, "removeEventListener");

  const active = (): string[] => {
    const entries: { key: string; listener: EventListenerOrEventListenerObject | null }[] = [];
    const apply = (
      target: "document" | "window",
      adds: ListenerCall[],
      removes: ListenerCall[]
    ) => {
      for (const [type, listener] of adds) {
        entries.push({ key: `${target}:${type}`, listener });
      }
      for (const [type, listener] of removes) {
        const key = `${target}:${type}`;
        const idx = entries.findIndex((e) => e.key === key && e.listener === listener);
        if (idx !== -1) entries.splice(idx, 1);
      }
    };
    apply("document", docAdd.mock.calls as ListenerCall[], docRemove.mock.calls as ListenerCall[]);
    apply("window", winAdd.mock.calls as ListenerCall[], winRemove.mock.calls as ListenerCall[]);
    return entries.map((e) => e.key).sort();
  };

  return { docAdd, docRemove, winAdd, winRemove, active };
}

async function mountMenu(items: MenuItem[] = ITEMS): Promise<GmMenu> {
  const el = document.createElement("gm-menu");
  el.items = items;
  document.body.appendChild(el);
  await el.updateComplete;
  return el;
}

function triggerButton(el: GmMenu): HTMLElement {
  const btn = el.renderRoot.querySelector<HTMLElement>("ha-icon-button");
  if (!btn) throw new Error("Expected trigger ha-icon-button");
  return btn;
}

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("gm-menu", () => {
  it("attaches zero global listeners while closed on mount", async () => {
    const spy = spyGlobalListeners();
    const el = await mountMenu();

    expect(spy.docAdd).not.toHaveBeenCalled();
    expect(spy.winAdd).not.toHaveBeenCalled();
    expect(spy.active()).toEqual([]);
    expect(el.renderRoot.querySelector(".menu")).toBeNull();
    expect(triggerButton(el).getAttribute("aria-expanded")).toBe("false");
  });

  it("attaches global listeners on open and removes all of them on Escape", async () => {
    const spy = spyGlobalListeners();
    const el = await mountMenu();

    triggerButton(el).click();
    await el.updateComplete;

    expect(el.renderRoot.querySelector(".menu")).not.toBeNull();
    expect(triggerButton(el).getAttribute("aria-expanded")).toBe("true");
    expect(spy.active()).toEqual([
      "document:click",
      "document:keydown",
      "document:touchmove",
      "document:wheel",
      "window:resize",
    ]);

    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await el.updateComplete;

    expect(el.renderRoot.querySelector(".menu")).toBeNull();
    expect(triggerButton(el).getAttribute("aria-expanded")).toBe("false");
    expect(spy.active()).toEqual([]);
    expect(spy.docRemove).toHaveBeenCalledTimes(4);
    expect(spy.winRemove).toHaveBeenCalledTimes(1);
  });

  it("emits action and removes all global listeners on item click", async () => {
    const spy = spyGlobalListeners();
    const el = await mountMenu();
    const actions: string[] = [];
    el.addEventListener("action", (e) => {
      actions.push((e as CustomEvent<string>).detail);
    });

    triggerButton(el).click();
    await el.updateComplete;
    expect(spy.active()).toHaveLength(5);

    const firstItem = el.renderRoot.querySelector<HTMLButtonElement>('[role="menuitem"]');
    expect(firstItem).not.toBeNull();
    firstItem!.click();
    await el.updateComplete;

    expect(actions).toEqual(["duplicate"]);
    expect(el.renderRoot.querySelector(".menu")).toBeNull();
    expect(spy.active()).toEqual([]);
  });

  it("removes listeners and resets open state on disconnect while open", async () => {
    const spy = spyGlobalListeners();
    const el = await mountMenu();

    triggerButton(el).click();
    await el.updateComplete;
    expect(el.renderRoot.querySelector(".menu")).not.toBeNull();
    expect(spy.active()).toHaveLength(5);

    el.remove();

    expect(spy.active()).toEqual([]);
    expect(spy.docRemove).toHaveBeenCalledTimes(4);
    expect(spy.winRemove).toHaveBeenCalledTimes(1);

    // Reconnecting must not reopen the menu or re-attach global listeners.
    document.body.appendChild(el);
    await el.updateComplete;

    expect(el.renderRoot.querySelector(".menu")).toBeNull();
    expect(triggerButton(el).getAttribute("aria-expanded")).toBe("false");
    expect(spy.active()).toEqual([]);
  });
});
