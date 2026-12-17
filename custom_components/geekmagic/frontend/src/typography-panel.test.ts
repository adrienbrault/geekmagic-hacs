// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from "vitest";
import "./geekmagic-panel";
import type { GeekMagicPanel } from "./geekmagic-panel";
import type { HomeAssistant, MessageBase } from "./types";

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("Typography settings", () => {
  it("saves a global font and a separate theme override", async () => {
    const send = vi.fn(async (message: MessageBase) => {
      switch (message.type) {
        case "geekmagic/config":
          return {
            widget_types: {},
            layout_types: {},
            themes: { watchos: "watchOS", retro: "Retro" },
            fonts: { nunito: "Nunito", mono: "DejaVu Sans Mono", serif: "DejaVu Serif" },
            font_settings: { global: "theme", themes: {} },
          };
        case "geekmagic/views/list":
          return { views: [] };
        case "geekmagic/devices/list":
          return { devices: [] };
        case "geekmagic/fonts/set":
          return { settings: message.settings };
        default:
          throw new Error(`Unexpected message ${message.type}`);
      }
    });
    const panel = document.createElement("geekmagic-panel") as GeekMagicPanel;
    panel.hass = { connection: { sendMessagePromise: send }, states: {} } as unknown as HomeAssistant;
    document.body.appendChild(panel);
    await vi.waitFor(() => expect(panel.shadowRoot?.textContent).toContain("Typography"));
    const button = [...(panel.shadowRoot?.querySelectorAll("ha-button") ?? [])].find(
      (item) => item.textContent?.trim() === "Typography"
    );
    button?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await panel.updateComplete;
    const pick = async (index: number, value: string) => {
      const select = panel.shadowRoot?.querySelectorAll("select")[index];
      if (!select) throw new Error("Missing font selector");
      select.value = value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      await panel.updateComplete;
    };
    await pick(0, "mono");
    await pick(1, "retro");
    await pick(2, "serif");
    const save = [...(panel.shadowRoot?.querySelectorAll("ha-button") ?? [])].find(
      (item) => item.textContent?.trim() === "Save"
    );
    save?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await vi.waitFor(() =>
      expect(send).toHaveBeenCalledWith({
        type: "geekmagic/fonts/set",
        settings: { global: "mono", themes: { retro: "serif" } },
      })
    );
  });
});
