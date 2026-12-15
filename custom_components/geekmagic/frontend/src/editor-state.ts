/**
 * Pure, framework-free state manager for the view editor.
 *
 * Owns the working draft, per-display slot overrides, undo history,
 * typing-burst coalescing, dirty calculation, and save bookkeeping.
 * Zero Lit or DOM imports so it is directly testable in Vitest.
 */
import type { DeviceConfig, SlotOverride, ViewConfig, ViewOverrides } from "./types";
import { cloneView } from "./view-ops";

export interface UndoEntry {
  view: ViewConfig;
  overrides: Record<string, ViewOverrides>;
}

const MAX_UNDO = 40;

export class EditorState {
  private _draft: ViewConfig;
  private _saved: string;
  private _overrides: Record<string, ViewOverrides>;
  private _savedOverrides: string;
  private _undoStack: UndoEntry[] = [];
  private _typingField: string | null = null;
  private _dirtyCache: {
    draft: ViewConfig;
    overrides: Record<string, ViewOverrides>;
    devices: DeviceConfig[];
    saved: string;
    savedOverrides: string;
    value: boolean;
  } | null = null;

  constructor(view: ViewConfig, devices: DeviceConfig[] = []) {
    this._draft = cloneView(view);
    this._saved = JSON.stringify(this._draft);
    this._overrides = this._initOverrides(view.id, devices);
    this._savedOverrides = JSON.stringify(this.allCleanedOverrides(devices));
  }

  get draft(): ViewConfig {
    return this._draft;
  }

  get overrides(): Record<string, ViewOverrides> {
    return this._overrides;
  }

  get undoCount(): number {
    return this._undoStack.length;
  }

  get canUndo(): boolean {
    return this._undoStack.length > 0;
  }

  /** True when the shared view or any display's overrides differ from saved. */
  dirty(devices: DeviceConfig[]): boolean {
    const cached = this._dirtyCache;
    if (
      cached &&
      cached.draft === this._draft &&
      cached.overrides === this._overrides &&
      cached.devices === devices &&
      cached.saved === this._saved &&
      cached.savedOverrides === this._savedOverrides
    ) {
      return cached.value;
    }
    const value =
      JSON.stringify(this._draft) !== this._saved ||
      JSON.stringify(this.allCleanedOverrides(devices)) !== this._savedOverrides;
    this._dirtyCache = {
      draft: this._draft,
      overrides: this._overrides,
      devices,
      saved: this._saved,
      savedOverrides: this._savedOverrides,
      value,
    };
    return value;
  }

  cleanedOverrides(entryId: string): ViewOverrides {
    const raw = this._overrides[entryId] ?? {};
    const cleaned: ViewOverrides = {};
    for (const [slot, entry] of Object.entries(raw)) {
      const next: SlotOverride = {};
      if (entry.entity_id?.trim()) next.entity_id = entry.entity_id.trim();
      if (entry.label?.trim()) next.label = entry.label.trim();
      if (Object.keys(next).length) cleaned[slot] = next;
    }
    return cleaned;
  }

  allCleanedOverrides(devices: DeviceConfig[]): Record<string, ViewOverrides> {
    const out: Record<string, ViewOverrides> = {};
    for (const device of this._assignedDevices(devices)) {
      const cleaned = this.cleanedOverrides(device.entry_id);
      if (Object.keys(cleaned).length) out[device.entry_id] = cleaned;
    }
    return out;
  }

  edit(next: ViewConfig, opts?: { record?: boolean }): void {
    const record = opts?.record ?? true;
    if (record) {
      this._pushUndo(this._draft);
      // A recorded edit ends any typing burst: the next keystroke in a
      // field starts a new undo step instead of continuing the old one.
      this._typingField = null;
    }
    this._draft = next;
  }

  /**
   * A text edit: one undo snapshot per typing burst rather than per keystroke.
   * Call ``flushTyping()`` when the burst expires (e.g. debounce timeout).
   */
  editText(next: ViewConfig, field: string): void {
    const fresh = this._typingField !== field;
    this.edit(next, { record: fresh });
    if (fresh) this._typingField = field;
  }

  flushTyping(): void {
    this._typingField = null;
  }

  /** A divider drag ended somewhere new: record one undo step and end typing burst. */
  commitResize(view: ViewConfig, before: ViewConfig): void {
    this._typingField = null;
    this._pushUndo(before);
    this._draft = view;
  }

  /**
   * Apply a layout-changing edit (split, merge, swap) and remap per-display
   * slot overrides. Records the undo snapshot BEFORE remapping overrides so
   * ``undo()`` restores both ``draft`` and the pre-remap ``overrides``.
   */
  applyLayoutChange(next: ViewConfig, remap: (slot: number) => number): void {
    this.edit(next, { record: true });
    const out: Record<string, ViewOverrides> = {};
    for (const [entryId, overrides] of Object.entries(this._overrides)) {
      const mapped: ViewOverrides = {};
      // Two slots landing on one (a merge) go to the last write, so descending
      // order ensures the lower-indexed surviving slot wins over the dropped one.
      for (const key of Object.keys(overrides).sort((a, b) => Number(b) - Number(a))) {
        mapped[String(remap(Number(key)))] = overrides[key];
      }
      if (Object.keys(mapped).length) out[entryId] = mapped;
    }
    this._overrides = out;
  }

  undo(): UndoEntry | null {
    if (!this._undoStack.length) return null;
    const prev = this._undoStack[this._undoStack.length - 1];
    this._undoStack = this._undoStack.slice(0, -1);
    this._typingField = null;
    this._draft = prev.view;
    this._overrides = prev.overrides;
    return prev;
  }

  setSlotOverride(entryId: string, slot: number, patch: Partial<SlotOverride>): void {
    const key = String(slot);
    const prevDevice = this._overrides[entryId] ?? {};
    const merged: SlotOverride = { ...(prevDevice[key] ?? {}), ...patch };
    const next: SlotOverride = {};
    // Preserve raw input (including trailing spaces while typing); cleanedOverrides() trims on save/render.
    if (merged.entity_id) next.entity_id = merged.entity_id;
    if (merged.label) next.label = merged.label;
    const nextDevice = { ...prevDevice };
    if (Object.keys(next).length) nextDevice[key] = next;
    else delete nextDevice[key];
    const nextAll = { ...this._overrides };
    if (Object.keys(nextDevice).length) nextAll[entryId] = nextDevice;
    else delete nextAll[entryId];
    this._overrides = nextAll;
  }

  resetDeviceOverrides(entryId: string): void {
    if (!this._overrides[entryId]) return;
    const nextAll = { ...this._overrides };
    delete nextAll[entryId];
    this._overrides = nextAll;
  }

  isViewDirty(): boolean {
    return JSON.stringify(this._draft) !== this._saved;
  }

  changedOverrideDevices(devices: DeviceConfig[]): DeviceConfig[] {
    const currentOverrides = this.allCleanedOverrides(devices);
    const savedNow = JSON.parse(this._savedOverrides) as Record<string, ViewOverrides>;
    return this._assignedDevices(devices).filter(
      (d) =>
        JSON.stringify(currentOverrides[d.entry_id] ?? {}) !==
        JSON.stringify(savedNow[d.entry_id] ?? {})
    );
  }

  markViewSaved(saved: ViewConfig): void {
    this._saved = JSON.stringify(saved);
  }

  markDeviceOverridesSaved(
    devices: DeviceConfig[],
    entryId: string,
    saved: ViewOverrides | undefined
  ): void {
    const savedNow = JSON.parse(this._savedOverrides) as Record<string, ViewOverrides>;
    if (saved && Object.keys(saved).length) savedNow[entryId] = saved;
    else delete savedNow[entryId];
    // Rebuild in assignedDevices order so JSON.stringify matches allCleanedOverrides().
    const ordered: Record<string, ViewOverrides> = {};
    for (const d of this._assignedDevices(devices)) {
      if (savedNow[d.entry_id]) ordered[d.entry_id] = savedNow[d.entry_id];
    }
    this._savedOverrides = JSON.stringify(ordered);
  }

  private _assignedDevices(devices: DeviceConfig[]): DeviceConfig[] {
    return devices.filter((d) => d.assigned_views.includes(this._draft.id));
  }

  private _initOverrides(
    viewId: string,
    devices: DeviceConfig[]
  ): Record<string, ViewOverrides> {
    const initial: Record<string, ViewOverrides> = {};
    for (const device of devices) {
      if (!device.assigned_views.includes(viewId)) continue;
      const existing = device.view_overrides?.[viewId];
      if (!existing || !Object.keys(existing).length) continue;
      const copy: ViewOverrides = {};
      for (const [slot, entry] of Object.entries(existing)) {
        copy[slot] = { ...entry };
      }
      initial[device.entry_id] = copy;
    }
    return initial;
  }

  private _cloneOverrides(): Record<string, ViewOverrides> {
    return JSON.parse(JSON.stringify(this._overrides)) as Record<string, ViewOverrides>;
  }

  private _pushUndo(view: ViewConfig): void {
    this._undoStack = [
      ...this._undoStack.slice(-(MAX_UNDO - 1)),
      { view: cloneView(view), overrides: this._cloneOverrides() },
    ];
  }
}
