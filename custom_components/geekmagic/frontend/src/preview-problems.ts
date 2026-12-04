/**
 * What the editor tells a person about the preview's problems.
 *
 * The preview reports, by slot, what the AI tools report to agents
 * (backend: problems.py): each problem's kind, that kind's fields and the
 * agents' wording. Here each kind is phrased for a person, or left out
 * when the editor already shows it (an empty slot, an HTML widget not
 * written yet) or the person can't act on it (a stored option the panel
 * doesn't offer). A kind this module doesn't know shows the agents'
 * wording, so a new check reaches the panel without a change here.
 */
import type { PreviewProblem, WidgetTypeSchema } from "./types";

/** "warning": something to fix in the view; "info": the state of an entity. */
export type Severity = "warning" | "info";

export interface CellProblem {
  severity: Severity;
  text: string;
}

export interface ProblemContext {
  /** The schema of the widget in the problem's slot (option labels, its name). */
  schema?: WidgetTypeSchema;
  /** An entity's friendly name, when Home Assistant has one. */
  entityName?: (entityId: string) => string | undefined;
}

/** Kinds the editor leaves out (see the module comment). */
const HIDDEN = new Set(["empty", "html_empty", "unknown_option"]);

const quote = (text: unknown) => `“${String(text)}”`;

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** ``texts`` quoted, each with how far it runs past the edge when measured. */
function quotedTexts(problem: PreviewProblem): string {
  const texts = problem.texts ?? [];
  return texts
    .map((text, i) => {
      const px = problem.px?.[i];
      return px ? `${quote(text)} (${px}px over)` : quote(text);
    })
    .join(", ");
}

function optionLabel(problem: PreviewProblem, schema?: WidgetTypeSchema): string {
  const key = problem.option ?? "";
  return schema?.options.find((option) => option.key === key)?.label ?? key;
}

function range(min: number | null | undefined, max: number | null | undefined): string {
  if (min == null) return `above the maximum (${max})`;
  if (max == null) return `below the minimum (${min})`;
  return `outside ${min} to ${max}`;
}

/** What the editor says about one problem, or null when it says nothing. */
export function describeProblem(
  problem: PreviewProblem,
  context: ProblemContext = {}
): CellProblem | null {
  if (HIDDEN.has(problem.kind)) return null;
  const { schema } = context;
  const entity = (id = "") => context.entityName?.(id) ?? id;
  const warning = (text: string): CellProblem => ({ severity: "warning", text });
  switch (problem.kind) {
    // The quoted text ends the sentence: a long one is shortened with "…"
    case "text_overflow":
      return warning(`Text runs off the side of the cell: ${quotedTexts(problem)}`);
    case "text_cut":
      return warning(`Text is cut off at the top or bottom of the cell: ${quotedTexts(problem)}`);
    case "text_ellipsis":
      return warning(
        `Text doesn't fit even at the smallest size, so the display cuts it short: ${quotedTexts(problem)}`
      );
    case "template_names":
      return warning(
        `The template uses names that don't exist here: ${(problem.names ?? []).join(", ")}. ` +
          "Home Assistant's own template extensions aren't available in HTML widgets."
      );
    case "keyframes_still":
      return warning("The template has @keyframes, but Animate is off: the display shows a still.");
    case "entity_missing":
      return warning(`${problem.entity_id} doesn't exist.`);
    case "entity_unavailable":
      return { severity: "info", text: `${entity(problem.entity_id)} is ${problem.state}.` };
    case "not_numeric":
      return warning(
        `${schema?.name ?? capitalize(problem.widget ?? "This widget")} needs a number, ` +
          `but ${entity(problem.entity_id)} is ${quote(problem.state)}.`
      );
    case "option_value":
      return warning(`${optionLabel(problem, schema)}: ${quote(problem.value)} isn't one of its choices.`);
    case "option_not_number":
      return warning(`${optionLabel(problem, schema)}: ${quote(problem.value)} isn't a number.`);
    case "option_out_of_range":
      return warning(
        `${optionLabel(problem, schema)}: ${problem.value} is ${range(problem.min, problem.max)}.`
      );
    case "unknown_type":
      // A slot the panel saved before its type was picked is just empty
      if (!problem.type) return null;
      return warning(`There is no ${quote(problem.type)} widget: the display leaves this cell empty.`);
    case "invalid_options":
      return warning("This widget's settings can't be read: the cell shows an error.");
    default:
      // render (a widget that failed, a template error), template_error,
      // and kinds added later: the agents' wording reads fine
      return warning(`${capitalize(problem.message)}${/[.!?]$/.test(problem.message) ? "" : "."}`);
  }
}

/** The problems the editor shows, by slot: warnings first, each text once. */
export function cellProblems(
  problems: PreviewProblem[] | undefined,
  context: (slot: number) => ProblemContext = () => ({})
): Map<number, CellProblem[]> {
  const bySlot = new Map<number, CellProblem[]>();
  for (const problem of problems ?? []) {
    const shown = describeProblem(problem, context(problem.slot));
    if (!shown) continue;
    const list = bySlot.get(problem.slot) ?? [];
    if (!list.some((p) => p.text === shown.text)) list.push(shown);
    bySlot.set(problem.slot, list);
  }
  for (const list of bySlot.values()) {
    list.sort((a, b) => Number(a.severity === "info") - Number(b.severity === "info"));
  }
  return bySlot;
}

/** The marker a cell gets: its most serious problem's severity, if any. */
export function cellSeverity(list: CellProblem[] | undefined): Severity | null {
  if (!list?.length) return null;
  return list.some((p) => p.severity === "warning") ? "warning" : "info";
}
