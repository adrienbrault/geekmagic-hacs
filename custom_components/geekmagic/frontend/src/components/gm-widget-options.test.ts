// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from "vitest";
import "./gm-widget-options";
import type { GmWidgetOptions } from "./gm-widget-options";
import type {
  HomeAssistant,
  ProgressItem,
  WidgetConfig,
  WidgetTypeSchema,
} from "../types";

type HaInputLike = HTMLElement & { value: string };

const PROGRESS_SCHEMA: WidgetTypeSchema = {
  name: "Progress",
  needs_entity: false,
  options: [
    {
      key: "items",
      type: "progress_items",
      label: "Progress items",
    },
  ],
};

function makeHass(): HomeAssistant {
  return {
    connection: {
      sendMessagePromise: <T>() => Promise.resolve(undefined as T),
    },
    states: {
      "sensor.cpu": {
        entity_id: "sensor.cpu",
        state: "42",
        attributes: { friendly_name: "CPU Usage" },
        last_changed: "2026-01-01T00:00:00Z",
        last_updated: "2026-01-01T00:00:00Z",
      },
      "sensor.mem": {
        entity_id: "sensor.mem",
        state: "68",
        attributes: { friendly_name: "Memory Usage" },
        last_changed: "2026-01-01T00:00:00Z",
        last_updated: "2026-01-01T00:00:00Z",
      },
    },
    language: "en",
    locale: { language: "en", number_format: "comma_decimal" },
    callService: () => Promise.resolve(undefined),
    hassUrl: (path = "") => path,
  };
}

function makeWidget(items: ProgressItem[]): WidgetConfig {
  return {
    type: "progress",
    slot: 0,
    options: { items },
  };
}

async function mountOptions(items: ProgressItem[]): Promise<GmWidgetOptions> {
  const el = document.createElement("gm-widget-options");
  el.hass = makeHass();
  el.schema = PROGRESS_SCHEMA;
  el.widget = makeWidget(items);
  // Simulate gm-view-editor's unidirectional data flow: option-change produces a
  // fresh widget prop with the updated option value.
  el.addEventListener("option-change", (e) => {
    const { key, value } = (e as CustomEvent<{ key: string; value: unknown }>).detail;
    el.widget = {
      ...el.widget,
      options: { ...(el.widget.options ?? {}), [key]: value },
    };
  });
  document.body.appendChild(el);
  await el.updateComplete;
  return el;
}

function rows(el: GmWidgetOptions): HTMLElement[] {
  return Array.from(el.renderRoot.querySelectorAll<HTMLElement>(".array-item"));
}

function isRowExpanded(row: HTMLElement): boolean {
  const headerBtn = row.querySelector<HTMLButtonElement>(".array-item-header > button");
  const content = row.querySelector<HTMLElement>(".array-item-content");
  return (
    row.classList.contains("open") &&
    headerBtn?.getAttribute("aria-expanded") === "true" &&
    content !== null &&
    !content.classList.contains("collapsed")
  );
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("gm-widget-options", () => {
  it("keeps an expanded progress row open across input edits and prop updates", async () => {
    const el = await mountOptions([
      { entity_id: "sensor.cpu", label: "CPU", target: 100, unit: "%" },
      { entity_id: "sensor.mem", label: "Memory", target: 100, unit: "%" },
    ]);

    expect(rows(el)).toHaveLength(2);
    expect(isRowExpanded(rows(el)[0])).toBe(false);
    expect(isRowExpanded(rows(el)[1])).toBe(false);

    // Expand the first row.
    const toggleBtn = rows(el)[0].querySelector<HTMLButtonElement>(".array-item-header > button");
    expect(toggleBtn).not.toBeNull();
    toggleBtn!.click();
    await el.updateComplete;

    expect(isRowExpanded(rows(el)[0])).toBe(true);
    expect(isRowExpanded(rows(el)[1])).toBe(false);

    // Edit Label -> emits option-change -> parent passes updated widget prop back.
    const labelInput = rows(el)[0].querySelector<HaInputLike>('ha-input[label="Label"]');
    expect(labelInput).not.toBeNull();
    labelInput!.value = "Processor";
    labelInput!.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await el.updateComplete;

    expect(isRowExpanded(rows(el)[0])).toBe(true);
    expect(isRowExpanded(rows(el)[1])).toBe(false);
    expect(rows(el)[0].querySelector(".array-item-title")?.textContent?.trim()).toBe("Processor");

    // A second consecutive edit (Target) must also keep the row expanded.
    const targetInput = rows(el)[0].querySelector<HaInputLike>('ha-input[label="Target"]');
    expect(targetInput).not.toBeNull();
    targetInput!.value = "200";
    targetInput!.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    await el.updateComplete;

    expect(isRowExpanded(rows(el)[0])).toBe(true);
    const updatedItems = el.widget.options?.items as ProgressItem[];
    expect(updatedItems[0]).toMatchObject({ label: "Processor", target: 200 });
  });

  it("expands a newly added row without expanding existing collapsed rows", async () => {
    const el = await mountOptions([
      { entity_id: "sensor.cpu", label: "CPU", target: 100 },
    ]);

    expect(rows(el)).toHaveLength(1);
    expect(isRowExpanded(rows(el)[0])).toBe(false);

    const addBtn = el.renderRoot.querySelector<HTMLElement>(".array > ha-button");
    expect(addBtn).not.toBeNull();
    addBtn!.click();
    await el.updateComplete;

    expect(rows(el)).toHaveLength(2);
    expect(isRowExpanded(rows(el)[0])).toBe(false);
    expect(isRowExpanded(rows(el)[1])).toBe(true);
  });

  it("cleanly removes a row without expanding a remaining sibling", async () => {
    const el = await mountOptions([
      { entity_id: "sensor.cpu", label: "CPU", target: 100 },
      { entity_id: "sensor.mem", label: "Memory", target: 100 },
    ]);

    // Expand the first row, then remove it.
    rows(el)[0].querySelector<HTMLButtonElement>(".array-item-header > button")!.click();
    await el.updateComplete;
    expect(isRowExpanded(rows(el)[0])).toBe(true);

    const removeBtn = rows(el)[0].querySelector<HTMLElement>('ha-icon-button[label="Remove"]');
    expect(removeBtn).not.toBeNull();
    removeBtn!.click();
    await el.updateComplete;

    expect(rows(el)).toHaveLength(1);
    expect(rows(el)[0].querySelector(".array-item-title")?.textContent?.trim()).toBe("Memory");
    expect(isRowExpanded(rows(el)[0])).toBe(false);
  });
});
