/**
 * The view editor: the device's screen on the left, an inspector on the
 * right. Click (or arrow-key to) a cell on the screen to edit its widget;
 * drag one cell onto another to swap them.
 *
 * Owns the draft, the saved snapshot (unsaved-changes detection), the
 * selected slot and the previews. Saving stays here and reports with a
 * toast; ``leave`` asks the shell to go back to the list.
 *
 * A view with animated widgets plays on its own: the still shows first,
 * then the GIF an unrotated device is sent, once the draft has settled
 * (``Autoplay``; a recently rendered draft plays from a small cache).
 *
 * Each still comes with what is wrong with each cell, as the AI tools
 * report it (``preview-problems``): a marker on the cell, the list in its
 * Slot tab, and the list as the cell's tooltip.
 */
import { LitElement, css, html, nothing, svg, type PropertyValues } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type {
  DeviceConfig,
  GeekMagicConfig,
  HomeAssistant,
  PreviewResponse,
  SlotOverride,
  ViewConfig,
  ViewOverrides,
  WidgetConfig,
  WidgetTypeSchema,
} from "../types";
import { GeekMagicApi, imageUrl, limited, pngUrl, type ViewDraft } from "../api";
import {
  AnimationCache,
  Autoplay,
  type AutoplayState,
  animationStatus,
  animationsOffOn,
  cacheable,
  renderKey,
} from "../animation-preview";
import { PreviewQueue, errorMessage, type PreviewState } from "../preview-queue";
import { cellProblems, cellSeverity, type CellProblem } from "../preview-problems";
import {
  clearSlot,
  cloneView,
  overflowWidgets,
  removeOverflow,
  setOption,
  setWidget,
  setWidgetType,
  swapSlots,
  widgetAt,
} from "../view-ops";
import {
  MAX_CUSTOM_SLOTS,
  MIN_CELL_HEIGHT,
  MIN_CELL_WIDTH,
  canSplitHorizontal,
  canSplitVertical,
  crampedDevices,
  findDividers,
  mergeSlots,
  moveDivider,
  normalizeBaseRects,
  splitSlot,
  type Divider,
} from "../custom-layout";
import type { Rect } from "../types";
import { kilobytes, plural, slotCount } from "../format";
import { previewCell, previewSize, previewUrl } from "../widget-previews";
import { everyMinute } from "../minute-timer";
import { resolveSelectedValue } from "../select-compat";
import { CATEGORY_COLORS, CATEGORY_TITLES, mdi, shared } from "../styles";
import "./gm-dialog";
import "./gm-menu";
import "./gm-screen";
import "./gm-widget-options";

type Tab = "widget" | "view";

const SHARED_SCOPE = "__shared__";
const SCOPE_PILL_MAX_DISPLAYS = 3;

const CATEGORY_ORDER = ["values", "home", "time", "history", "pictures", "custom"];

@customElement("gm-view-editor")
export class GmViewEditor extends LitElement {
  @property({ attribute: false }) hass!: HomeAssistant;
  @property({ attribute: false }) config!: GeekMagicConfig;
  @property({ attribute: false }) api!: GeekMagicApi;
  @property({ attribute: false }) view!: ViewConfig;
  /** The displays, to say which would show an animated view as a still. */
  @property({ attribute: false }) devices: DeviceConfig[] = [];
  /** Optional display entry_id to open scoped to (from a display card's menu). */
  @property({ attribute: false }) initialDeviceId: string | null = null;
  /** Where the widget picker's previews are served, and their cache key. */
  @property({ attribute: false }) previews: { url: string; version: string } = {
    url: "/geekmagic_previews",
    version: "dev",
  };

  @state() private _draft!: ViewConfig;
  @state() private _saved = "";
  @state() private _slot = 0;
  @state() private _tab: Tab = "widget";
  @state() private _changingType = false;
  /** Preview URLs that failed to load (the tile falls back to its icon). */
  @state() private _brokenPreviews = new Set<string>();
  private _stopMinute: (() => void) | undefined;
  @state() private _saving = false;
  @state() private _discardOpen = false;
  @state() private _preview: PreviewState<PreviewResponse> = {
    result: null,
    loading: false,
    error: null,
  };
  @state() private _animation: AutoplayState<PreviewResponse> = {
    result: null,
    loading: false,
    error: null,
  };
  /** Data URLs of the current still and animation, built once per result. */
  private _stillUrl: string | null = null;
  private _animationUrl: string | null = null;
  @state() private _themeTiles = new Map<string, string>();
  @state() private _width = 1200;
  @state() private _dragFrom: number | null = null;
  /** null = editing the shared view; entry_id = customizing for that display. */
  @state() private _selectedDeviceId: string | null = null;
  /** Per-display slot overrides draft (entry_id -> slot -> {entity_id, label}). */
  @state() private _overridesDraft: Record<string, ViewOverrides> = {};
  @state() private _savedOverrides = "{}";
  @state() private _previewWidth = 240;
  @state() private _previewHeight = 240;
  @state() private _activeDragDiv: Divider | null = null;
  @state() private _hoveredDiv: Divider | null = null;
  @state() private _hoveredSlot: number | null = null;
  @state() private _hoveredSeam: string | null = null;
  @state() private _undoStack: Array<{
    view: ViewConfig;
    overrides: Record<string, ViewOverrides>;
  }> = [];
  @state() private _splitPreview: { slot: number; axis: "h" | "v"; parts: 2 | 3 } | null = null;
  @state() private _mergePreview: [number, number] | null = null;
  @state() private _disabledSplitHint: string | null = null;
  /** Removes the divider drag's window listeners (also on unmount mid-drag). */
  private _stopDrag?: () => void;
  /** The field a burst of typing is coalescing into one undo step, if any. */
  private _typingField: string | null = null;
  private _typingTimer: ReturnType<typeof setTimeout> | undefined;
  private _onKeyDown = (e: KeyboardEvent) => {
    if (!(e.metaKey || e.ctrlKey) || e.shiftKey || e.key.toLowerCase() !== "z") return;
    // Inside a field, ⌘Z is the browser's own text undo, not ours.
    const origin = e.composedPath()[0];
    if (origin instanceof HTMLElement) {
      if (origin.isContentEditable) return;
      if (origin.tagName === "INPUT" || origin.tagName === "TEXTAREA") return;
    }
    // Scoped to one display there is no undo of its own: undoing here would
    // silently revert the shared view.
    if (this._selectedDeviceId) return;
    if (this._undoStack.length) {
      e.preventDefault();
      this._undo();
    }
  };

  private _renderScope(): { entryId?: string; overrides?: ViewOverrides } {
    if (!this._selectedDeviceId) return {};
    return {
      entryId: this._selectedDeviceId,
      overrides: this._cleanedOverrides(this._selectedDeviceId),
    };
  }

  private _scopeKey(draft: ViewDraft): string {
    const scope = this._renderScope();
    return `${renderKey(draft)}|${scope.entryId ?? ""}|${JSON.stringify(scope.overrides ?? {})}`;
  }

  // The editor's still is the one render that asks what is wrong with each
  // cell: thumbnails, theme tiles and animations skip the checks.
  private _queue = new PreviewQueue<ViewDraft, PreviewResponse>(
    (draft) => this.api.render(draft, { problems: true, ...this._renderScope() }),
    (s) => {
      const fresh = s.result !== this._preview.result;
      if (fresh) this._stillUrl = s.result ? imageUrl(s.result) : null;
      this._preview = s;
      if (fresh && s.result) this._autoplay.still(s.result.animatable);
    }
  );
  private _animations = new AnimationCache<PreviewResponse>();
  private _autoplay = new Autoplay<ViewDraft, PreviewResponse>({
    fetch: (draft) => this.api.render(draft, { animate: true, ...this._renderScope() }),
    onChange: (s) => {
      if (s.result !== this._animation.result) {
        this._animationUrl = s.result?.animated ? imageUrl(s.result) : null;
      }
      this._animation = s;
    },
    key: (draft) => this._scopeKey(draft),
    cache: this._animations,
    keep: cacheable,
  });
  private _resize = new ResizeObserver((entries) => {
    this._width = entries[0]?.contentRect.width ?? this._width;
  });
  private _themeTimer: ReturnType<typeof setTimeout> | undefined;
  private _themeGeneration = 0;

  /** True when the shared view or any display's overrides differ from saved. */
  get dirty(): boolean {
    return (
      JSON.stringify(this._draft) !== this._saved ||
      JSON.stringify(this._allCleanedOverrides()) !== this._savedOverrides
    );
  }

  private get _assignedDevices(): DeviceConfig[] {
    if (!this._draft) return [];
    return this.devices.filter((d) => d.assigned_views.includes(this._draft.id));
  }

  private get _selectedDevice(): DeviceConfig | undefined {
    if (!this._selectedDeviceId) return undefined;
    return this._assignedDevices.find((d) => d.entry_id === this._selectedDeviceId);
  }

  private _cleanedOverrides(entryId: string): ViewOverrides {
    const raw = this._overridesDraft[entryId] ?? {};
    const cleaned: ViewOverrides = {};
    for (const [slot, entry] of Object.entries(raw)) {
      const next: SlotOverride = {};
      if (entry.entity_id?.trim()) next.entity_id = entry.entity_id.trim();
      if (entry.label?.trim()) next.label = entry.label.trim();
      if (Object.keys(next).length) cleaned[slot] = next;
    }
    return cleaned;
  }

  private _allCleanedOverrides(): Record<string, ViewOverrides> {
    const out: Record<string, ViewOverrides> = {};
    for (const device of this._assignedDevices) {
      const cleaned = this._cleanedOverrides(device.entry_id);
      if (Object.keys(cleaned).length) out[device.entry_id] = cleaned;
    }
    return out;
  }

  private _initOverrides(viewId: string): void {
    const initial: Record<string, ViewOverrides> = {};
    for (const device of this.devices) {
      if (!device.assigned_views.includes(viewId)) continue;
      const existing = device.view_overrides?.[viewId];
      if (!existing || !Object.keys(existing).length) continue;
      const copy: ViewOverrides = {};
      for (const [slot, entry] of Object.entries(existing)) {
        copy[slot] = { ...entry };
      }
      initial[device.entry_id] = copy;
    }
    this._overridesDraft = initial;
    this._savedOverrides = JSON.stringify(this._allCleanedOverrides());
  }

  private _selectDevice(entryId: string | null): void {
    if (this._selectedDeviceId === entryId) return;
    this._selectedDeviceId = entryId;
    if (entryId !== null) {
      this._tab = "widget";
      this._changingType = false;
    }
    this._autoplay.edit(this._draft);
    this._queue.now(this._draft);
  }

  private _setSlotOverride(entryId: string, slot: number, patch: Partial<SlotOverride>): void {
    const key = String(slot);
    const prevDevice = this._overridesDraft[entryId] ?? {};
    const merged: SlotOverride = { ...(prevDevice[key] ?? {}), ...patch };
    if (!merged.entity_id) delete merged.entity_id;
    if (!merged.label) delete merged.label;
    const nextDevice = { ...prevDevice };
    if (Object.keys(merged).length) nextDevice[key] = merged;
    else delete nextDevice[key];
    const nextAll = { ...this._overridesDraft };
    if (Object.keys(nextDevice).length) nextAll[entryId] = nextDevice;
    else delete nextAll[entryId];
    this._overridesDraft = nextAll;
    this._autoplay.edit(this._draft);
    this._queue.request(this._draft);
  }

  private _resetDeviceOverrides(entryId: string): void {
    if (!this._overridesDraft[entryId]) return;
    const nextAll = { ...this._overridesDraft };
    delete nextAll[entryId];
    this._overridesDraft = nextAll;
    this._autoplay.edit(this._draft);
    this._queue.now(this._draft);
  }

  /** Back arrow: ask first if there are unsaved edits. */
  requestLeave(): void {
    if (this.dirty) this._discardOpen = true;
    else this._leave();
  }

  protected willUpdate(changed: PropertyValues): void {
    if (changed.has("view") && this.view && this.view.id !== this._draft?.id) {
      this._draft = cloneView(this.view);
      this._saved = JSON.stringify(this._draft);
      this._undoStack = [];
      this._splitPreview = null;
      this._mergePreview = null;
      this._typingField = null;
      this._slot = 0;
      this._initOverrides(this.view.id);
      this._selectedDeviceId =
        this.initialDeviceId &&
        this.devices.some(
          (d) => d.entry_id === this.initialDeviceId && d.assigned_views.includes(this.view.id)
        )
          ? this.initialDeviceId
          : null;
      this._autoplay.edit(this._draft);
      this._queue.now(this._draft);
    }
  }

  connectedCallback(): void {
    super.connectedCallback();
    // The preview shows live data (clocks first of all): keep it current.
    // A playing GIF goes stale just like the still did, so it is rendered
    // again too, keeping its last frame on screen meanwhile (an over-budget
    // verdict is definitive: its still is the shared refresh), which also
    // retries a frame that failed to render.
    this._stopMinute = everyMinute(() => {
      if (document.visibilityState !== "visible") return;
      void this._queue.refresh(this._draft);
      const played = this._animation.result;
      if (played && !played.too_large) this._autoplay.refresh();
    });
    this.updateComplete.then(() => {
      const content = this.renderRoot.querySelector(".content");
      if (content) this._resize.observe(content);
    });
    window.addEventListener("keydown", this._onKeyDown);
  }

  disconnectedCallback(): void {
    window.removeEventListener("keydown", this._onKeyDown);
    this._stopDrag?.();
    this._stopMinute?.();
    this._queue.dispose();
    this._autoplay.dispose();
    this._animations.clear();
    this._resize.disconnect();
    clearTimeout(this._themeTimer);
    clearTimeout(this._typingTimer);
    this._themeGeneration += 1;
    super.disconnectedCallback();
  }

  // ---- edits ---------------------------------------------------------------

  private get _slotCount(): number {
    if (this._draft.layout === "custom" && this._draft.custom_slots?.length) {
      return this._draft.custom_slots.length;
    }
    return slotCount(this.config, this._draft.layout);
  }

  private _logicalRects(): Rect[] {
    if (this._draft.layout === "custom" && this._draft.custom_slots?.length) {
      return this._draft.custom_slots;
    }
    const preset = this.config.layout_types[this._draft.layout]?.rects ?? [[0, 0, 1, 1]];
    return normalizeBaseRects(preset);
  }

  /**
   * Re-key per-display slot overrides so they follow their widgets when a
   * split, merge or swap moves the slots. Two slots landing on one (a merge)
   * go to the last write, so the caller lists the surviving slot last.
   */
  private _remapOverrides(map: (slot: number) => number): void {
    const out: Record<string, ViewOverrides> = {};
    for (const [entryId, overrides] of Object.entries(this._overridesDraft)) {
      const next: ViewOverrides = {};
      for (const key of Object.keys(overrides).sort((a, b) => Number(b) - Number(a))) {
        next[String(map(Number(key)))] = overrides[key];
      }
      if (Object.keys(next).length) out[entryId] = next;
    }
    this._overridesDraft = out;
  }

  private _cloneOverrides(): Record<string, ViewOverrides> {
    return JSON.parse(JSON.stringify(this._overridesDraft)) as Record<string, ViewOverrides>;
  }

  private _splitCell(slot: number, axis: "h" | "v", parts: 2 | 3 = 2): void {
    const rects = this._logicalRects();
    const ok =
      axis === "h"
        ? canSplitHorizontal(rects, slot, this._previewWidth, parts)
        : canSplitVertical(rects, slot, this._previewHeight, parts);
    if (!ok) return;
    this._splitPreview = null;
    this._slot = slot;
    const delta = parts - 1;
    this._edit(splitSlot(this._draft, rects, slot, axis, parts));
    this._remapOverrides((old) => (old <= slot ? old : old + delta));
  }

  private _mergePair(a: number, b: number): void {
    const rects = this._logicalRects();
    this._mergePreview = null;
    const { view, selectedSlot } = mergeSlots(this._draft, rects, a, b);
    const keep = Math.min(a, b);
    const drop = Math.max(a, b);
    this._slot = selectedSlot;
    this._edit(view);
    // The surviving cell keeps its own override; the merged-away one hands
    // theirs over only if the survivor had none.
    this._remapOverrides((old) => (old === drop ? keep : old < drop ? old : old - 1));
  }

  private _swapSlots(a: number, b: number): void {
    this._edit(swapSlots(this._draft, a, b));
    this._remapOverrides((old) => (old === a ? b : old === b ? a : old));
  }

  private _undo(): void {
    if (!this._undoStack.length) return;
    const prev = this._undoStack[this._undoStack.length - 1];
    this._undoStack = this._undoStack.slice(0, -1);
    this._splitPreview = null;
    this._mergePreview = null;
    this._typingField = null;
    this._draft = prev.view;
    this._overridesDraft = prev.overrides;
    this._slot = Math.min(this._slot, this._slotCount - 1);
    this._autoplay.edit(prev.view);
    this._queue.now(prev.view);
    if (this._tab === "view") this._scheduleThemeTiles();
  }

  private _startDividerDrag(event: PointerEvent, divider: Divider): void {
    event.stopPropagation();
    event.preventDefault();
    const overlay = (event.currentTarget as HTMLElement).closest(".overlay") as HTMLElement | null;
    if (!overlay) return;
    const beforeDrag = { view: cloneView(this._draft), overrides: this._cloneOverrides() };
    let movedAny = false;
    const startRects = this._logicalRects();
    let currentDivider: Divider = { ...divider };
    let currentRects = startRects;
    this._activeDragDiv = currentDivider;
    // The overlay doesn't move while the pointer is down: measure it once.
    const box = overlay.getBoundingClientRect();

    const onMove = (ev: PointerEvent) => {
      const frac =
        divider.axis === "v"
          ? (ev.clientX - box.left) / box.width
          : (ev.clientY - box.top) / box.height;
      const { view, pos } = moveDivider(
        this._draft,
        currentRects,
        currentDivider,
        frac,
        this._previewWidth,
        this._previewHeight
      );
      if (pos !== currentDivider.pos && view.custom_slots) {
        movedAny = true;
        currentDivider = { ...currentDivider, pos };
        currentRects = view.custom_slots;
        this._activeDragDiv = currentDivider;
        this._edit(view, { render: false, record: false });
      }
    };

    const onUp = () => {
      this._stopDrag = undefined;
      this._activeDragDiv = null;
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
      if (movedAny) {
        this._undoStack = [...this._undoStack.slice(-39), beforeDrag];
        this._autoplay.edit(this._draft);
        this._queue.now(this._draft);
      }
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
    this._stopDrag = onUp;
  }

  private _edit(next: ViewConfig, { render = true, record = true } = {}): void {
    if (record && this._draft) {
      this._undoStack = [
        ...this._undoStack.slice(-39),
        { view: cloneView(this._draft), overrides: this._cloneOverrides() },
      ];
      // A change of its own ends any typing burst: the next keystroke in a
      // field is a new undo step, not a continuation of one.
      this._typingField = null;
    }
    this._draft = next;
    if (render) {
      // The animation showed the old frame: back to the (updating) still,
      // animated again once the draft settles.
      this._autoplay.edit(next);
      this._queue.request(next);
    }
    // Dragging a divider shouldn't spend a render per theme on every move.
    if (this._tab === "view" && !this._activeDragDiv) this._scheduleThemeTiles();
  }

  /**
   * A text edit. One undo step per typing burst, not per keystroke: typing a
   * 40-character name shouldn't push 40 snapshots out of the undo stack.
   */
  private _editText(next: ViewConfig, field: string, render = true): void {
    clearTimeout(this._typingTimer);
    const fresh = this._typingField !== field;
    this._edit(next, { render, record: fresh });
    // A recorded step clears the burst: re-arm it for the keystrokes to come.
    if (fresh) this._typingField = field;
    this._typingTimer = setTimeout(() => (this._typingField = null), 600);
  }

  private _select(slot: number): void {
    this._slot = Math.max(0, Math.min(slot, this._slotCount - 1));
    this._changingType = false;
    this._tab = "widget";
  }

  private _pickType(type: string): void {
    const initial: Record<string, unknown> =
      type === "clock" ? { timezone: Intl.DateTimeFormat().resolvedOptions().timeZone } : {};
    this._edit(setWidgetType(this._draft, this._slot, type, initial));
    this._changingType = false;
  }

  private _setLayout(layout: string): void {
    const next: ViewConfig = { ...this._draft, layout };
    if (layout !== "custom") delete next.custom_slots;
    this._edit(next);
    this._slot = Math.min(this._slot, slotCount(this.config, layout) - 1);
  }

  // ---- save / leave ----------------------------------------------------------

  private _notify(message: string): void {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true })
    );
  }

  private async _save(): Promise<void> {
    if (this._saving) return;
    const saved = this._draft;
    const viewDirty = JSON.stringify(saved) !== this._saved;
    const currentOverrides = this._allCleanedOverrides();
    const savedNow = JSON.parse(this._savedOverrides) as Record<string, ViewOverrides>;
    const changedDevices = this._assignedDevices.filter(
      (d) =>
        JSON.stringify(currentOverrides[d.entry_id] ?? {}) !==
        JSON.stringify(savedNow[d.entry_id] ?? {})
    );
    this._saving = true;
    const problems: string[] = [];
    const failed: string[] = [];
    try {
      if (viewDirty) {
        try {
          await this.api.updateView(saved);
          this._saved = JSON.stringify(saved);
          this.dispatchEvent(new CustomEvent("saved", { detail: cloneView(saved) }));
        } catch (err) {
          problems.push(errorMessage(err));
        }
      }
      for (const device of changedDevices) {
        try {
          await this.api.setViewOverrides(
            device.entry_id,
            saved.id,
            currentOverrides[device.entry_id] ?? {}
          );
        } catch (err) {
          failed.push(device.name);
          problems.push(errorMessage(err));
          continue;
        }
        // Record each display that got through in _assignedDevices order so
        // JSON.stringify matches _allCleanedOverrides().
        const current = currentOverrides[device.entry_id];
        if (current && Object.keys(current).length) savedNow[device.entry_id] = current;
        else delete savedNow[device.entry_id];
        const ordered: Record<string, ViewOverrides> = {};
        for (const d of this._assignedDevices) {
          if (savedNow[d.entry_id]) ordered[d.entry_id] = savedNow[d.entry_id];
        }
        this._savedOverrides = JSON.stringify(ordered);
        this.dispatchEvent(new CustomEvent("devices-changed", { bubbles: true, composed: true }));
      }
      if (problems.length) {
        const who = failed.length ? ` and ${failed.join(", ")}` : "";
        this._notify(`Couldn't save "${saved.name}"${who}: ${problems[0]}`);
      } else {
        this._notify(`Saved "${saved.name}"`);
      }
    } finally {
      this._saving = false;
    }
  }

  private _leave(): void {
    this._discardOpen = false;
    this.dispatchEvent(new CustomEvent("leave"));
  }

  // ---- theme tiles ------------------------------------------------------------

  private _scheduleThemeTiles(): void {
    clearTimeout(this._themeTimer);
    this._themeTimer = setTimeout(() => void this._renderThemeTiles(), 600);
  }

  /** Render the draft in every theme (lazily, two at a time). */
  private async _renderThemeTiles(): Promise<void> {
    const generation = ++this._themeGeneration;
    const draft = this._draft;
    const key = (theme: string) =>
      `${theme}|${draft.layout}|${JSON.stringify(draft.custom_slots ?? null)}|${JSON.stringify(draft.widgets)}`;
    const themes = Object.keys(this.config.themes).filter((t) => !this._themeTiles.has(key(t)));
    await limited(themes, 2, async (theme) => {
      if (generation !== this._themeGeneration) return;
      try {
        const result = await this.api.render({ ...draft, theme });
        if (generation !== this._themeGeneration) return;
        this._themeTiles = new Map(this._themeTiles).set(key(theme), pngUrl(result.image));
      } catch {
        // A tile without a picture still names its theme.
      }
    });
  }

  private _themeTile(theme: string): string | undefined {
    const d = this._draft;
    return this._themeTiles.get(
      `${theme}|${d.layout}|${JSON.stringify(d.custom_slots ?? null)}|${JSON.stringify(d.widgets)}`
    );
  }

  // ---- render -----------------------------------------------------------------

  render() {
    if (!this._draft) return nothing;
    const narrow = this._width < 900;
    return html`
      <div class="toolbar editor-header">
        <ha-icon-button .path=${mdi.back} label="Back" @click=${() => this.requestLeave()}></ha-icon-button>
        <input
          class="title-input"
          aria-label="View name"
          .value=${this._draft.name}
          @input=${(e: Event) =>
            this._editText(
              { ...this._draft, name: (e.target as HTMLInputElement).value },
              "title",
              false
            )}
        />
        ${this.dirty
          ? html`<span class="unsaved" title="Unsaved changes"
              ><span class="dot"></span><span class="unsaved-text">Unsaved changes</span></span
            >`
          : nothing}
        <ha-button
          appearance="plain"
          size="s"
          ?disabled=${!this._undoStack.length || Boolean(this._selectedDeviceId)}
          title=${this._selectedDeviceId
            ? "Switch to Shared to undo changes to the view"
            : "Undo last change (⌘Z)"}
          @click=${this._undo}
          >Undo</ha-button
        >
        <ha-button
          variant="brand"
          appearance="accent"
          ?disabled=${!this.dirty || this._saving}
          .loading=${this._saving}
          @click=${this._save}
          >${this._saving ? "Saving…" : "Save"}</ha-button
        >
      </div>
      <div class="content ${narrow ? "narrow" : "wide"}">
        <div class="layout">
          <div class="stage">${this._renderStage(narrow)}</div>
          <div class="inspector">${this._renderInspector()}</div>
        </div>
      </div>
      ${this._discardOpen
        ? html`<gm-dialog open heading="Discard unsaved changes?" @cancel=${() => (this._discardOpen = false)}>
            Your edits to "${this._draft.name}" haven't been saved.
            <ha-button slot="actions" appearance="plain" @click=${() => (this._discardOpen = false)}>Keep editing</ha-button>
            <ha-button slot="actions" variant="danger" appearance="accent" @click=${() => this._leave()}>Discard</ha-button>
          </gm-dialog>`
        : nothing}
    `;
  }

  private _screenSize(narrow: boolean): number {
    if (narrow) {
      // 80% of the width, but the stage stays pinned while the options
      // scroll: never more than ~40% of the window's height.
      const cap = Math.min(400, window.innerHeight * 0.42);
      return Math.round(Math.max(160, Math.min(this._width * 0.8, cap)));
    }
    return this._width >= 1100 ? 480 : 360;
  }

  /** Apply the same visual outer padding & inter-cell gap that CustomLayout paints. */
  private _insetCustomRects(rects: Rect[]): Rect[] {
    const pw = this._previewWidth || 240;
    const ph = this._previewHeight || 240;
    const padX = 2 / pw;
    const padY = 2 / ph;
    const aw = 1 - 2 * padX;
    const ah = 1 - 2 * padY;
    const halfGapX = 4 / pw;
    const halfGapY = 4 / ph;
    const eps = 0.002;
    return rects.map(([rx, ry, rw, rh]) => {
      const x1 = padX + rx * aw + (rx > eps ? halfGapX : 0);
      const y1 = padY + ry * ah + (ry > eps ? halfGapY : 0);
      const x2 = padX + (rx + rw) * aw - (rx + rw < 1 - eps ? halfGapX : 0);
      const y2 = padY + (ry + rh) * ah - (ry + rh < 1 - eps ? halfGapY : 0);
      return [x1, y1, Math.max(0.01, x2 - x1), Math.max(0.01, y2 - y1)];
    });
  }

  private _rects(): Rect[] {
    const count = this._slotCount;
    if (this._activeDragDiv && this._draft.layout === "custom" && this._draft.custom_slots?.length) {
      return this._insetCustomRects(this._draft.custom_slots.slice(0, count));
    }
    const fromPreview = this._preview.result?.slots;
    if (fromPreview && fromPreview.length === count) {
      return fromPreview.map(([x1, y1, x2, y2]) => [x1 / 240, y1 / 240, (x2 - x1) / 240, (y2 - y1) / 240]);
    }
    if (this._draft.layout === "custom" && this._draft.custom_slots?.length) {
      return this._insetCustomRects(this._draft.custom_slots.slice(0, count));
    }
    return (this.config.layout_types[this._draft.layout]?.rects ?? []).slice(0, count);
  }

  private _slotName(slot: number): string {
    const widget = widgetAt(this._draft, slot);
    const schema = widget?.type ? this.config.widget_types[widget.type] : undefined;
    const what = schema ? [schema.name, widget?.label].filter(Boolean).join(", ") : "Empty";
    return `Slot ${slot + 1}: ${what}`;
  }

  /** What the last still found wrong with each cell, phrased for the editor. */
  private _cellProblems(): Map<number, CellProblem[]> {
    return cellProblems(this._preview.result?.problems, (slot) => {
      const type = widgetAt(this._draft, slot)?.type;
      return {
        schema: type ? this.config.widget_types[type] : undefined,
        entityName: (id) => {
          const name = this.hass.states[id]?.attributes.friendly_name;
          return typeof name === "string" && name ? name : undefined;
        },
      };
    });
  }

  /** The selected cell's problems, one alert per severity. */
  private _renderProblems(problems: CellProblem[] | undefined) {
    if (!problems?.length) return nothing;
    return (["warning", "info"] as const).map((severity) => {
      const items = problems.filter((p) => p.severity === severity);
      if (!items.length) return nothing;
      return html`<ha-alert class="cell-problems" alert-type=${severity}>
        ${items.length === 1
          ? items[0].text
          : html`<ul>
              ${items.map((p) => html`<li>${p.text}</li>`)}
            </ul>`}
      </ha-alert>`;
    });
  }

  private _overlayKeys(event: KeyboardEvent): void {
    const delta = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (delta === undefined) return;
    event.preventDefault();
    const next = (this._slot + delta + this._slotCount) % this._slotCount;
    this._select(next);
    this.updateComplete.then(() =>
      this.renderRoot.querySelectorAll<HTMLElement>(".slot-hit")[next]?.focus()
    );
  }

  /** The "Animated" badge while the GIF plays, and the state for screen readers. */
  private _renderAnimationState() {
    if (!this._preview.result?.animatable) return nothing;
    const { result, loading } = this._animation;
    return html`
      ${result?.animated
        ? html`<span class="anim-badge" aria-hidden="true"
            ><ha-svg-icon .path=${mdi.play}></ha-svg-icon>Animated</span
          >`
        : nothing}
      <span class="sr-only" aria-live="polite">${animationStatus(loading, Boolean(result?.animated))}</span>
    `;
  }

  /** What the display does with the animation, only when it matters. */
  private _renderAnimationAlerts() {
    const { result, loading, error } = this._animation;
    if (!this._preview.result?.animatable) return nothing;
    const off = animationsOffOn(this.devices, this._draft.id, this.hass.states);
    return html`
      ${error && !loading
        ? html`<ha-alert alert-type="error" title="Animation failed">
            ${error}
            <ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>
          </ha-alert>`
        : nothing}
      ${result && result.animatable && !result.animated
        ? html`<ha-alert alert-type="warning">
            ${result.too_large && result.gif_bytes !== null
              ? `The animation is ${kilobytes(result.gif_bytes)}, over the display's ${kilobytes(result.max_bytes)} upload limit, so the display shows this still frame instead. A shorter loop or less movement makes it smaller.`
              : "The animation couldn't be rendered, so the display shows this still frame instead."}
            ${result.too_large
              ? nothing
              : html`<ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>`}
          </ha-alert>`
        : nothing}
      ${off.length
        ? html`<ha-alert alert-type="info">
            Animations are off on ${off.join(", ")}, so ${off.length === 1 ? "it shows" : "they show"}
            this view as a still. Turn on the Animations switch to play it there.
          </ha-alert>`
        : nothing}
    `;
  }

  private _renderDisplayScope() {
    const assigned = this._assignedDevices;
    if (!assigned.length) return nothing;
    if (assigned.length > SCOPE_PILL_MAX_DISPLAYS) {
      const options = [
        { value: SHARED_SCOPE, label: "Shared (all displays)" },
        ...assigned.map((device) => {
          const count = Object.keys(this._cleanedOverrides(device.entry_id)).length;
          return {
            value: device.entry_id,
            label: count ? `${device.name} · customized` : device.name,
          };
        }),
      ];
      const keys = options.map((o) => o.value);
      const current = this._selectedDeviceId ?? SHARED_SCOPE;
      return html`<ha-select
        class="scope-select"
        label="Display"
        .value=${current}
        .options=${options}
        @selected=${(e: CustomEvent) => {
          const picked = resolveSelectedValue(e.detail, keys);
          if (picked && picked !== current) {
            this._selectDevice(picked === SHARED_SCOPE ? null : picked);
          }
        }}
        @closed=${(e: Event) => e.stopPropagation()}
      >
        ${options.map((o) => html`<mwc-list-item value=${o.value}>${o.label}</mwc-list-item>`)}
      </ha-select>`;
    }
    return html`<div class="display-scope" role="radiogroup" aria-label="Display scope">
      <button
        type="button"
        role="radio"
        aria-checked=${this._selectedDeviceId === null ? "true" : "false"}
        class="reset scope-pill ${this._selectedDeviceId === null ? "active" : ""}"
        @click=${() => this._selectDevice(null)}
      >
        Shared
      </button>
      ${assigned.map((device) => {
        const active = this._selectedDeviceId === device.entry_id;
        const hasOverrides = Object.keys(this._cleanedOverrides(device.entry_id)).length > 0;
        return html`<button
          type="button"
          role="radio"
          aria-checked=${active ? "true" : "false"}
          class="reset scope-pill ${active ? "active" : ""}"
          @click=${() => this._selectDevice(device.entry_id)}
        >
          <ha-icon icon="mdi:monitor"></ha-icon>
          <span class="ellipsis">${device.name}</span>
          ${hasOverrides ? html`<span class="scope-dot" title="Customized"></span>` : nothing}
        </button>`;
      })}
    </div>`;
  }

  private _renderCellLayoutControls() {
    if (this._draft.layout !== "custom") return nothing;
    const cramped = crampedDevices(this._logicalRects(), this.devices, this._draft.id);
    if (!cramped.length) return nothing;
    return html`<ha-alert alert-type="warning">
      Some cells in this custom layout are under ${MIN_CELL_WIDTH}×${MIN_CELL_HEIGHT} px on
      ${cramped.join(", ")} and may look cramped there.
    </ha-alert>`;
  }

  private _renderStage(narrow: boolean) {
    const size = this._screenSize(narrow);
    const hidden = overflowWidgets(this._draft, this._slotCount);
    const image = this._animationUrl || this._stillUrl;
    const empty = this._draft.widgets.every((w) => !w.type);
    const problems = this._cellProblems();
    const activeOverrides = this._selectedDeviceId
      ? this._cleanedOverrides(this._selectedDeviceId)
      : {};
    return html`
      <div class="stage-inner">
        ${this._renderDisplayScope()}
        <gm-screen
          .src=${image}
          .size=${size}
          img-class="preview-image"
          alt="Preview of ${this._draft.name}"
          ?busy=${this._preview.loading || this._animation.loading}
          ?dim=${Boolean(this._activeDragDiv || this._hoveredDiv || this._splitPreview || this._mergePreview)}
        >
          <div
            class="overlay ${this._activeDragDiv || this._hoveredDiv || this._splitPreview || this._mergePreview ? "previewing" : ""} ${this._hoveredSlot !== null && this._hoveredSlot !== this._slot ? "hovering-other" : ""}"
            role="listbox"
            aria-label="Slots"
            @keydown=${this._overlayKeys}
            @mouseleave=${() => {
              this._hoveredSlot = null;
              this._hoveredSeam = null;
              this._hoveredDiv = null;
              this._splitPreview = null;
              this._mergePreview = null;
              this._disabledSplitHint = null;
            }}
          >
            ${this._rects().map(([x, y, w, h], slot) => {
              const widget = widgetAt(this._draft, slot);
              const selected = slot === this._slot;
              const found = problems.get(slot) ?? [];
              const severity = cellSeverity(found);
              const hasOverride = Boolean(activeOverrides[String(slot)]);
              return html`<button
                class="slot-hit ${selected ? "selected" : ""} ${widget?.type ? "" : "empty"} ${this._dragFrom !== null && this._dragFrom !== slot ? "drop" : ""}"
                style="left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%"
                role="option"
                aria-selected=${selected ? "true" : "false"}
                aria-label=${severity
                  ? `${this._slotName(slot)}, ${plural(found.length, "problem")}`
                  : this._slotName(slot)}
                title=${severity ? found.map((p) => p.text).join("\n") : nothing}
                tabindex=${selected ? 0 : -1}
                draggable=${widget?.type && !this._selectedDeviceId ? "true" : "false"}
                @mouseenter=${() => {
                  this._hoveredSlot = slot;
                  this._hoveredDiv = null;
                  this._hoveredSeam = null;
                  this._mergePreview = null;
                  this._disabledSplitHint = null;
                }}
                @click=${() => this._select(slot)}
                @dragstart=${(e: DragEvent) => {
                  if (this._selectedDeviceId) return;
                  this._dragFrom = slot;
                  e.dataTransfer?.setData("text/plain", String(slot));
                }}
                @dragend=${() => (this._dragFrom = null)}
                @dragover=${(e: DragEvent) => e.preventDefault()}
                @drop=${(e: DragEvent) => {
                  e.preventDefault();
                  if (!this._selectedDeviceId && this._dragFrom !== null && this._dragFrom !== slot) {
                    this._swapSlots(this._dragFrom, slot);
                    this._slot = slot;
                  }
                  this._dragFrom = null;
                }}
              >
                ${widget?.type ? nothing : html`<ha-svg-icon .path=${mdi.plus}></ha-svg-icon>`}
                ${hasOverride
                  ? html`<span class="slot-override-dot" title="Customized for ${this._selectedDevice?.name ?? "this display"}"></span>`
                  : nothing}
                ${severity
                  ? html`<span class="slot-problem ${severity}" aria-hidden="true"
                      ><ha-icon
                        .icon=${severity === "warning" ? "mdi:exclamation-thick" : "mdi:information-variant"}
                      ></ha-icon
                    ></span>`
                  : nothing}
              </button>`;
            })}
            ${(() => {
              if (this._selectedDeviceId) return nothing;
              const logical = this._logicalRects();
              const visual = this._rects();
              const cellDivs = findDividers(logical, "cell");
              const alignedDivs = findDividers(logical, "aligned").filter(
                (d) => d.before.length > 1 || d.after.length > 1
              );
              const divStyle = (d: Divider) =>
                d.axis === "v"
                  ? `left:${d.pos * 100}%;top:${d.span[0] * 100}%;height:${(d.span[1] - d.span[0]) * 100}%`
                  : `top:${d.pos * 100}%;left:${d.span[0] * 100}%;width:${(d.span[1] - d.span[0]) * 100}%`;

              // Floating split pill on the hovered (or selected) cell
              const pillSlot = this._hoveredSlot ?? this._slot;
              const selRect = visual[pillSlot];
              const logRect = logical[pillSlot];
              const cellPxW = logRect ? Math.round(logRect[2] * this._previewWidth) : 0;
              const cellPxH = logRect ? Math.round(logRect[3] * this._previewHeight) : 0;
              const atMax = logical.length >= MAX_CUSTOM_SLOTS;
              const canH2 = canSplitHorizontal(logical, pillSlot, this._previewWidth, 2);
              const canH3 = canSplitHorizontal(logical, pillSlot, this._previewWidth, 3);
              const canV2 = canSplitVertical(logical, pillSlot, this._previewHeight, 2);
              const canV3 = canSplitVertical(logical, pillSlot, this._previewHeight, 3);
              const h2Reason = atMax
                ? `Maximum ${MAX_CUSTOM_SLOTS} cells reached`
                : `Too narrow to split (${cellPxW}px wide; needs ≥${MIN_CELL_WIDTH * 2}px)`;
              const v2Reason = atMax
                ? `Maximum ${MAX_CUSTOM_SLOTS} cells reached`
                : `Too short to split (${cellPxH}px tall; needs ≥${MIN_CELL_HEIGHT * 2}px)`;

              // Ghost preview for split hover: 2 (or 3) dashed child boxes with gap
              const sp = this._splitPreview;
              const spRect = sp ? visual[sp.slot] : null;
              const gapX = 4 / (this._previewWidth || 240);
              const gapY = 4 / (this._previewHeight || 240);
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
                const wPx = Math.round((gx2 - gx1) * this._previewWidth);
                const hPx = Math.round((gy2 - gy1) * this._previewHeight);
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
                  const isFull =
                    this._hoveredDiv.before.length > 1 || this._hoveredDiv.after.length > 1;
                  actionHint = {
                    text: isFull ? "Drag to resize entire seam" : "Drag to resize this cell edge",
                  };
                }
              }

              return html`
                ${sp
                  ? splitBoxes.map((s) => html`<div class="ghost-merge-box" style=${s}></div>`)
                  : nothing}
                ${mergeBoxStyle
                  ? html`<div class="ghost-merge-box" style=${mergeBoxStyle}></div>`
                  : nothing}
                ${resizeBoxes.map(
                  (box) => html`<div class="ghost-merge-box" style=${box.style}>
                    ${this._activeDragDiv
                      ? html`<span class="resize-dim">${box.dim}</span>`
                      : nothing}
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
                      <button
                        type="button"
                        class="reset pill-icon ${canH2 ? "" : "disabled"}"
                        aria-disabled=${canH2 ? "false" : "true"}
                        aria-label=${canH2 ? "Split into 2 columns" : h2Reason}
                        @mouseenter=${() => {
                          if (canH2) {
                            this._disabledSplitHint = null;
                            this._splitPreview = { slot: pillSlot, axis: "h", parts: 2 };
                          } else {
                            this._disabledSplitHint = h2Reason;
                          }
                        }}
                        @mouseleave=${() => {
                          this._splitPreview = null;
                          this._disabledSplitHint = null;
                        }}
                        @click=${() => {
                          if (canH2) this._splitCell(pillSlot, "h", 2);
                        }}
                      >Split ⬌</button>
                      ${canH3
                        ? html`<button
                            type="button"
                            class="reset pill-icon"
                            aria-label="Split into 3 columns"
                            @mouseenter=${() => {
                              this._disabledSplitHint = null;
                              this._splitPreview = { slot: pillSlot, axis: "h", parts: 3 };
                            }}
                            @mouseleave=${() => (this._splitPreview = null)}
                            @click=${() => this._splitCell(pillSlot, "h", 3)}
                          >3⬌</button>`
                        : nothing}
                      <button
                        type="button"
                        class="reset pill-icon ${canV2 ? "" : "disabled"}"
                        aria-disabled=${canV2 ? "false" : "true"}
                        aria-label=${canV2 ? "Split into 2 rows" : v2Reason}
                        @mouseenter=${() => {
                          if (canV2) {
                            this._disabledSplitHint = null;
                            this._splitPreview = { slot: pillSlot, axis: "v", parts: 2 };
                          } else {
                            this._disabledSplitHint = v2Reason;
                          }
                        }}
                        @mouseleave=${() => {
                          this._splitPreview = null;
                          this._disabledSplitHint = null;
                        }}
                        @click=${() => {
                          if (canV2) this._splitCell(pillSlot, "v", 2);
                        }}
                      >Split ⬍</button>
                      ${canV3
                        ? html`<button
                            type="button"
                            class="reset pill-icon"
                            aria-label="Split into 3 rows"
                            @mouseenter=${() => {
                              this._disabledSplitHint = null;
                              this._splitPreview = { slot: pillSlot, axis: "v", parts: 3 };
                            }}
                            @mouseleave=${() => (this._splitPreview = null)}
                            @click=${() => this._splitCell(pillSlot, "v", 3)}
                          >3⬍</button>`
                        : nothing}
                    </div>`
                  : nothing}
                ${cellDivs.map((div) => {
                  const seamKey = `${div.axis}:${Math.round(div.pos * 100)}`;
                  const mergingThis =
                    this._mergePreview !== null &&
                    this._mergePreview[0] === div.before[0] &&
                    this._mergePreview[1] === div.after[0];
                  const hintVisible = this._hoveredSeam === seamKey;
                  return html`<div
                    class="layout-divider ${div.axis} ${hintVisible ? "seam-hint" : ""} ${mergingThis ? "merging-hide-line" : ""}"
                    style=${divStyle(div)}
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
                        this._mergePair(div.before[0], div.after[0]);
                      }}
                    >
                      ${div.axis === "v" ? "⇄" : "⇅"}
                    </button>
                  </div>`;
                })}
                ${alignedDivs.map((div) => {
                  const seamKey = `${div.axis}:${Math.round(div.pos * 100)}`;
                  const hasCellPairs = cellDivs.some(
                    (c) => c.axis === div.axis && Math.abs(c.pos - div.pos) < 0.015
                  );
                  const activeSeam = this._hoveredSeam === seamKey;
                  const hintVisible = hasCellPairs && activeSeam;
                  return html`<div
                    class="layout-divider full-seam ${div.axis} ${activeSeam ? "active-seam" : ""}"
                    style=${divStyle(div)}
                  >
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
                })}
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
            })()}
          </div>
          ${this._renderAnimationState()}
          <div slot="empty" class="screen-empty">
            ${this._preview.error ? nothing : html`<ha-spinner size="s"></ha-spinner>`}
          </div>
        </gm-screen>
        ${this._renderAnimationAlerts()}
        ${this._renderCellLayoutControls()}
        <div class="stage-caption">
          ${empty
            ? html`<p><strong>Pick a cell to add a widget.</strong></p>
                <p class="muted">An empty view shows a clock on the display.</p>`
            : html`<p class="muted">
                ${narrow ? "Tap" : "Click"} a cell to edit it${narrow ? "" : ", drag one onto another to swap"}.
              </p>`}
        </div>
        ${this._preview.error
          ? html`<ha-alert alert-type="error" title="Preview failed">
              ${this._preview.error}
              <ha-button slot="action" appearance="plain" size="s" @click=${() => this._queue.now(this._draft)}>Retry</ha-button>
            </ha-alert>`
          : nothing}
        ${hidden.length
          ? html`<ha-alert alert-type="warning">
              ${plural(hidden.length, "widget")} ${hidden.length === 1 ? "doesn't" : "don't"} fit
              this layout and ${hidden.length === 1 ? "is" : "are"} hidden.
              <ha-button
                slot="action"
                appearance="plain"
                size="s"
                @click=${() => this._edit(removeOverflow(this._draft, this._slotCount))}
                >Remove hidden widgets</ha-button
              >
            </ha-alert>`
          : nothing}
      </div>
    `;
  }

  private _renderInspector() {
    const tab = (id: Tab, label: string) => html`<button
      role="tab"
      class="reset tab ${this._tab === id ? "active" : ""}"
      aria-selected=${this._tab === id ? "true" : "false"}
      @click=${() => {
        this._tab = id;
        if (id === "view") this._scheduleThemeTiles();
      }}
    >
      ${label}
    </button>`;
    return html`
      <ha-card outlined>
        <div class="tabs" role="tablist">
          ${tab("widget", `Slot ${this._slot + 1}`)} ${tab("view", "Layout & theme")}
        </div>
        <div class="panel" role="tabpanel">
          ${this._tab === "widget" ? this._renderWidgetTab() : this._renderViewTab()}
        </div>
      </ha-card>
    `;
  }

  private _renderWidgetTab() {
    const widget = widgetAt(this._draft, this._slot);
    const schema = widget?.type ? this.config.widget_types[widget.type] : undefined;
    if (this._selectedDevice) {
      return this._renderDisplayOverrideTab(this._selectedDevice, widget, schema);
    }
    if (!widget?.type || !schema || this._changingType) {
      // A type the panel doesn't know says so above the picker
      const problems = this._changingType ? undefined : this._cellProblems().get(this._slot);
      return html`${this._renderProblems(problems)}${this._renderPicker(widget?.type)}`;
    }
    return this._renderWidget(widget, schema);
  }

  private _renderDisplayOverrideTab(
    device: DeviceConfig,
    widget: WidgetConfig | undefined,
    schema: WidgetTypeSchema | undefined
  ) {
    const slot = this._slot;
    const deviceOverrides = this._overridesDraft[device.entry_id] ?? {};
    const override = deviceOverrides[String(slot)] ?? {};
    const hasDeviceOverrides = Object.keys(this._cleanedOverrides(device.entry_id)).length > 0;
    const hasSlotOverride = Boolean(override.entity_id || override.label);
    const defaultEntity =
      widget?.entity_id ||
      (typeof widget?.options?.entity_id === "string" ? widget.options.entity_id : undefined);
    const showEntity =
      Boolean(schema?.needs_entity) ||
      Boolean(defaultEntity) ||
      widget?.type === "html" ||
      widget?.type === "text";
    const showLabel = schema?.uses_label !== false;
    return html`
      <div class="override-banner">
        <div class="override-banner-text">
          <strong>${device.name}</strong>
          <span class="muted">Overrides apply to this display only. Leave blank to inherit from the shared view.</span>
        </div>
        ${hasDeviceOverrides
          ? html`<ha-button
              size="s"
              appearance="plain"
              @click=${() => this._resetDeviceOverrides(device.entry_id)}
              >Reset all</ha-button
            >`
          : nothing}
      </div>
      ${this._renderProblems(this._cellProblems().get(slot))}
      ${this._renderMiniMap()}
      ${!widget?.type || !schema
        ? html`<p class="muted">
            This slot is empty. Switch back to <strong>Shared</strong> to add a widget.
          </p>`
        : html`
            <div class="widget-head">
              ${this._badge(schema)}
              <div class="widget-title">
                <strong>${schema.name}</strong>
                <span class="muted">Slot ${slot + 1} · ${device.name}</span>
              </div>
              ${hasSlotOverride
                ? html`<ha-button
                    size="s"
                    appearance="plain"
                    @click=${() =>
                      this._setSlotOverride(device.entry_id, slot, {
                        entity_id: undefined,
                        label: undefined,
                      })}
                    >Reset slot</ha-button
                  >`
                : nothing}
            </div>
            ${showEntity
              ? html`<ha-selector
                  class="entity-field"
                  .hass=${this.hass}
                  .selector=${{
                    entity: schema.entity_domains ? { domain: schema.entity_domains } : {},
                  }}
                  .value=${override.entity_id ?? ""}
                  .label=${defaultEntity ? `Entity (default: ${defaultEntity})` : "Entity"}
                  .required=${false}
                  @value-changed=${(e: CustomEvent) =>
                    this._setSlotOverride(device.entry_id, slot, {
                      entity_id: (e.detail.value as string) || undefined,
                    })}
                ></ha-selector>`
              : nothing}
            ${showLabel
              ? html`<ha-input
                  class="label-input"
                  label=${widget.label ? `Label (default: ${widget.label})` : "Label override"}
                  hint="Optional. Supports templates like {{ display.area_name }}."
                  .value=${override.label ?? ""}
                  @input=${(e: Event) =>
                    this._setSlotOverride(device.entry_id, slot, {
                      label: (e.target as HTMLInputElement).value || undefined,
                    })}
                ></ha-input>`
              : nothing}
          `}
    `;
  }

  private _badge(schema: WidgetTypeSchema | undefined, size = 40) {
    const color = CATEGORY_COLORS[schema?.category ?? "custom"] ?? CATEGORY_COLORS.custom;
    return html`<span class="icon-badge" style="--size:${size}px;--badge-color:${color}"
      ><ha-icon .icon=${schema?.icon ?? "mdi:widgets"}></ha-icon
    ></span>`;
  }

  private _renderPicker(current?: string) {
    const entries = Object.entries(this.config.widget_types);
    const groups = CATEGORY_ORDER.map((category) => ({
      category,
      items: entries.filter(([, s]) => (s.category ?? "custom") === category),
    })).filter((g) => g.items.length);
    const other = entries.filter(([, s]) => s.category && !CATEGORY_ORDER.includes(s.category));
    if (other.length) groups.push({ category: "custom", items: other });
    // Preview each widget as it renders in a cell the size of this slot.
    const [, , w, h] = this._rects()[this._slot] ?? [0, 0, 1, 1];
    const [slotW, slotH] = [w * 240, h * 240];
    const cell = previewCell(previewSize(slotW, slotH));
    return html`
      <div class="picker-head">
        <div>
          <h3>${current ? "Change widget" : `Add a widget to slot ${this._slot + 1}`}</h3>
          <p class="muted">${current ? "The entity and label carry over." : "Pick what this cell shows."}</p>
        </div>
        ${current
          ? html`<ha-button appearance="plain" @click=${() => (this._changingType = false)}>Cancel</ha-button>`
          : nothing}
      </div>
      ${groups.map(
        (group) => html`<div class="group">
          <div class="group-title">${CATEGORY_TITLES[group.category] ?? "Other"}</div>
          <div class="tiles">
            ${group.items.map(
              ([type, schema]) => html`<button
                class="reset tile focus-ring ${type === current ? "current" : ""}"
                aria-label=${schema.name}
                @click=${() => this._pickType(type)}
              >
                ${this._renderTilePreview(type, schema, slotW, slotH, cell)}
                <span class="tile-text">
                  <span class="tile-name">${schema.name}</span>
                  <span class="tile-desc">${schema.description ?? ""}</span>
                </span>
              </button>`
            )}
          </div>
        </div>`
      )}
    `;
  }

  private _renderTilePreview(
    type: string,
    schema: WidgetTypeSchema,
    slotW: number,
    slotH: number,
    cell: [number, number] | undefined
  ) {
    const url = previewUrl(this.previews.url, this.previews.version, type, slotW, slotH);
    const usable = url && !this._brokenPreviews.has(url);
    return html`<span class="tile-preview">
      ${usable
        ? html`<img
            src=${url}
            alt=""
            loading="lazy"
            style=${cell ? `aspect-ratio:${cell[0]}/${cell[1]}` : ""}
            @error=${() => (this._brokenPreviews = new Set(this._brokenPreviews).add(url))}
          />`
        : this._badge(schema, 40)}
    </span>`;
  }

  private _renderMiniMap() {
    const rects = this._rects();
    if (rects.length < 2) return nothing;
    // Scoped to one display: a cell picks that slot, it never swaps widgets
    // in the shared view behind this display's overrides.
    const scoped = Boolean(this._selectedDeviceId);
    return html`<div class="position">
      <span class="caption">Position</span>
      <div class="minimap" role="group" aria-label="Move to slot">
        ${rects.map(
          ([x, y, w, h], slot) => html`<button
            class="reset mini ${slot === this._slot ? "here" : ""}"
            style="left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%"
            aria-label=${
              slot === this._slot
                ? `Slot ${slot + 1} (here)`
                : scoped
                  ? `Select slot ${slot + 1}`
                  : `Move to slot ${slot + 1}`
            }
            title=${
              slot === this._slot ? "Here" : scoped ? `Slot ${slot + 1}` : `Move to slot ${slot + 1} (swaps)`
            }
            @click=${() => {
              if (slot === this._slot) return;
              if (scoped) {
                this._select(slot);
                return;
              }
              this._swapSlots(this._slot, slot);
              this._slot = slot;
            }}
          ></button>`
        )}
      </div>
    </div>`;
  }

  private _renderWidget(widget: WidgetConfig, schema: WidgetTypeSchema) {
    const slot = this._slot;
    return html`
      <div class="widget-head">
        ${this._badge(schema)}
        <div class="grow">
          <h3>${schema.name}</h3>
          <p class="muted ellipsis">${schema.description ?? ""}</p>
        </div>
        <ha-button appearance="plain" size="s" @click=${() => (this._changingType = true)}>Change</ha-button>
        <gm-menu
          .items=${[{ key: "clear", label: "Clear slot", icon: "mdi:close-circle-outline", danger: true }]}
          @action=${() => this._edit(clearSlot(this._draft, slot))}
        ></gm-menu>
      </div>
      ${this._renderProblems(this._cellProblems().get(slot))}
      ${this._renderMiniMap()}
      ${schema.needs_entity
        ? html`<ha-selector
            class="entity-field"
            .hass=${this.hass}
            .selector=${{ entity: schema.entity_domains ? { domain: schema.entity_domains } : {} }}
            .value=${widget.entity_id ?? ""}
            .label=${"Entity"}
            .required=${true}
            @value-changed=${(e: CustomEvent) =>
              this._edit(setWidget(this._draft, slot, { entity_id: e.detail.value || undefined }))}
          ></ha-selector>`
        : nothing}
      ${schema.uses_label === false
        ? nothing
        : html`<ha-input
            class="label-input"
            label="Label"
            hint="Optional. Supports templates."
            .value=${widget.label ?? ""}
            @input=${(e: Event) =>
              this._editText(
                setWidget(this._draft, slot, { label: (e.target as HTMLInputElement).value }),
                `label:${slot}`
              )}
          ></ha-input>`}
      ${schema.options?.length
        ? html`<gm-widget-options
            .hass=${this.hass}
            .schema=${schema}
            .widget=${widget}
            @option-change=${(e: CustomEvent<{ key: string; value: unknown }>) =>
              this._edit(setOption(this._draft, slot, e.detail.key, e.detail.value))}
          ></gm-widget-options>`
        : nothing}
    `;
  }

  private _renderViewTab() {
    const layouts = Object.entries(this.config.layout_types);
    return html`
      <div class="group">
        <div class="group-title">Layout</div>
        <div class="layout-tiles" role="radiogroup" aria-label="Layout">
          ${layouts.map(
            ([key, info]) => html`<button
              class="reset layout-tile focus-ring ${this._draft.layout === key ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.layout === key ? "true" : "false"}
              aria-label=${info.name}
              title="${info.name} · ${plural(info.slots, "slot")}"
              @click=${() => this._setLayout(key)}
            >
              <svg viewBox="0 0 1 1" aria-hidden="true">
                ${info.rects.map(
                  ([x, y, w, h]) =>
                    svg`<rect x=${x + 0.01} y=${y + 0.01} width=${Math.max(w - 0.02, 0.01)} height=${Math.max(h - 0.02, 0.01)} rx="0.04"></rect>`
                )}
              </svg>
              <span class="tile-name">${info.name}</span>
              <span class="tile-desc">${plural(info.slots, "slot")}</span>
            </button>`
          )}
        </div>
      </div>
      <div class="group">
        <div class="group-title">Theme</div>
        <div class="theme-tiles" role="radiogroup" aria-label="Theme">
          ${Object.entries(this.config.themes).map(([key, name]) => {
            const src = this._themeTile(key);
            return html`<button
              class="reset theme-tile focus-ring ${this._draft.theme === key ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.theme === key ? "true" : "false"}
              aria-label=${name}
              @click=${() => this._edit({ ...this._draft, theme: key })}
            >
              ${src ? html`<img src=${src} alt="" />` : html`<span class="skeleton"></span>`}
              <span class="tile-name">${name}</span>
            </button>`;
          })}
        </div>
      </div>
    `;
  }

  static styles = [
    shared,
    css`
      :host {
        display: flex;
        flex-direction: column;
        height: 100%;
      }
      .toolbar {
        display: flex;
        align-items: center;
        gap: 8px;
        height: var(--header-height, 56px);
        padding: 0 12px 0 4px;
        flex: none;
        background: var(--app-header-background-color, var(--primary-background-color));
        color: var(--app-header-text-color, var(--primary-text-color));
        border-bottom: var(--app-header-border-bottom, 1px solid var(--divider-color));
      }
      .title-input {
        flex: 1;
        min-width: 0;
        font: inherit;
        font-size: 20px;
        line-height: 28px;
        color: inherit;
        background: transparent;
        border: 0;
        border-bottom: 2px solid transparent;
        padding: 4px 4px 2px;
        border-radius: 4px 4px 0 0;
      }
      .title-input:hover {
        border-bottom-color: var(--divider-color);
      }
      .title-input:focus {
        outline: none;
        border-bottom-color: var(--primary-color);
        background: var(--secondary-background-color);
      }
      .unsaved {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 13px;
        color: var(--secondary-text-color);
        white-space: nowrap;
      }
      .dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--warning-color, #ffa600);
      }
      .content {
        flex: 1;
        overflow: auto;
      }
      .layout {
        max-width: 1280px;
        margin: 0 auto;
        padding: 24px;
        display: grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap: 32px;
        align-items: start;
      }
      .narrow .layout {
        grid-template-columns: minmax(0, 1fr);
        padding: 0 12px 24px;
        gap: 12px;
      }
      .narrow .unsaved-text {
        display: none;
      }
      .stage {
        position: sticky;
        top: 24px;
      }
      .narrow .stage {
        top: 0;
        z-index: 2;
        margin: 0 -12px;
        padding: 12px 12px 8px;
        background: var(--primary-background-color);
        border-bottom: 1px solid var(--divider-color);
      }
      .stage-inner {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 12px;
      }
      .wide .stage-inner {
        align-items: flex-start;
      }
      .stage-inner ha-alert {
        width: 100%;
        max-width: 528px;
      }
      .anim-badge {
        position: absolute;
        left: 6px;
        top: 6px;
        z-index: 2;
        display: flex;
        align-items: center;
        gap: 2px;
        padding: 1px 6px 1px 3px;
        border-radius: 9px;
        font-size: 11px;
        line-height: 16px;
        color: #fff;
        background: rgba(0, 0, 0, 0.55);
        pointer-events: none;
        --mdc-icon-size: 12px;
      }
      .sr-only {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }
      .stage-caption {
        text-align: center;
        font-size: 14px;
        line-height: 20px;
      }
      .wide .stage-caption {
        text-align: left;
      }
      .narrow .stage-caption {
        display: none;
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
      .cell-problems ul {
        margin: 0;
        padding-inline-start: 18px;
      }
      .cell-problems li + li {
        margin-top: 4px;
      }
      .screen-empty {
        display: flex;
        align-items: center;
        justify-content: center;
      }
      ha-card {
        overflow: hidden;
      }
      .tabs {
        display: flex;
        border-bottom: 1px solid var(--divider-color);
        padding: 0 8px;
      }
      .tab {
        position: relative;
        padding: 14px 16px;
        font-size: 14px;
        font-weight: 500;
        color: var(--secondary-text-color);
      }
      .tab.active {
        color: var(--primary-color);
      }
      .tab.active::after {
        content: "";
        position: absolute;
        left: 12px;
        right: 12px;
        bottom: 0;
        height: 3px;
        border-radius: 3px 3px 0 0;
        background: var(--primary-color);
      }
      .panel {
        display: flex;
        flex-direction: column;
        gap: 20px;
        padding: 20px;
      }
      .narrow .panel {
        padding: 16px;
      }
      h3 {
        font-size: 16px;
        font-weight: 500;
        line-height: 24px;
      }
      .muted {
        font-size: 13px;
      }
      .picker-head,
      .widget-head {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .picker-head > div {
        flex: 1;
      }
      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }
      .group-title,
      .caption {
        font-size: 12px;
        font-weight: 500;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: var(--secondary-text-color);
      }
      .tiles {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
        gap: 10px;
      }
      .tile {
        display: flex;
        flex-direction: column;
        align-items: stretch;
        gap: 8px;
        padding: 8px 8px 10px;
        border: 1px solid var(--divider-color);
        border-radius: 12px;
        background: var(--card-background-color);
        text-align: left;
        transition: background 0.12s, border-color 0.12s;
      }
      /* A little screen: the widget as it renders in a cell this size. */
      .tile-preview {
        display: flex;
        align-items: center;
        justify-content: center;
        height: 104px;
        padding: 6px;
        border-radius: 8px;
        background: #000;
        box-sizing: border-box;
      }
      .tile-preview img {
        display: block;
        max-width: 100%;
        max-height: 100%;
        border-radius: 4px;
      }
      .tile .tile-text {
        padding: 0 4px;
      }
      .tile:hover {
        background: var(--secondary-background-color);
      }
      .tile.current,
      .layout-tile.current,
      .theme-tile.current {
        border-color: var(--primary-color);
        box-shadow: inset 0 0 0 1px var(--primary-color);
        background: var(--gm-tint);
      }
      .tile-text {
        display: flex;
        flex-direction: column;
        min-width: 0;
      }
      .tile-name {
        font-size: 14px;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .tile-desc {
        font-size: 12px;
        line-height: 16px;
        color: var(--secondary-text-color);
      }
      .position {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .minimap {
        position: relative;
        width: 64px;
        height: 64px;
        border-radius: 8px;
        background: var(--gm-bezel);
      }
      .mini {
        position: absolute;
        padding: 0;
        border: 2px solid var(--gm-bezel);
        border-radius: 5px;
        background: rgba(255, 255, 255, 0.22);
        cursor: pointer;
      }
      .mini:hover {
        background: rgba(255, 255, 255, 0.45);
      }
      .mini.here {
        background: var(--primary-color);
        cursor: default;
      }
      .entity-field,
      .label-input {
        display: block;
      }
      .layout-tiles {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
        gap: 8px;
      }
      .layout-tile,
      .theme-tile {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 6px;
        padding: 10px 6px 8px;
        border: 1px solid var(--divider-color);
        border-radius: 12px;
        text-align: center;
      }
      .layout-tile:hover,
      .theme-tile:hover {
        background: var(--secondary-background-color);
      }
      .layout-tile svg {
        width: 44px;
        height: 44px;
        border-radius: 6px;
        background: var(--gm-bezel);
        padding: 2px;
      }
      .layout-tile rect {
        fill: rgba(255, 255, 255, 0.55);
      }
      .layout-tile.current rect {
        fill: var(--primary-color);
      }
      .layout-tile .tile-name {
        font-size: 12px;
        line-height: 16px;
      }
      .layout-tile .tile-desc {
        font-size: 11px;
      }
      .theme-tiles {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
        gap: 8px;
      }
      .theme-tile img,
      .theme-tile .skeleton {
        display: block;
        width: 100%;
        aspect-ratio: 1;
        border-radius: 6px;
        background-color: #000;
      }
      .theme-tile .tile-name {
        font-size: 12px;
      }
      .display-scope {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 6px;
        max-width: 100%;
      }
      .scope-select {
        width: min(100%, 340px);
      }
      .scope-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        max-width: 180px;
        padding: 6px 12px;
        border-radius: 999px;
        border: 1px solid var(--divider-color);
        background: var(--card-background-color);
        color: var(--secondary-text-color);
        font-size: 13px;
        font-weight: 500;
        --mdc-icon-size: 16px;
        transition: border-color 0.12s, background 0.12s, color 0.12s;
      }
      .scope-pill:hover {
        border-color: var(--primary-color);
        color: var(--primary-text-color);
      }
      .scope-pill.active {
        border-color: var(--primary-color);
        background: color-mix(in srgb, var(--primary-color) 16%, transparent);
        color: var(--primary-color);
      }
      .scope-dot {
        flex: none;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--primary-color);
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
      .override-banner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding: 10px 12px;
        border-radius: 10px;
        border: 1px solid color-mix(in srgb, var(--primary-color) 35%, var(--divider-color));
        background: color-mix(in srgb, var(--primary-color) 10%, transparent);
        font-size: 12px;
        line-height: 1.4;
      }
      .override-banner-text {
        display: flex;
        flex-direction: column;
        gap: 2px;
      }
      .override-banner ha-button {
        flex: none;
        white-space: nowrap;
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
        transition: opacity 0.14s ease, transform 0.14s ease, background 0.14s ease, border-color 0.14s ease;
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
    "gm-view-editor": GmViewEditor;
  }
}
