/**
 * The interactive layer over the editor's preview: the slot hit targets,
 * drag-one-cell-onto-another to swap, the split pill and the merge chips, the
 * divider drag with its live size readout, and the hint bar naming the action.
 *
 * Hover and drag are transient and stay here, so a pointer moving across the
 * screen never re-renders the editor's inspector. What only the editor knows —
 * the draft, the selected slot, the undo stack, the backend render — leaves as
 * CustomEvents: ``select-slot``, ``swap-slots``, ``split-slot``,
 * ``merge-slots``, ``resize-preview`` (stage geometry only) and
 * ``resize-commit`` (undo snapshot + a render).
 */
import { LitElement, css, html, nothing, type PropertyValues } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { Rect, ViewConfig, ViewOverrides } from "../types";
import { widgetAt } from "../view-ops";
import {
  MAX_CUSTOM_SLOTS,
  MIN_CELL_HEIGHT,
  MIN_CELL_WIDTH,
  canSplitHorizontal,
  canSplitVertical,
  findDividers,
  moveDivider,
  type Divider,
} from "../custom-layout";
import { insetCustomRects } from "../layout-rects";
import { cellSeverity, type CellProblem } from "../preview-problems";
import { plural } from "../format";
import { mdi, shared } from "../styles";
import type { GmScreen } from "./gm-screen";

/** What the overlay asks the editor to do. */
export interface OverlayEvents {
  "select-slot": { slot: number };
  "swap-slots": { from: number; to: number };
  "split-slot": { slot: number; axis: "h" | "v"; parts: 2 | 3 };
  "merge-slots": { keep: number; drop: number };
  /** A divider moved: follow it, without an undo step or a backend render. */
  "resize-preview": { view: ViewConfig };
  /** The drag ended somewhere new: record ``before`` and render ``view``. */
  "resize-commit": { view: ViewConfig; before: ViewConfig };
}

@customElement("gm-layout-overlay")
export class GmLayoutOverlay extends LitElement {
  /** The draft on screen: which cells hold a widget, and the layout's cells. */
  @property({ attribute: false }) draft!: ViewConfig;
  /** The layout's cells, before the preview's own geometry. */
  @property({ attribute: false }) logicalRects: Rect[] = [];
  /** The cells the hit targets sit on, as fractions of the screen. */
  @property({ attribute: false }) rects: Rect[] = [];
  /** Each cell's aria-label ("Slot 3: Entity, Front door"). */
  @property({ attribute: false }) slotNames: string[] = [];
  /** What the last preview found wrong with each cell. */
  @property({ attribute: false }) problems: Map<number, CellProblem[]> = new Map();
  /** The selected display's slot overrides: a dot on each customized cell. */
  @property({ attribute: false }) overrides: ViewOverrides = {};
  /** The selected cell. */
  @property({ attribute: false }) selected = 0;
  @property({ attribute: false }) count = 1;
  /** Set while editing one display's overrides: cells then only select. */
  @property({ attribute: false }) selectedDeviceId: string | null = null;
  @property({ attribute: false }) selectedDeviceName = "";
  /** The display's pixels, for the split guardrails and the size readout. */
  @property({ attribute: false }) previewWidth = 240;
  @property({ attribute: false }) previewHeight = 240;

  /** The cell a pointer drag is swapping (HTML5 drag and drop). */
  @state() private _dragFrom: number | null = null;
  @state() private _activeDragDiv: Divider | null = null;
  /** The view mid divider-drag: its cells are what the hit targets follow. */
  @state() private _live: ViewConfig | null = null;
  @state() private _hoveredDiv: Divider | null = null;
  @state() private _hoveredSlot: number | null = null;
  @state() private _hoveredSeam: string | null = null;
  @state() private _splitPreview: { slot: number; axis: "h" | "v"; parts: 2 | 3 } | null = null;
  @state() private _mergePreview: [number, number] | null = null;
  @state() private _disabledSplitHint: string | null = null;
  /** Removes the divider drag's window listeners (also on unmount mid-drag). */
  private _stopDrag?: () => void;

  willUpdate(changed: PropertyValues): void {
    // A new draft (a split, a merge, an undo) invalidates any hover/preview
    // state anchored to the old slots or dividers (e.g. a deleted merge divider
    // never fires mouseleave).
    if (changed.has("draft")) {
      this._splitPreview = null;
      this._mergePreview = null;
      this._hoveredDiv = null;
      this._hoveredSeam = null;
      this._disabledSplitHint = null;
      if (this._hoveredSlot !== null && this._hoveredSlot >= this.count) {
        this._hoveredSlot = null;
      }
    }
  }

  disconnectedCallback(): void {
    this._stopDrag?.();
    super.disconnectedCallback();
  }

  updated(): void {
    // gm-screen dims the picture while a split, merge or resize is previewed.
    // Set imperatively: the editor stays out of it, so hovering costs it
    // nothing.
    const screen = this.closest<GmScreen>("gm-screen");
    if (screen) screen.dim = this._previewing;
  }

  private get _previewing(): boolean {
    return Boolean(this._activeDragDiv || this._hoveredDiv || this._splitPreview || this._mergePreview);
  }

  /** The cells the hit targets sit on: the live ones mid divider-drag. */
  private get _visual(): Rect[] {
    const live = this._live;
    if (live && live.layout === "custom" && live.custom_slots?.length) {
      return insetCustomRects(
        live.custom_slots.slice(0, this.count),
        this.previewWidth,
        this.previewHeight
      );
    }
    return this.rects;
  }

  private _emit<K extends keyof OverlayEvents>(type: K, detail: OverlayEvents[K]): void {
    this.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
  }

  private _clearHover(): void {
    this._hoveredSlot = null;
    this._hoveredSeam = null;
    this._hoveredDiv = null;
    this._splitPreview = null;
    this._mergePreview = null;
    this._disabledSplitHint = null;
  }

  private _overlayKeys(event: KeyboardEvent): void {
    const delta = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (delta === undefined) return;
    event.preventDefault();
    const next = (this.selected + delta + this.count) % this.count;
    this._emit("select-slot", { slot: next });
    this.updateComplete.then(() =>
      this.renderRoot.querySelectorAll<HTMLElement>(".slot-hit")[next]?.focus()
    );
  }

  private _startDividerDrag(event: PointerEvent, divider: Divider): void {
    event.stopPropagation();
    event.preventDefault();
    const overlay = this.renderRoot.querySelector<HTMLElement>(".overlay");
    if (!overlay) return;
    const before = this.draft;
    let live = before;
    let rects = this.logicalRects;
    let current: Divider = { ...divider };
    let movedAny = false;
    this._activeDragDiv = current;
    // The overlay doesn't move while the pointer is down: measure it once.
    const box = overlay.getBoundingClientRect();

    const onMove = (ev: PointerEvent) => {
      const frac =
        divider.axis === "v"
          ? (ev.clientX - box.left) / box.width
          : (ev.clientY - box.top) / box.height;
      const { view, pos } = moveDivider(
        live,
        rects,
        current,
        frac,
        this.previewWidth,
        this.previewHeight
      );
      if (pos !== current.pos && view.custom_slots) {
        movedAny = true;
        live = view;
        rects = view.custom_slots;
        current = { ...current, pos };
        this._live = live;
        this._activeDragDiv = current;
        this._emit("resize-preview", { view });
      }
    };

    const onUp = () => {
      this._stopDrag = undefined;
      this._activeDragDiv = null;
      this._live = null;
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
      if (movedAny) this._emit("resize-commit", { view: live, before });
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
    this._stopDrag = onUp;
  }

  render() {
    const visual = this._visual;
    const previewing = this._previewing;
    return html`
      <div
        class="overlay ${previewing ? "previewing" : ""} ${this._hoveredSlot !== null &&
        this._hoveredSlot !== this.selected
          ? "hovering-other"
          : ""}"
        role="listbox"
        aria-label="Slots"
        @keydown=${this._overlayKeys}
        @mouseleave=${this._clearHover}
      >
        ${visual.map(([x, y, w, h], slot) => this._renderHit(slot, x, y, w, h))}
        ${this._renderControls()}
      </div>
    `;
  }

  private _renderHit(slot: number, x: number, y: number, w: number, h: number) {
    const widget = widgetAt(this.draft, slot);
    const selected = slot === this.selected;
    const editable = !this.selectedDeviceId;
    const found = this.problems.get(slot) ?? [];
    const severity = cellSeverity(found);
    const name = this.slotNames[slot];
    return html`<button
      class="slot-hit ${selected ? "selected" : ""} ${widget?.type ? "" : "empty"} ${this._dragFrom !== null &&
      this._dragFrom !== slot
        ? "drop"
        : ""}"
      style="left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%"
      role="option"
      aria-selected=${selected ? "true" : "false"}
      aria-label=${severity ? `${name}, ${plural(found.length, "problem")}` : name}
      title=${severity ? found.map((p) => p.text).join("\n") : nothing}
      tabindex=${selected ? 0 : -1}
      draggable=${widget?.type && editable ? "true" : "false"}
      @mouseenter=${() => {
        this._hoveredSlot = slot;
        this._hoveredDiv = null;
        this._hoveredSeam = null;
        this._mergePreview = null;
        this._disabledSplitHint = null;
      }}
      @click=${() => this._emit("select-slot", { slot })}
      @dragstart=${(e: DragEvent) => {
        if (!editable) return;
        this._dragFrom = slot;
        e.dataTransfer?.setData("text/plain", String(slot));
      }}
      @dragend=${() => (this._dragFrom = null)}
      @dragover=${(e: DragEvent) => e.preventDefault()}
      @drop=${(e: DragEvent) => {
        e.preventDefault();
        if (editable && this._dragFrom !== null && this._dragFrom !== slot) {
          this._emit("swap-slots", { from: this._dragFrom, to: slot });
        }
        this._dragFrom = null;
      }}
    >
      ${widget?.type ? nothing : html`<ha-svg-icon .path=${mdi.plus}></ha-svg-icon>`}
      ${this.overrides[String(slot)]
        ? html`<span
            class="slot-override-dot"
            title="Customized for ${this.selectedDeviceName || "this display"}"
          ></span>`
        : nothing}
      ${severity
        ? html`<span class="slot-problem ${severity}" aria-hidden="true"
            ><ha-icon
              .icon=${severity === "warning" ? "mdi:exclamation-thick" : "mdi:information-variant"}
            ></ha-icon
          ></span>`
        : nothing}
    </button>`;
  }

  /** Split pills, merge chips, dividers, ghost boxes and the hint bar. */
  private _renderControls() {
    if (this.selectedDeviceId) return nothing;
    const visual = this._visual;
    const logical = this.logicalRects;
    const cellDivs = findDividers(logical, "cell");
    const alignedDivs = findDividers(logical, "aligned").filter(
      (d) => d.before.length > 1 || d.after.length > 1
    );
    const divStyle = (d: Divider) =>
      d.axis === "v"
        ? `left:${d.pos * 100}%;top:${d.span[0] * 100}%;height:${(d.span[1] - d.span[0]) * 100}%`
        : `top:${d.pos * 100}%;left:${d.span[0] * 100}%;width:${(d.span[1] - d.span[0]) * 100}%`;

    // Floating split pill on the hovered (or selected) cell
    const pillSlot = this._hoveredSlot ?? this.selected;
    const selRect = visual[pillSlot];
    const logRect = logical[pillSlot];
    const cellPxW = logRect ? Math.round(logRect[2] * this.previewWidth) : 0;
    const cellPxH = logRect ? Math.round(logRect[3] * this.previewHeight) : 0;
    const atMax = logical.length >= MAX_CUSTOM_SLOTS;
    const canH2 = canSplitHorizontal(logical, pillSlot, this.previewWidth, 2);
    const canH3 = canSplitHorizontal(logical, pillSlot, this.previewWidth, 3);
    const canV2 = canSplitVertical(logical, pillSlot, this.previewHeight, 2);
    const canV3 = canSplitVertical(logical, pillSlot, this.previewHeight, 3);
    const h2Reason = atMax
      ? `Maximum ${MAX_CUSTOM_SLOTS} cells reached`
      : `Too narrow to split (${cellPxW}px wide; needs ≥${MIN_CELL_WIDTH * 2}px)`;
    const v2Reason = atMax
      ? `Maximum ${MAX_CUSTOM_SLOTS} cells reached`
      : `Too short to split (${cellPxH}px tall; needs ≥${MIN_CELL_HEIGHT * 2}px)`;

    // Ghost preview for split hover: 2 (or 3) dashed child boxes with gap
    const sp = this._splitPreview;
    const spRect = sp ? visual[sp.slot] : null;
    const gapX = 4 / (this.previewWidth || 240);
    const gapY = 4 / (this.previewHeight || 240);
    const splitBoxes =
      sp && spRect
        ? Array.from({ length: sp.parts }, (_, i) => {
            const start = i / sp.parts;
            const end = (i + 1) / sp.parts;
            if (sp.axis === "h") {
              const x1 = spRect[0] + spRect[2] * start + (i > 0 ? gapX : 0);
              const x2 = spRect[0] + spRect[2] * end - (i < sp.parts - 1 ? gapX : 0);
              return `left:${x1 * 100}%;top:${spRect[1] * 100}%;width:${Math.max(0.01, x2 - x1) * 100}%;height:${spRect[3] * 100}%`;
            }
            const y1 = spRect[1] + spRect[3] * start + (i > 0 ? gapY : 0);
            const y2 = spRect[1] + spRect[3] * end - (i < sp.parts - 1 ? gapY : 0);
            return `left:${spRect[0] * 100}%;top:${y1 * 100}%;width:${spRect[2] * 100}%;height:${Math.max(0.01, y2 - y1) * 100}%`;
          })
        : [];

    // Ghost preview for merge hover
    const mp = this._mergePreview;
    let mergeBoxStyle = "";
    if (mp && visual[mp[0]] && visual[mp[1]]) {
      const a = visual[mp[0]];
      const b = visual[mp[1]];
      const mx1 = Math.min(a[0], b[0]);
      const my1 = Math.min(a[1], b[1]);
      const mx2 = Math.max(a[0] + a[2], b[0] + b[2]);
      const my2 = Math.max(a[1] + a[3], b[1] + b[3]);
      mergeBoxStyle = `left:${mx1 * 100}%;top:${my1 * 100}%;width:${(mx2 - mx1) * 100}%;height:${(my2 - my1) * 100}%`;
    }

    // Ghost preview for resize hover/drag: 2 dashed group boxes (before & after the seam)
    const activeDiv = !mp && !sp ? (this._activeDragDiv ?? this._hoveredDiv) : null;
    const groupBox = (indices: number[]) => {
      const rs = indices.map((i) => visual[i]).filter(Boolean);
      if (!rs.length) return null;
      const gx1 = Math.min(...rs.map((r) => r[0]));
      const gy1 = Math.min(...rs.map((r) => r[1]));
      const gx2 = Math.max(...rs.map((r) => r[0] + r[2]));
      const gy2 = Math.max(...rs.map((r) => r[1] + r[3]));
      const wPx = Math.round((gx2 - gx1) * this.previewWidth);
      const hPx = Math.round((gy2 - gy1) * this.previewHeight);
      return {
        style: `left:${gx1 * 100}%;top:${gy1 * 100}%;width:${(gx2 - gx1) * 100}%;height:${(gy2 - gy1) * 100}%`,
        dim: `${wPx}×${hPx}`,
      };
    };
    const resizeBoxes = activeDiv
      ? [groupBox(activeDiv.before), groupBox(activeDiv.after)].filter(
          (b): b is { style: string; dim: string } => b !== null
        )
      : [];

    let actionHint: { text: string; disabled?: boolean } | null = null;
    if (!this._activeDragDiv) {
      if (this._mergePreview) {
        actionHint = { text: "Click to merge these two cells" };
      } else if (this._splitPreview) {
        actionHint = {
          text: `Click to split into ${this._splitPreview.parts} ${
            this._splitPreview.axis === "h" ? "columns" : "rows"
          }`,
        };
      } else if (this._disabledSplitHint) {
        actionHint = { text: this._disabledSplitHint, disabled: true };
      } else if (this._hoveredDiv) {
        const isFull = this._hoveredDiv.before.length > 1 || this._hoveredDiv.after.length > 1;
        actionHint = {
          text: isFull ? "Drag to resize entire seam" : "Drag to resize this cell edge",
        };
      }
    }

    return html`
      ${sp ? splitBoxes.map((s) => html`<div class="ghost-merge-box" style=${s}></div>`) : nothing}
      ${mergeBoxStyle ? html`<div class="ghost-merge-box" style=${mergeBoxStyle}></div>` : nothing}
      ${resizeBoxes.map(
        (box) => html`<div class="ghost-merge-box" style=${box.style}>
          ${this._activeDragDiv ? html`<span class="resize-dim">${box.dim}</span>` : nothing}
        </div>`
      )}
      ${this._activeDragDiv
        ? html`<div
            class="layout-divider dragging ${this._activeDragDiv.axis}"
            style=${divStyle(this._activeDragDiv)}
          ></div>`
        : nothing}
      ${selRect && !this._activeDragDiv && !this._hoveredDiv
        ? html`<div
            class="cell-split-pill"
            style="left:${(selRect[0] + selRect[2]) * 100}%;top:${selRect[1] * 100}%"
            @pointerdown=${(e: Event) => e.stopPropagation()}
          >
            ${this._splitPill("h", pillSlot, canH2, canH3, h2Reason)} ${this._splitPill(
              "v",
              pillSlot,
              canV2,
              canV3,
              v2Reason
            )}
          </div>`
        : nothing}
      ${cellDivs.map((div) => this._renderCellDivider(div, cellDivs, divStyle(div)))}
      ${alignedDivs.map((div) => this._renderSeamDivider(div, cellDivs, divStyle(div)))}
      ${actionHint
        ? html`<div
            class="action-hint ${actionHint.disabled ? "disabled" : ""}"
            role="status"
            aria-live="polite"
          >
            ${actionHint.text}
          </div>`
        : nothing}
    `;
  }

  /** The four split buttons of the pill: 2 and 3 columns, 2 and 3 rows. */
  private _splitPill(
    axis: "h" | "v",
    slot: number,
    canTwo: boolean,
    canThree: boolean,
    reason: string
  ) {
    const columns = axis === "h";
    const glyph = columns ? "⬌" : "⬍";
    return html`<button
      type="button"
      class="reset pill-icon ${canTwo ? "" : "disabled"}"
      aria-disabled=${canTwo ? "false" : "true"}
      aria-label=${canTwo
        ? `Split into 2 ${columns ? "columns" : "rows"}`
        : reason}
      @mouseenter=${() => {
        if (canTwo) {
          this._disabledSplitHint = null;
          this._splitPreview = { slot, axis, parts: 2 };
        } else {
          this._disabledSplitHint = reason;
        }
      }}
      @mouseleave=${() => {
        this._splitPreview = null;
        this._disabledSplitHint = null;
      }}
      @click=${() => {
        if (canTwo) this._emit("split-slot", { slot, axis, parts: 2 });
      }}
    >
      Split ${glyph}
    </button>
    ${canThree
      ? html`<button
          type="button"
          class="reset pill-icon"
          aria-label="Split into 3 ${columns ? "columns" : "rows"}"
          @mouseenter=${() => {
            this._disabledSplitHint = null;
            this._splitPreview = { slot, axis, parts: 3 };
          }}
          @mouseleave=${() => (this._splitPreview = null)}
          @click=${() => this._emit("split-slot", { slot, axis, parts: 3 })}
        >
          3${glyph}
        </button>`
      : nothing}`;
  }

  /** A divider between two cells that don't share an edge with a third. */
  private _renderCellDivider(div: Divider, cellDivs: Divider[], style: string) {
    const seamKey = `${div.axis}:${Math.round(div.pos * 100)}`;
    const mergingThis =
      this._mergePreview !== null &&
      this._mergePreview[0] === div.before[0] &&
      this._mergePreview[1] === div.after[0];
    const hintVisible = this._hoveredSeam === seamKey;
    return html`<div
      class="layout-divider ${div.axis} ${hintVisible ? "seam-hint" : ""} ${mergingThis
        ? "merging-hide-line"
        : ""}"
      style=${style}
      role="separator"
      aria-orientation=${div.axis === "v" ? "vertical" : "horizontal"}
      aria-label="Drag to resize this cell edge"
      @mouseenter=${() => {
        this._hoveredSeam = seamKey;
        this._hoveredDiv = div;
      }}
      @mouseleave=${() => {
        this._hoveredDiv = null;
        this._mergePreview = null;
        if (this._hoveredSeam === seamKey) this._hoveredSeam = null;
      }}
      @pointerdown=${(e: PointerEvent) => this._startDividerDrag(e, div)}
    >
      <button
        type="button"
        class="reset merge-chip"
        aria-label="Merge these two cells"
        @pointerdown=${(e: Event) => e.stopPropagation()}
        @mouseenter=${() => (this._mergePreview = [div.before[0], div.after[0]])}
        @mouseleave=${() => (this._mergePreview = null)}
        @click=${(e: Event) => {
          e.stopPropagation();
          this._emit("merge-slots", { keep: div.before[0], drop: div.after[0] });
        }}
      >
        ${div.axis === "v" ? "⇄" : "⇅"}
      </button>
    </div>`;
  }

  /** A divider shared by a whole seam of cells. */
  private _renderSeamDivider(div: Divider, cellDivs: Divider[], style: string) {
    const seamKey = `${div.axis}:${Math.round(div.pos * 100)}`;
    const hasCellPairs = cellDivs.some(
      (c) => c.axis === div.axis && Math.abs(c.pos - div.pos) < 0.015
    );
    const activeSeam = this._hoveredSeam === seamKey;
    const hintVisible = hasCellPairs && activeSeam;
    return html`<div class="layout-divider full-seam ${div.axis} ${activeSeam ? "active-seam" : ""}" style=${style}>
      <div
        class="junction-hit ${div.axis} ${hasCellPairs ? "" : "full"} ${hintVisible ? "hint" : ""}"
        role="separator"
        aria-orientation=${div.axis === "v" ? "vertical" : "horizontal"}
        aria-label="Drag to resize entire seam"
        @mouseenter=${() => {
          this._hoveredSeam = seamKey;
          this._hoveredDiv = div;
        }}
        @mouseleave=${() => {
          this._hoveredDiv = null;
          if (this._hoveredSeam === seamKey) this._hoveredSeam = null;
        }}
        @pointerdown=${(e: PointerEvent) => this._startDividerDrag(e, div)}
      >
        ${hasCellPairs
          ? html`<span class="seam-chip" aria-hidden="true"
              >${div.axis === "v" ? "⇔" : "⇕"}</span
            >`
          : nothing}
      </div>
    </div>`;
  }

  static styles = [
    shared,
    css`
      :host {
        display: block;
      }
      .overlay {
        position: absolute;
        inset: 0;
      }
      .slot-hit {
        position: absolute;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 0;
        margin: 0;
        border: 0;
        border-radius: 6px;
        background: transparent;
        cursor: pointer;
        color: rgba(255, 255, 255, 0.85);
        --mdc-icon-size: 28px;
        transition: box-shadow 0.12s, background 0.12s;
      }
      .slot-hit:hover {
        box-shadow: inset 0 0 0 2px rgba(255, 255, 255, 0.55);
      }
      .slot-hit.empty {
        box-shadow: inset 0 0 0 2px rgba(255, 255, 255, 0.28);
        background-image: linear-gradient(rgba(255, 255, 255, 0.06), rgba(255, 255, 255, 0.06));
        outline: 1px dashed rgba(255, 255, 255, 0.45);
        outline-offset: -5px;
      }
      .slot-hit.selected {
        box-shadow:
          inset 0 0 0 3px var(--primary-color),
          0 0 0 1px rgba(0, 0, 0, 0.4);
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12);
      }
      .slot-hit.drop {
        box-shadow: inset 0 0 0 2px var(--accent-color, var(--primary-color));
      }
      .slot-hit:focus-visible {
        outline: 2px solid #fff;
        outline-offset: -6px;
      }
      /* A cell with a problem: a badge in its corner, over the picture. */
      .slot-problem {
        position: absolute;
        top: 5px;
        right: 5px;
        display: flex;
        align-items: center;
        justify-content: center;
        width: 18px;
        height: 18px;
        border-radius: 50%;
        box-shadow: 0 0 0 1.5px rgba(0, 0, 0, 0.6);
        pointer-events: none;
        --mdc-icon-size: 14px;
      }
      .slot-problem.warning {
        background: var(--warning-color, #ffa600);
        color: rgba(0, 0, 0, 0.87);
      }
      .slot-problem.info {
        background: var(--info-color, #039be5);
        color: #fff;
      }
      .slot-override-dot {
        position: absolute;
        bottom: 6px;
        left: 6px;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--primary-color);
        box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.7);
        pointer-events: none;
      }
      .layout-divider {
        position: absolute;
        z-index: 6;
        display: flex;
        align-items: center;
        justify-content: center;
        touch-action: none;
      }
      .layout-divider.v {
        width: 14px;
        margin-left: -7px;
        cursor: col-resize;
      }
      .layout-divider.h {
        height: 14px;
        margin-top: -7px;
        cursor: row-resize;
      }
      .layout-divider.full-seam {
        pointer-events: none;
        z-index: 7;
      }
      .layout-divider.full-seam.active-seam {
        z-index: 9;
      }
      .junction-hit {
        pointer-events: auto;
        position: absolute;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .seam-chip {
        width: 22px;
        height: 22px;
        border-radius: 999px;
        background: rgba(18, 22, 30, 0.88);
        border: 1px solid rgba(255, 255, 255, 0.35);
        color: rgba(255, 255, 255, 0.85);
        font-size: 11px;
        line-height: 20px;
        text-align: center;
        opacity: 0;
        transform: scale(0.85);
        transition: opacity 0.14s ease, transform 0.14s ease, background 0.14s ease,
          border-color 0.14s ease;
        pointer-events: none;
      }
      .junction-hit.hint .seam-chip {
        opacity: 0.75;
        transform: scale(0.95);
      }
      .junction-hit:hover .seam-chip {
        opacity: 1;
        transform: scale(1);
        background: var(--primary-color);
        border-color: var(--primary-color);
        color: #fff;
      }
      .junction-hit.v {
        width: 14px;
        height: max(33.33%, 44px);
        cursor: col-resize;
      }
      .junction-hit.h {
        height: 14px;
        width: max(33.33%, 44px);
        cursor: row-resize;
      }
      .junction-hit.v.full {
        height: 100%;
      }
      .junction-hit.h.full {
        width: 100%;
      }
      .layout-divider::after {
        content: "";
        border-radius: 99px;
        background: var(--primary-color);
        opacity: 0;
        transition: opacity 0.12s ease;
      }
      .layout-divider.v::after {
        width: 2px;
        height: calc(100% - 8px);
      }
      .layout-divider.h::after {
        height: 2px;
        width: calc(100% - 8px);
      }
      .layout-divider:hover::after,
      .layout-divider.dragging::after {
        opacity: 1;
      }
      .layout-divider.merging-hide-line::after {
        opacity: 0;
      }
      .layout-divider.seam-hint .merge-chip {
        opacity: 0.7;
        transform: scale(0.92);
      }
      .layout-divider.dragging {
        pointer-events: none;
        z-index: 10;
      }
      .overlay.hovering-other:not(.previewing) .slot-hit.selected:not(.empty) {
        background: transparent;
        box-shadow: none;
      }
      .overlay.hovering-other:not(.previewing) .slot-hit.selected.empty {
        background-color: transparent;
        box-shadow: inset 0 0 0 2px rgba(255, 255, 255, 0.28);
      }
      .overlay.previewing .slot-hit.selected,
      .overlay.previewing .slot-hit.empty,
      .overlay.previewing .slot-hit:hover {
        border-color: transparent;
        background: transparent;
        background-image: none;
        box-shadow: none;
        outline: none;
      }
      .overlay.previewing .slot-hit.empty ha-svg-icon {
        opacity: 0.45;
      }
      .resize-dim {
        position: absolute;
        bottom: 4px;
        right: 6px;
        padding: 1px 5px;
        border-radius: 4px;
        background: rgba(0, 0, 0, 0.78);
        color: #fff;
        font-size: 10px;
        font-variant-numeric: tabular-nums;
        pointer-events: none;
      }
      .merge-chip {
        position: absolute;
        z-index: 8;
        width: 22px;
        height: 22px;
        border-radius: 999px;
        background: rgba(18, 22, 30, 0.92);
        border: 1px solid var(--primary-color);
        color: #fff;
        font-size: 11px;
        line-height: 20px;
        text-align: center;
        cursor: pointer;
        opacity: 0;
        transform: scale(0.85);
        transition: opacity 0.12s ease, transform 0.12s ease, background 0.12s ease;
        pointer-events: none;
      }
      .layout-divider:hover .merge-chip,
      .layout-divider:focus-within .merge-chip {
        opacity: 1;
        transform: scale(1);
        pointer-events: auto;
      }
      .merge-chip:hover {
        background: var(--primary-color);
      }
      .cell-split-pill {
        position: absolute;
        z-index: 9;
        transform: translate(calc(-100% - 6px), 6px);
        display: inline-flex;
        gap: 2px;
        padding: 2px;
        border-radius: 7px;
        background: rgba(16, 20, 28, 0.88);
        border: 1px solid rgba(255, 255, 255, 0.18);
        backdrop-filter: blur(6px);
        opacity: 0;
        transition: opacity 0.14s ease;
      }
      .overlay:hover .cell-split-pill,
      .cell-split-pill:focus-within {
        opacity: 1;
      }
      /* A touchscreen has no hover to reveal these with, and a keyboard has
         no pointer: show them when either is what's driving. */
      @media (hover: none) {
        .cell-split-pill,
        .merge-chip {
          opacity: 1;
          transform: scale(1);
          pointer-events: auto;
        }
      }
      .pill-icon {
        position: relative;
        padding: 2px 6px;
        border-radius: 5px;
        font-size: 11px;
        line-height: 16px;
        color: rgba(255, 255, 255, 0.9);
        cursor: pointer;
      }
      .pill-icon:hover:not(.disabled) {
        background: var(--primary-color);
        color: #fff;
      }
      .pill-icon.disabled {
        opacity: 0.45;
        cursor: not-allowed;
      }
      .action-hint {
        position: absolute;
        left: 50%;
        bottom: 10px;
        transform: translateX(-50%);
        z-index: 15;
        max-width: calc(100% - 20px);
        padding: 5px 12px;
        border-radius: 999px;
        background: rgba(14, 17, 23, 0.9);
        border: 1px solid rgba(255, 255, 255, 0.16);
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.5);
        backdrop-filter: blur(8px);
        color: rgba(255, 255, 255, 0.94);
        font-size: 12px;
        font-weight: 500;
        line-height: 16px;
        letter-spacing: 0.01em;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        pointer-events: none;
        animation: hint-in 0.12s ease-out;
      }
      .action-hint.disabled {
        border-color: rgba(255, 166, 0, 0.45);
        color: #ffd180;
      }
      @keyframes hint-in {
        from {
          opacity: 0;
          transform: translate(-50%, 4px);
        }
        to {
          opacity: 1;
          transform: translate(-50%, 0);
        }
      }
      .ghost-merge-box {
        position: absolute;
        box-sizing: border-box;
        z-index: 5;
        pointer-events: none;
        border-radius: 6px;
        border: 2px dashed var(--primary-color);
        background: rgba(56, 189, 248, 0.16);
      }
    `,
  ];
}

declare global {
  interface HTMLElementTagNameMap {
    "gm-layout-overlay": GmLayoutOverlay;
  }
}