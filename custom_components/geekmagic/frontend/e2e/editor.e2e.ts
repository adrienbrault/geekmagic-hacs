/**
 * The View Editor must never lose or silently fail to save work, and what
 * it saves must reach the device.
 */
import {
  backButton,
  callService,
  editorName,
  entityAttribute,
  entityState,
  expect,
  fakeDevice,
  hassReady,
  openEditor,
  saveButton,
  selectSlot,
  slotLabel,
  test,
  toast,
  ws,
  type Device,
  type View,
} from "./fixtures";

test.describe("leaving the editor", () => {
  test("asks before discarding unsaved edits", async ({ page, view }) => {
    await openEditor(page, view.name);
    await selectSlot(page, 1);
    await slotLabel(page).fill("Living room");

    await backButton(page).click();
    const dialog = page.getByRole("dialog", { name: "Discard unsaved changes?" });
    await expect(dialog).toBeVisible();

    await page.getByRole("button", { name: "Keep editing" }).click();
    await expect(dialog).toBeHidden();
    await expect(slotLabel(page)).toHaveValue("Living room");

    await backButton(page).click();
    await page.getByRole("button", { name: "Discard" }).click();
    await expect(editorName(page)).toBeHidden();

    await openEditor(page, view.name);
    await selectSlot(page, 1);
    await expect(slotLabel(page)).toHaveValue("Room");
  });

  test("leaves straight away when nothing changed", async ({ page, view }) => {
    await openEditor(page, view.name);
    await backButton(page).click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(editorName(page)).toBeHidden();
  });

  // The list and the editor used to share one scroller (fixed in #248). Each
  // page now renders its own, so this guards the structure from regressing.
  test("opens at the top even when the list was scrolled", async ({ page, view }) => {
    const card = page.locator("ha-card.view-card", { hasText: view.name });
    await card.scrollIntoViewIfNeeded();
    // The list really is scrolled, so the editor can't be at the top by luck.
    expect(await page.locator("geekmagic-panel").locator(".content").first().evaluate((el) => el.scrollTop)).toBeGreaterThan(0);
    await card.click();
    await expect(editorName(page)).toHaveValue(view.name);
    await expect(page.locator("gm-screen").first()).toBeInViewport();
  });
});

test.describe("saving", () => {
  test("stays in the editor and confirms", async ({ page, view }) => {
    await openEditor(page, view.name);
    await selectSlot(page, 1);
    await slotLabel(page).fill("Living room");
    await saveButton(page).click();

    await expect(toast(page, `Saved "${view.name}"`)).toBeVisible();
    await expect(editorName(page)).toBeVisible();

    const { view: stored } = await ws<{ view: View }>(page, {
      type: "geekmagic/views/get",
      view_id: view.id,
    });
    expect(stored.widgets.find((w) => w.slot === 1)?.label).toBe("Living room");

    // Saved, so nothing to discard on the way out.
    await backButton(page).click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(editorName(page)).toBeHidden();
  });

  test("says so when the save fails, and keeps the edits", async ({ page, view }) => {
    await openEditor(page, view.name);
    await selectSlot(page, 1);
    await slotLabel(page).fill("Living room");
    // Deleted elsewhere (another tab, another user) while being edited.
    await ws(page, { type: "geekmagic/views/delete", view_id: view.id });

    await saveButton(page).click();
    await expect(toast(page, `Couldn't save "${view.name}"`)).toBeVisible();
    await expect(editorName(page)).toBeVisible();
    await expect(slotLabel(page)).toHaveValue("Living room");
  });
});

test.describe("a Status List built in the editor", () => {
  test("is saved in the panel's row shape and reaches the device", async ({ page, view }) => {
    const devices = await ws<{ devices: Device[] }>(page, { type: "geekmagic/devices/list" });
    const device = devices.devices[0];
    const originalViews = device.assigned_views;

    try {
      await openEditor(page, view.name);
      await selectSlot(page, 2);
      await page.getByRole("button", { name: "Status List", exact: true }).click();
      await page.getByText("Add Status Entity").click();
      await page.locator(".array-item-content ha-selector").first().click();
      // Type into the picker's own search box: stray keystrokes open HA's quick bar.
      const search = page.getByPlaceholder("Search", { exact: true });
      await search.fill("Bed Light");
      // The picker's virtualized list never settles for a click; Enter picks the match.
      await expect(page.locator("ha-combo-box-item", { hasText: "Bed Light" })).toBeVisible();
      await page.keyboard.press("ArrowDown");
      await page.keyboard.press("Enter");
      // The row is named after what it shows, not "Entity 1".
      await expect(page.locator(".array-item-title", { hasText: "Bed Light" })).toBeVisible();
      await saveButton(page).click();
      await expect(toast(page, `Saved "${view.name}"`)).toBeVisible();

      const { view: stored } = await ws<{ view: View }>(page, {
        type: "geekmagic/views/get",
        view_id: view.id,
      });
      const statusList = stored.widgets.find((w) => w.slot === 2) as {
        options: { entities: { entity_id: string }[] };
      };
      expect(statusList.options.entities).toEqual([{ entity_id: "light.bed_light" }]);

      // Put it on the screen.
      await ws(page, {
        type: "geekmagic/devices/assign_views",
        entry_id: device.entry_id,
        view_ids: [...originalViews, view.id],
      });
      await expect
        .poll(() => entityAttribute(page, "select.fake_display_display", "options"), {
          timeout: 20_000,
        })
        .toContain(view.name);
      // Let the refresh the assignment triggered land first, so the upload
      // counted below can't be the previous screen's. (Waiting for a second
      // upload instead took ~20s: identical frames aren't re-sent, so it only
      // came when the clock's minute changed, and could miss the timeout.)
      const before = await settledUploads();
      await callService(page, "select", "select_option", {
        entity_id: "select.fake_display_display",
        option: view.name,
      });

      await expect
        .poll(async () => (await fakeDevice()).uploads, { timeout: 30_000 })
        .toBeGreaterThan(before);
      expect(await entityState(page, "select.fake_display_display")).toBe(view.name);
      expect(await entityState(page, "sensor.fake_display_status")).toBe("Connected");
    } finally {
      await ws(page, {
        type: "geekmagic/devices/assign_views",
        entry_id: device.entry_id,
        view_ids: originalViews,
      });
    }
  });
});

test.describe("an animated view", () => {
  test("plays on its own, again after an edit, from the cache when unchanged", async ({ page, view }) => {
    await ws(page, {
      type: "geekmagic/views/update",
      view_id: view.id,
      widgets: [
        ...view.widgets,
        {
          slot: 2,
          type: "html",
          options: {
            html:
              "<style>@keyframes spin { to { transform: rotate(360deg) } }</style>" +
              '<div class="cell"><div style="width: 50%; height: 20%; background: var(--primary);' +
              ' animation: spin 1.6s linear infinite"></div></div>',
            animate: true,
          },
        },
      ],
    });
    await page.reload();
    await hassReady(page);
    // Count the animated renders the panel asks for, from the first one.
    await page.evaluate(() => {
      const ha = document.querySelector("home-assistant") as unknown as {
        hass: { connection: { sendMessagePromise: (m: { animate?: boolean }) => Promise<unknown> } };
      };
      const connection = ha.hass.connection;
      const send = connection.sendMessagePromise.bind(connection);
      const w = window as unknown as { animateRenders: number };
      w.animateRenders = 0;
      connection.sendMessagePromise = (m) => {
        if (m.animate) w.animateRenders += 1;
        return send(m);
      };
    });
    const animateRenders = () =>
      page.evaluate(() => (window as unknown as { animateRenders: number }).animateRenders);
    const preview = page.locator("img.preview-image");
    const badge = page.locator(".anim-badge");

    // Opening it plays it, no click
    await openEditor(page, view.name);
    await expect(preview).toHaveAttribute("src", /^data:image\/gif/, { timeout: 30_000 });
    await expect(badge).toBeVisible();
    expect(await animateRenders()).toBe(1);
    // The cells stay clickable over the animation
    await selectSlot(page, 1);
    await expect(preview).toHaveAttribute("src", /^data:image\/gif/);

    // An edit shows its still at once, then plays again once it settles
    await slotLabel(page).fill("Living room");
    await expect(preview).toHaveAttribute("src", /^data:image\/png/);
    await expect(badge).toBeHidden();
    await expect(preview).toHaveAttribute("src", /^data:image\/gif/, { timeout: 30_000 });
    expect(await animateRenders()).toBe(2);

    // Back to a draft already rendered: it plays from the cache
    await slotLabel(page).fill("Room");
    await expect(preview).toHaveAttribute("src", /^data:image\/gif/, { timeout: 1_000 });
    await page.waitForTimeout(1_500); // past the debounce: still no request
    expect(await animateRenders()).toBe(2);
  });
});

test.describe("problems in a cell", () => {
  test("are marked on the screen, listed for the cell, and clear once fixed", async ({ page, view }) => {
    const line = (text: string) =>
      `<div class="cell"><div style="font-size: 40px; white-space: nowrap">${text}</div></div>`;
    await ws(page, {
      type: "geekmagic/views/update",
      view_id: view.id,
      widgets: [
        ...view.widgets,
        // Too long for a 2x2 cell even at the smallest size the text shrinks to
        { slot: 2, type: "html", options: { html: line("Partly cloudy, windy and cold tonight") } },
      ],
    });
    await page.reload();
    await openEditor(page, view.name);

    const marker = (slot: number) => page.locator(".slot-hit").nth(slot).locator(".slot-problem");
    await expect(marker(2)).toBeVisible({ timeout: 30_000 });
    await expect(marker(0)).toHaveCount(0);
    await expect(marker(1)).toHaveCount(0);
    await expect(page.locator(".slot-hit").nth(2)).toHaveAttribute("aria-label", /1 problem$/);

    await selectSlot(page, 2);
    const alert = page.locator("ha-alert.cell-problems");
    await expect(alert).toContainText("the display cuts it short");
    await expect(alert).toContainText("“Partly cloudy, windy and cold");

    await page.locator("textarea#ta-html").fill(line("Cold"));
    await expect(marker(2)).toHaveCount(0, { timeout: 30_000 });
    await expect(alert).toHaveCount(0);
  });
});

/** The fake device's upload count once it has held still for a second. */
async function settledUploads(): Promise<number> {
  let last = (await fakeDevice()).uploads;
  for (;;) {
    await new Promise((resolve) => setTimeout(resolve, 1_000));
    const now = (await fakeDevice()).uploads;
    if (now === last) return now;
    last = now;
  }
}
