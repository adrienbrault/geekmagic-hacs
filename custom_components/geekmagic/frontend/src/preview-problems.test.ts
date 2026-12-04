import { describe, expect, it } from "vitest";
import { cellProblems, cellSeverity, describeProblem } from "./preview-problems";
import type { PreviewProblem, WidgetTypeSchema } from "./types";

const gauge: WidgetTypeSchema = {
  name: "Gauge",
  needs_entity: true,
  options: [
    { key: "style", type: "select", label: "Style", options: ["bar", "ring", "arc"] },
    { key: "precision", type: "number", label: "Decimal Places", min: 0, max: 5 },
  ],
};

const problem = (kind: string, fields: Partial<PreviewProblem> = {}): PreviewProblem => ({
  slot: 0,
  kind,
  message: `the ${kind} message`,
  ...fields,
});

const text = (p: PreviewProblem, context = {}) => describeProblem(p, context)?.text;

describe("describeProblem", () => {
  it("names the text a cell cuts off, and by how much when measured", () => {
    expect(text(problem("text_overflow", { texts: ["Partly cloudy", "Rain"], px: [23, 4] }))).toBe(
      "Text runs off the side of the cell: “Partly cloudy” (23px over), “Rain” (4px over)"
    );
    expect(text(problem("text_cut", { texts: ["Line 7"], px: [12] }))).toBe(
      "Text is cut off at the top or bottom of the cell: “Line 7” (12px over)"
    );
    expect(text(problem("text_ellipsis", { texts: ["Living room temperature"] }))).toBe(
      "Text doesn't fit even at the smallest size, so the display cuts it short: “Living room temperature”"
    );
  });

  it("uses the entity's name and the widget's, when known", () => {
    const context = { schema: gauge, entityName: (id: string) => (id === "binary_sensor.door" ? "Door" : undefined) };
    const notNumber = problem("not_numeric", { entity_id: "binary_sensor.door", state: "off", widget: "gauge" });
    expect(text(notNumber, context)).toBe("Gauge needs a number, but Door is “off”.");
    expect(text(notNumber)).toBe("Gauge needs a number, but binary_sensor.door is “off”.");
    expect(text(problem("entity_missing", { entity_id: "sensor.attic" }), context)).toBe(
      "sensor.attic doesn't exist."
    );
  });

  it("calls an unavailable entity information, not a mistake in the view", () => {
    const shown = describeProblem(problem("entity_unavailable", { entity_id: "sensor.x", state: "unavailable" }));
    expect(shown).toEqual({ severity: "info", text: "sensor.x is unavailable." });
  });

  it("names options by their label in the panel", () => {
    const context = { schema: gauge };
    expect(text(problem("option_value", { option: "style", value: "dial" }), context)).toBe(
      "Style: “dial” isn't one of its choices."
    );
    expect(text(problem("option_not_number", { option: "precision", value: "2" }), context)).toBe(
      "Decimal Places: “2” isn't a number."
    );
    expect(text(problem("option_out_of_range", { option: "precision", value: 9, min: 0, max: 5 }), context)).toBe(
      "Decimal Places: 9 is outside 0 to 5."
    );
    expect(text(problem("option_out_of_range", { option: "size", value: 9, min: null, max: 5 }))).toBe(
      "size: 9 is above the maximum (5)."
    );
  });

  it("explains template problems in the panel's words", () => {
    expect(text(problem("template_names", { names: ["is_number", "value"] }))).toBe(
      "The template uses names that don't exist here: is_number, value. " +
        "Home Assistant's own template extensions aren't available in HTML widgets."
    );
    expect(text(problem("keyframes_still"))).toBe(
      "The template has @keyframes, but Animate is off: the display shows a still."
    );
  });

  it("shows the agents' wording for what a widget reported and kinds it doesn't know", () => {
    const failed = problem("render", { message: "template error: UndefinedError: 'x' is undefined" });
    expect(text(failed)).toBe("Template error: UndefinedError: 'x' is undefined.");
    const syntax = problem("template_error", { message: "template syntax error on line 1: unexpected '}'." });
    expect(text(syntax)).toBe("Template syntax error on line 1: unexpected '}'.");
    expect(text(problem("added_later", { message: "something new is wrong" }))).toBe(
      "Something new is wrong."
    );
  });

  it("says nothing the editor already shows or the person can't change", () => {
    for (const kind of ["empty", "html_empty", "unknown_option"]) {
      expect(describeProblem(problem(kind))).toBeNull();
    }
    // A slot saved before its type was picked is an empty cell, not a typo
    expect(describeProblem(problem("unknown_type", { type: "" }))).toBeNull();
    expect(text(problem("unknown_type", { type: "sparkle" }))).toBe(
      "There is no “sparkle” widget: the display leaves this cell empty."
    );
  });
});

describe("cellProblems", () => {
  it("groups by slot, warnings first, and drops what isn't shown", () => {
    const problems = [
      problem("entity_unavailable", { slot: 1, entity_id: "sensor.x", state: "unknown" }),
      problem("entity_missing", { slot: 1, entity_id: "sensor.y" }),
      problem("empty", { slot: 2 }),
      problem("text_ellipsis", { slot: 0, texts: ["Long"] }),
    ];
    const bySlot = cellProblems(problems);
    expect([...bySlot.keys()]).toEqual([1, 0]);
    expect(bySlot.get(1)?.map((p) => p.severity)).toEqual(["warning", "info"]);
    expect(bySlot.has(2)).toBe(false);
  });

  it("phrases each slot with its own widget", () => {
    const problems = [problem("option_value", { slot: 3, option: "style", value: "dial" })];
    const bySlot = cellProblems(problems, (slot) => (slot === 3 ? { schema: gauge } : {}));
    expect(bySlot.get(3)?.[0].text).toBe("Style: “dial” isn't one of its choices.");
  });

  it("is empty without problems (a render that wasn't checked)", () => {
    expect(cellProblems(undefined).size).toBe(0);
  });
});

describe("cellSeverity", () => {
  it("marks a cell by its most serious problem", () => {
    expect(cellSeverity(undefined)).toBeNull();
    expect(cellSeverity([])).toBeNull();
    expect(cellSeverity([{ severity: "info", text: "a" }])).toBe("info");
    expect(
      cellSeverity([
        { severity: "info", text: "a" },
        { severity: "warning", text: "b" },
      ])
    ).toBe("warning");
  });
});
