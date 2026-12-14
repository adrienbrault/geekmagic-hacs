/**
 * TypeScript type definitions for GeekMagic panel.
 */

// Home Assistant types (subset of what we need)
export interface HomeAssistant {
  connection: Connection;
  states: Record<string, HassEntity>;
  user?: HassUser;
  language: string;
  locale: HassLocale;
  callService(
    domain: string,
    service: string,
    data?: Record<string, unknown>
  ): Promise<unknown>;
  hassUrl(path?: string): string;
}

export interface Connection {
  sendMessagePromise<T>(message: MessageBase): Promise<T>;
}

export interface MessageBase {
  type: string;
  [key: string]: unknown;
}

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, unknown>;
  last_changed: string;
  last_updated: string;
}

export interface HassUser {
  id: string;
  name: string;
  is_admin: boolean;
}

export interface HassLocale {
  language: string;
  number_format: string;
}

// Panel info passed by HA
export interface PanelInfo {
  config: Record<string, unknown>;
  url_path: string;
  title: string;
  icon: string;
}

// Route info
export interface Route {
  path: string;
  prefix: string;
}

// GeekMagic specific types
export type Rect = [number, number, number, number];

export interface ViewConfig {
  id: string;
  name: string;
  layout: string;
  theme: string;
  widgets: WidgetConfig[];
  /** Normalized [x, y, w, h] rects when layout === "custom". */
  custom_slots?: Rect[];
  created_at?: string;
  updated_at?: string;
}

export interface WidgetConfig {
  type: string;
  slot: number;
  entity_id?: string;
  label?: string;
  color?: [number, number, number];
  options?: Record<string, unknown>;
}

/** Home Assistant's ConfigEntryState values. */
export type ConfigEntryState =
  | "loaded"
  | "setup_error"
  | "migration_error"
  | "setup_retry"
  | "not_loaded"
  | "failed_unload"
  | "setup_in_progress"
  | "unload_in_progress";

/**
 * One configured display. Every config entry is listed, loaded or not; for
 * one that isn't loaded, the fields only a running display knows are null
 * (and ``entities`` empty).
 */
export interface SlotOverride {
  entity_id?: string;
  label?: string;
}

/** Slot index (stringified) -> per-display overrides for one view. */
export type ViewOverrides = Record<string, SlotOverride>;

export interface DeviceConfig {
  entry_id: string;
  /** Home Assistant device registry id (for linking to /config/devices/device/:id). */
  device_id?: string | null;
  name: string;
  host: string;
  assigned_views: string[];
  /** Assigned views View Cycling and next/previous step over. */
  skipped_views: string[];
  /** Per-display slot overrides keyed by view id. */
  view_overrides?: Record<string, ViewOverrides>;
  current_view_index: number | null;
  brightness: number | null;
  refresh_interval: number;
  cycle_interval: number;
  online: boolean;
  /** The config entry's state; anything but "loaded" has no live device. */
  state?: ConfigEntryState;
  /** Why the entry isn't loaded (e.g. "Could not connect to …"), if known. */
  reason?: string | null;
  /** Disabled by the user in Settings → Devices & services. */
  disabled?: boolean;
  /** "custom" (our views) or "builtin" (a firmware screen). */
  display_mode?: string | null;
  /** The assigned view on screen; null in a built-in mode. */
  current_view_id?: string | null;
  builtin_mode?: string | null;
  /** Native display resolution in px (240×240 for Ultra/Pro, 480×272 for Max). */
  width?: number;
  height?: number;
  /** Entity ids of the device's controls, resolved from the registry. */
  entities?: DeviceEntities;
}

export interface DeviceEntities {
  display?: string;
  brightness?: string;
  cycle_interval?: string;
  view_cycling?: string;
  active?: string;
  status?: string;
  /** The Animations switch: off, animated views go out as a still. */
  animations?: string;
  preview?: string;
}

export type WidgetCategory = "values" | "home" | "time" | "history" | "pictures" | "custom";

export interface WidgetTypeSchema {
  name: string;
  icon?: string;
  category?: WidgetCategory;
  description?: string;
  /** False when the widget ignores the slot label. */
  uses_label?: boolean;
  needs_entity: boolean;
  entity_domains?: string[];
  options: WidgetOption[];
}

export interface WidgetOption {
  key: string;
  type:
    | "boolean"
    | "select"
    | "number"
    | "text"
    | "textarea"
    | "icon"
    | "color"
    | "entity"
    | "timezone"
    | "thresholds"
    | "progress_items"
    | "status_entities";
  label: string;
  default?: unknown;
  options?: string[];
  min?: number;
  max?: number;
  placeholder?: string;
  /** Shown only when every key's current value is one of its list. */
  visible_when?: Record<string, unknown[]>;
}

// Complex option types for array editors
export interface ProgressItem {
  entity_id: string;
  label?: string;
  target?: number;
  color?: [number, number, number];
  icon?: string;
  unit?: string;
}

export interface StatusEntity {
  entity_id: string;
  label?: string;
  icon?: string;
}

export interface ColorThreshold {
  value: number;
  color: [number, number, number];
}

export interface LayoutTypeInfo {
  slots: number;
  name: string;
  /** Slot rects as screen fractions [x, y, w, h]. */
  rects: [number, number, number, number][];
}

export interface GeekMagicConfig {
  widget_types: Record<string, WidgetTypeSchema>;
  layout_types: Record<string, LayoutTypeInfo>;
  themes: Record<string, string>;
}

export interface EntityInfo {
  entity_id: string;
  name: string;
  state: string;
  unit?: string;
  device_class?: string;
  area?: string;
  device?: string;
  domain: string;
  icon?: string;
}

// WebSocket response types
export interface ViewsListResponse {
  views: ViewConfig[];
}

export interface ViewResponse {
  view: ViewConfig;
  view_id?: string;
}

export interface DevicesListResponse {
  devices: DeviceConfig[];
}

export interface PreviewResponse {
  image: string;
  content_type: string;
  width: number;
  height: number;
  /** Pixel rects [x1, y1, x2, y2] of each slot as drawn. */
  slots?: [number, number, number, number][];
  /** The view has animated widgets (it can be played with ``animate``). */
  animatable: boolean;
  /** This image is the animation (a GIF), not a still. */
  animated: boolean;
  /** Asked to animate, but the GIF is over the device's upload budget. */
  too_large: boolean;
  /** Size of the GIF when one was encoded (null for a still render). */
  gif_bytes: number | null;
  /** The device's upload budget. */
  max_bytes: number;
  /** What is wrong with each cell: asked for (``problems``), with a still. */
  problems?: PreviewProblem[];
}

/**
 * One thing wrong with one cell (backend: problems.py), as the AI tools
 * report it: its kind, that kind's fields, and the agents' wording.
 */
export interface PreviewProblem {
  slot: number;
  kind: string;
  /** How the AI tools word it; shown for a kind the panel doesn't phrase. */
  message: string;
  entity_id?: string;
  state?: string;
  /** The widget type a number is missing for (not_numeric). */
  widget?: string;
  /** A widget type that doesn't exist (unknown_type). */
  type?: string;
  option?: string;
  value?: unknown;
  accepted?: unknown[];
  min?: number | null;
  max?: number | null;
  /** Names a template uses that don't exist here. */
  names?: string[];
  /** Text the cell cuts off, and how many px past its edge (when measured). */
  texts?: string[];
  px?: number[];
}

export interface EntitiesListResponse {
  entities: EntityInfo[];
  total: number;
  has_more: boolean;
}
