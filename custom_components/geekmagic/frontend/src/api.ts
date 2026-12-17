/** Typed calls to the integration's websocket API and HA services. */
import type {
  DeviceConfig,
  FontSettings,
  GeekMagicConfig,
  HomeAssistant,
  PreviewResponse,
  ViewConfig,
  ViewOverrides,
} from "./types";

export type ViewDraft = Pick<ViewConfig, "layout" | "theme" | "widgets" | "custom_slots">;

export class GeekMagicApi {
  constructor(private readonly hass: () => HomeAssistant) {}

  private send<T>(message: Record<string, unknown> & { type: string }): Promise<T> {
    return this.hass().connection.sendMessagePromise<T>(message);
  }

  config(): Promise<GeekMagicConfig> {
    return this.send({ type: "geekmagic/config" });
  }

  async setFontSettings(settings: FontSettings): Promise<FontSettings> {
    return (
      await this.send<{ settings: FontSettings }>({ type: "geekmagic/fonts/set", settings })
    ).settings;
  }

  async views(): Promise<ViewConfig[]> {
    return (await this.send<{ views: ViewConfig[] }>({ type: "geekmagic/views/list" })).views;
  }

  async devices(): Promise<DeviceConfig[]> {
    return (await this.send<{ devices: DeviceConfig[] }>({ type: "geekmagic/devices/list" }))
      .devices;
  }

  async createView(name: string): Promise<ViewConfig> {
    const result = await this.send<{ view: ViewConfig }>({
      type: "geekmagic/views/create",
      name,
      layout: "grid_2x2",
      theme: "watchos",
      widgets: [],
    });
    return result.view;
  }

  updateView(view: ViewConfig): Promise<unknown> {
    return this.send({
      type: "geekmagic/views/update",
      view_id: view.id,
      name: view.name,
      layout: view.layout,
      theme: view.theme,
      widgets: view.widgets,
      custom_slots: view.layout === "custom" ? (view.custom_slots ?? null) : null,
    });
  }

  deleteView(viewId: string): Promise<unknown> {
    return this.send({ type: "geekmagic/views/delete", view_id: viewId });
  }

  async duplicateView(viewId: string): Promise<ViewConfig> {
    return (
      await this.send<{ view: ViewConfig }>({ type: "geekmagic/views/duplicate", view_id: viewId })
    ).view;
  }

  assignViews(entryId: string, viewIds: string[]): Promise<unknown> {
    return this.send({
      type: "geekmagic/devices/assign_views",
      entry_id: entryId,
      view_ids: viewIds,
    });
  }

  /** Include a view in View Cycling (``cycle``) or skip it. */
  setViewCycling(entryId: string, viewId: string, cycle: boolean): Promise<{ skipped_views: string[] }> {
    return this.send({
      type: "geekmagic/devices/set_view_cycling",
      entry_id: entryId,
      view_id: viewId,
      cycle,
    });
  }

  /** Set per-display slot overrides (entity_id / label) for one assigned view. */
  setViewOverrides(
    entryId: string,
    viewId: string,
    overrides: ViewOverrides
  ): Promise<{ view_overrides: Record<string, ViewOverrides> }> {
    return this.send({
      type: "geekmagic/devices/set_view_overrides",
      entry_id: entryId,
      view_id: viewId,
      overrides,
    });
  }

  showView(entryId: string, viewId: string): Promise<unknown> {
    return this.send({ type: "geekmagic/devices/show_view", entry_id: entryId, view_id: viewId });
  }

  /**
   * The view as the device shows it; ``animate`` plays an animated view (a
   * GIF). ``problems`` also says what is wrong with each cell: for the
   * editor's preview only, as the checks lay HTML cells out again.
   */
  render(
    view: ViewDraft,
    {
      animate = false,
      problems = false,
      entryId,
      overrides,
    }: {
      animate?: boolean;
      problems?: boolean;
      entryId?: string;
      overrides?: ViewOverrides;
    } = {}
  ): Promise<PreviewResponse> {
    return this.send({
      type: "geekmagic/preview/render",
      view_config: {
        layout: view.layout,
        theme: view.theme,
        widgets: view.widgets,
        ...(view.layout === "custom" && view.custom_slots
          ? { custom_slots: view.custom_slots }
          : {}),
      },
      ...(animate ? { animate: true } : {}),
      ...(problems ? { problems: true } : {}),
      ...(entryId ? { entry_id: entryId } : {}),
      ...(overrides && Object.keys(overrides).length ? { overrides } : {}),
    });
  }

  callService(domain: string, service: string, data: Record<string, unknown>): Promise<unknown> {
    return this.hass().callService(domain, service, data);
  }
}

/** Run ``tasks`` with at most ``limit`` in flight. */
export async function limited<T>(
  items: T[],
  limit: number,
  task: (item: T) => Promise<void>
): Promise<void> {
  const queue = [...items];
  const workers = Array.from({ length: Math.min(limit, queue.length) }, async () => {
    while (queue.length) await task(queue.shift() as T);
  });
  await Promise.all(workers);
}

export const pngUrl = (base64: string) => `data:image/png;base64,${base64}`;

/** A preview as a data URL, in whatever format it came (PNG or GIF). */
export const imageUrl = (preview: Pick<PreviewResponse, "image" | "content_type">) =>
  `data:${preview.content_type};base64,${preview.image}`;
