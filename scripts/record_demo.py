# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "playwright>=1.49",
# ]
# ///
"""Record cursor-guided demo videos of the GeekMagic UI from dev Home Assistant.

Designed as a reusable tool for PR walkthroughs and documentation demos. Each
scenario drives the real panel UI in Playwright with a visible animated cursor
and click ripples, then encodes the recording to MP4 (or GIF) via ``ffmpeg``.

Usage::

    scripts/dev-ha up                                       # start dev HA
    uv run scripts/record_demo.py --list                    # list scenarios
    uv run scripts/record_demo.py custom-layout -o /tmp/custom-layout.mp4
    uv run scripts/record_demo.py smalltv-max -o /tmp/smalltv-max.mp4

Add new scenarios by registering a function in ``SCENARIOS``.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
PORTS_FILE = REPO_ROOT / "dev" / ".state" / "ports.env"

_CURSOR_INIT_JS = """() => {
  if (document.getElementById("__gm_demo_cursor")) return;
  const style = document.createElement("style");
  style.textContent = `
    #__gm_demo_cursor {
      position: fixed;
      left: -40px;
      top: -40px;
      width: 24px;
      height: 24px;
      pointer-events: none;
      z-index: 2147483647;
      transform: translate(-2px, -2px);
      filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.45));
      transition: transform 0.08s ease;
    }
    #__gm_demo_cursor.down {
      transform: translate(-2px, -2px) scale(0.88);
    }
    .__gm_demo_ripple {
      position: fixed;
      width: 28px;
      height: 28px;
      margin-left: -14px;
      margin-top: -14px;
      border-radius: 999px;
      border: 2.5px solid #03a9f4;
      background: rgba(3, 169, 244, 0.22);
      pointer-events: none;
      z-index: 2147483646;
      animation: __gm_ripple 0.45s ease-out forwards;
    }
    @keyframes __gm_ripple {
      0% { transform: scale(0.35); opacity: 0.95; }
      100% { transform: scale(1.65); opacity: 0; }
    }
  `;
  document.head.appendChild(style);
  const el = document.createElement("div");
  el.id = "__gm_demo_cursor";
  el.innerHTML = `<svg viewBox="0 0 24 24" width="24" height="24" xmlns="http://www.w3.org/2000/svg">
    <path d="M4 2.5 L4 19.5 L8.6 15.2 L12 22 L14.4 20.8 L11 14.1 L17.4 14.1 Z"
          fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/>
  </svg>`;
  document.body.appendChild(el);

  window.__gmMoveCursor = (x, y) => {
    el.style.left = x + "px";
    el.style.top = y + "px";
  };
  window.__gmCursorDown = (down) => {
    el.classList.toggle("down", !!down);
  };
  window.__gmCursorRipple = (x, y) => {
    const r = document.createElement("div");
    r.className = "__gm_demo_ripple";
    r.style.left = x + "px";
    r.style.top = y + "px";
    document.body.appendChild(r);
    setTimeout(() => r.remove(), 480);
  };
}"""


def _default_url() -> str:
    """Return the dev HA URL for this worktree."""
    port = "8123"
    if PORTS_FILE.exists():
        for line in PORTS_FILE.read_text().splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "HA_PORT" and value.strip():
                port = value.strip()
    return f"http://127.0.0.1:{port}"


def _ensure_chromium() -> None:
    """Install Playwright's Chromium on first use."""
    from playwright.sync_api import Error, sync_playwright  # ty: ignore[import-not-found]

    try:
        with sync_playwright() as p:
            p.chromium.launch(headless=True).close()
    except Error:
        print("Installing Chromium for Playwright (one-time)...", file=sys.stderr)
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)


class DemoCursor:
    """Drives Playwright's mouse with a smooth visible SVG cursor and click ripples."""

    def __init__(self, page: Any, start: tuple[float, float] = (640.0, 400.0)) -> None:
        self.page = page
        self.x, self.y = start
        self.install()

    def install(self) -> None:
        """Ensure the cursor overlay is present in the document."""
        self.page.evaluate(_CURSOR_INIT_JS)
        self.page.evaluate("([x, y]) => window.__gmMoveCursor(x, y)", [self.x, self.y])

    def move_to(self, x: float, y: float, *, steps: int = 24, step_ms: int = 12) -> None:
        """Smoothly glide cursor and real mouse from current position to (x, y)."""
        sx, sy = self.x, self.y
        for i in range(1, steps + 1):
            t = i / steps
            # Smoothstep easing for natural pointer motion.
            e = t * t * (3.0 - 2.0 * t)
            nx = sx + (x - sx) * e
            ny = sy + (y - sy) * e
            self.page.mouse.move(nx, ny)
            self.page.evaluate("([x, y]) => window.__gmMoveCursor(x, y)", [nx, ny])
            self.page.wait_for_timeout(step_ms)
        self.x, self.y = x, y

    def center(self, locator: Any) -> tuple[float, float]:
        """Return the bounding-box center of ``locator``."""
        locator.wait_for(state="visible", timeout=15_000)
        box = locator.bounding_box()
        if not box:
            raise RuntimeError("Locator has no bounding box")
        return (box["x"] + box["width"] / 2.0, box["y"] + box["height"] / 2.0)

    def hover(self, locator: Any, *, hold_ms: int = 750, steps: int = 22) -> tuple[float, float]:
        """Glide onto ``locator`` and hold so hover previews/hints are readable."""
        x, y = self.center(locator)
        self.move_to(x, y, steps=steps)
        if hold_ms > 0:
            self.page.wait_for_timeout(hold_ms)
        return (x, y)

    def click(self, locator: Any, *, pause_before_ms: int = 180, pause_after_ms: int = 450) -> None:
        """Glide onto ``locator``, show ripple, and click."""
        x, y = self.center(locator)
        self.move_to(x, y, steps=20)
        if pause_before_ms > 0:
            self.page.wait_for_timeout(pause_before_ms)
        self.page.evaluate(
            "([x, y]) => { window.__gmCursorDown(true); window.__gmCursorRipple(x, y); }", [x, y]
        )
        self.page.mouse.down()
        self.page.wait_for_timeout(75)
        self.page.mouse.up()
        self.page.evaluate("() => window.__gmCursorDown(false)")
        if pause_after_ms > 0:
            self.page.wait_for_timeout(pause_after_ms)

    def drag_divider(
        self,
        locator: Any,
        dx: float,
        dy: float,
        *,
        along: float = 0.22,
        hold_before_ms: int = 550,
        steps: int = 26,
        pause_after_ms: int = 600,
    ) -> None:
        """Drag a ``.layout-divider`` or ``.junction-hit`` by ``(dx, dy)`` px.

        ``along`` picks the point along the divider's long axis (default 0.22)
        so drags on cell dividers stay clear of the centered ``.merge-chip``.
        """
        locator.wait_for(state="visible", timeout=15_000)
        box = locator.bounding_box()
        if not box:
            raise RuntimeError("Divider locator has no bounding box")
        if box["height"] > box["width"]:
            sx = box["x"] + box["width"] / 2.0
            sy = box["y"] + box["height"] * along
        else:
            sx = box["x"] + box["width"] * along
            sy = box["y"] + box["height"] / 2.0
        self.drag(
            (sx, sy),
            (sx + dx, sy + dy),
            hold_before_ms=hold_before_ms,
            steps=steps,
            pause_after_ms=pause_after_ms,
        )

    def drag(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        *,
        hold_before_ms: int = 450,
        steps: int = 30,
        step_ms: int = 16,
        pause_after_ms: int = 700,
    ) -> None:
        """Glide to ``start``, press, smoothly drag to ``end``, and release."""
        self.move_to(start[0], start[1], steps=22)
        if hold_before_ms > 0:
            self.page.wait_for_timeout(hold_before_ms)
        self.page.evaluate(
            "([x, y]) => { window.__gmCursorDown(true); window.__gmCursorRipple(x, y); }",
            [start[0], start[1]],
        )
        self.page.mouse.down()
        self.page.wait_for_timeout(90)
        self.move_to(end[0], end[1], steps=steps, step_ms=step_ms)
        self.page.wait_for_timeout(120)
        self.page.mouse.up()
        self.page.evaluate("() => window.__gmCursorDown(false)")
        if pause_after_ms > 0:
            self.page.wait_for_timeout(pause_after_ms)


def _wait_preview_settled(page: Any, *, extra_ms: int = 450) -> None:
    """Wait until the editor's preview image is visible and not busy."""
    page.locator("gm-view-editor img.preview-image").first.wait_for(state="visible", timeout=30_000)
    page.locator("gm-view-editor gm-screen:not([busy])").first.wait_for(
        state="visible", timeout=20_000
    )
    if extra_ms > 0:
        page.wait_for_timeout(extra_ms)


def _open_panel(page: Any, url: str) -> None:
    """Navigate to the GeekMagic panel and wait for view cards."""
    page.goto(f"{url}/geekmagic", wait_until="domcontentloaded")
    page.locator("ha-card.view-card").first.wait_for(state="visible", timeout=30_000)
    page.wait_for_timeout(600)


def _open_view(page: Any, cursor: DemoCursor, view_name: str) -> None:
    """Click a view card from the panel home and wait for its preview."""
    card = page.locator("ha-card.view-card").filter(has_text=view_name).first
    card.scroll_into_view_if_needed()
    cursor.click(card, pause_before_ms=200, pause_after_ms=300)
    _wait_preview_settled(page, extra_ms=500)


def _leave_view_discard(page: Any, cursor: DemoCursor) -> None:
    """Click the editor back button and confirm Discard so dev HA views stay clean."""
    back_btn = page.locator("gm-view-editor .toolbar ha-icon-button").first
    cursor.click(back_btn, pause_before_ms=150, pause_after_ms=300)
    discard = page.locator("gm-view-editor gm-dialog ha-button").filter(has_text="Discard")
    if discard.count() > 0 and discard.first.is_visible():
        cursor.click(discard.first, pause_before_ms=180, pause_after_ms=350)
    page.locator("ha-card.view-card").first.wait_for(state="visible", timeout=15_000)
    page.wait_for_timeout(350)


def _overlay_point(page: Any, fx: float, fy: float) -> tuple[float, float]:
    """Convert normalized (0..1, 0..1) coordinates inside gm-view-editor .overlay to viewport px."""
    box = page.locator("gm-view-editor .overlay[role='listbox']").first.bounding_box()
    if not box:
        raise RuntimeError("Editor .overlay not found")
    return (box["x"] + box["width"] * fx, box["y"] + box["height"] * fy)


def _select_preview_size(page: Any, cursor: DemoCursor, width: int, height: int) -> None:
    """Click a preview size pill (e.g. 240x240 or 480x272) if present and not active."""
    label = f"{width}\u00d7{height}"
    pill = page.locator("gm-view-editor .size-pill").filter(has_text=label).first
    if pill.count() == 0:
        return
    cls = pill.get_attribute("class") or ""
    if "active" not in cls:
        cursor.click(pill, pause_before_ms=200, pause_after_ms=250)
        _wait_preview_settled(page, extra_ms=500)


def _overlay_size(page: Any) -> tuple[float, float]:
    """Return (width, height) in px of gm-view-editor .overlay."""
    box = page.locator("gm-view-editor .overlay[role='listbox']").first.bounding_box()
    if not box:
        raise RuntimeError("Editor .overlay not found")
    return (box["width"], box["height"])


def _find_max_device_id(page: Any) -> str | None:
    """Return the HA device_id of the SmallTV-Max device, if configured."""
    return page.evaluate(
        """() => {
          const hass = document.querySelector("home-assistant")?.hass;
          if (!hass || !hass.devices) return null;
          const dev = Object.values(hass.devices).find(
            (d) => (d.model || "").toLowerCase().includes("max")
                || (d.name || "").toLowerCase().includes("max")
          );
          if (dev) return dev.id;
          const ent = Object.values(hass.entities || {}).find(
            (e) => e.platform === "geekmagic" && e.entity_id.includes("startup_screen")
          );
          return ent ? ent.device_id : null;
        }"""
    )


def scenario_custom_layout(page: Any, url: str) -> None:
    """240x240 custom layout walkthrough: single/full seam drags, merge, H/V splits, undo."""
    _open_panel(page, url)
    cursor = DemoCursor(page, start=(420.0, 280.0))
    _open_view(page, cursor, "01 Overview (watchOS)")
    _select_preview_size(page, cursor, 240, 240)
    ow, oh = _overlay_size(page)

    # 1. Drag bottom vertical single-cell seam right (avoiding center merge chip via along=0.22).
    bottom_v_div = page.locator("gm-view-editor .layout-divider.v:not(.full-seam)").last
    cursor.drag_divider(bottom_v_div, dx=ow * 0.12, dy=0, along=0.22, hold_before_ms=650)
    _wait_preview_settled(page, extra_ms=500)

    # 2. Drag full horizontal seam upward via its center junction-hit.
    full_h_junc = page.locator("gm-view-editor .layout-divider.full-seam.h .junction-hit").first
    cursor.drag_divider(full_h_junc, dx=0, dy=-oh * 0.12, along=0.5, hold_before_ms=700)
    _wait_preview_settled(page, extra_ms=500)

    # 3. Hover bottom vertical seam's merge chip, preview merge, and click to merge into wide cell.
    bottom_v_div = page.locator("gm-view-editor .layout-divider.v:not(.full-seam)").last
    cursor.hover(bottom_v_div, hold_ms=350)
    merge_chip = bottom_v_div.locator(".merge-chip")
    cursor.hover(merge_chip, hold_ms=750)
    cursor.click(merge_chip, pause_before_ms=100, pause_after_ms=350)
    _wait_preview_settled(page, extra_ms=550)

    # 4. Hover wide bottom cell, preview Split ⬌, and click to split into 2 columns.
    cursor.move_to(*_overlay_point(page, 0.50, 0.72), steps=20)
    page.wait_for_timeout(400)
    split_h = (
        page.locator("gm-view-editor .cell-split-pill .pill-icon").filter(has_text="Split ⬌").first
    )
    cursor.hover(split_h, hold_ms=750)
    cursor.click(split_h, pause_before_ms=100, pause_after_ms=350)
    _wait_preview_settled(page, extra_ms=550)

    # 5. Hover tall bottom-left cell (149px tall >= 128px), preview Split ⬍, and split vertically.
    cursor.move_to(*_overlay_point(page, 0.25, 0.72), steps=20)
    page.wait_for_timeout(400)
    split_v = (
        page.locator("gm-view-editor .cell-split-pill .pill-icon").filter(has_text="Split ⬍").first
    )
    cursor.hover(split_v, hold_ms=750)
    cursor.click(split_v, pause_before_ms=100, pause_after_ms=350)
    _wait_preview_settled(page, extra_ms=550)

    # 6. Click Undo twice to showcase instant layout undo history.
    undo_btn = page.locator("gm-view-editor .toolbar").get_by_role("button", name="Undo")
    cursor.click(undo_btn, pause_before_ms=250, pause_after_ms=450)
    _wait_preview_settled(page, extra_ms=350)
    cursor.click(undo_btn, pause_before_ms=150, pause_after_ms=600)
    _wait_preview_settled(page, extra_ms=550)


def scenario_smalltv_max(page: Any, url: str) -> None:
    """480x272 SmallTV-Max walkthrough: device page controls, panel overview, widescreen layouts."""
    _open_panel(page, url)
    cursor = DemoCursor(page, start=(420.0, 260.0))

    # --- Part 1: SmallTV-Max Device Page (Startup Screen, Buzzer, Auto Sleep, OTA, Diagnostics) ---
    dev_id = _find_max_device_id(page)
    if dev_id:
        page.goto(f"{url}/config/devices/device/{dev_id}", wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(1_000)
        cursor.install()
        cursor.move_to(620.0, 340.0, steps=18)
        page.wait_for_timeout(900)
        page.mouse.wheel(0, 420)
        page.wait_for_timeout(1_100)
        page.mouse.wheel(0, -420)
        page.wait_for_timeout(400)

    # --- Part 2: GeekMagic Panel showing 240x240 & 480x272 displays ---
    _open_panel(page, url)
    cursor.install()
    cursor.move_to(520.0, 220.0, steps=16)
    page.wait_for_timeout(900)

    # --- Part 3: Widescreen Desk Command Center (01 Overview -> 480x272) ---
    _open_view(page, cursor, "01 Overview (watchOS)")
    _select_preview_size(page, cursor, 480, 272)
    ow, oh = _overlay_size(page)

    # Merge left column (Clock + CPU) into a tall hero clock on the left.
    left_h_div = page.locator("gm-view-editor .layout-divider.h:not(.full-seam)").first
    cursor.hover(left_h_div, hold_ms=350)
    left_merge = left_h_div.locator(".merge-chip")
    cursor.hover(left_merge, hold_ms=750)
    cursor.click(left_merge, pause_before_ms=100, pause_after_ms=350)
    _wait_preview_settled(page, extra_ms=500)

    # Split top-right cell horizontally into 2 compact cells.
    cursor.move_to(*_overlay_point(page, 0.75, 0.25), steps=20)
    page.wait_for_timeout(400)
    split_h = (
        page.locator("gm-view-editor .cell-split-pill .pill-icon").filter(has_text="Split ⬌").first
    )
    cursor.hover(split_h, hold_ms=750)
    cursor.click(split_h, pause_before_ms=100, pause_after_ms=350)
    _wait_preview_settled(page, extra_ms=500)

    # Drag the full vertical seam left so the right telemetry cluster gets extra width.
    full_v_junc = page.locator("gm-view-editor .layout-divider.full-seam.v .junction-hit").first
    cursor.drag_divider(full_v_junc, dx=-ow * 0.10, dy=0, along=0.5, hold_before_ms=700)
    _wait_preview_settled(page, extra_ms=800)

    _leave_view_discard(page, cursor)

    # --- Part 4: Wide Telemetry + Chart Strip (04 Charts -> 480x272) ---
    _open_view(page, cursor, "04 Charts")
    _select_preview_size(page, cursor, 480, 272)
    ow, oh = _overlay_size(page)

    # Merge bottom row so the sparkline spans full 480px width.
    bottom_v_div = page.locator("gm-view-editor .layout-divider.v:not(.full-seam)").last
    if bottom_v_div.count() > 0:
        cursor.hover(bottom_v_div, hold_ms=350)
        bottom_merge = bottom_v_div.locator(".merge-chip")
        cursor.hover(bottom_merge, hold_ms=750)
        cursor.click(bottom_merge, pause_before_ms=100, pause_after_ms=350)
        _wait_preview_settled(page, extra_ms=500)

    # Drag the full horizontal seam upward so the wide bottom chart gets extra height.
    full_h_junc = page.locator("gm-view-editor .layout-divider.full-seam.h .junction-hit").first
    cursor.drag_divider(full_h_junc, dx=0, dy=-oh * 0.12, along=0.5, hold_before_ms=700)
    _wait_preview_settled(page, extra_ms=800)

    _leave_view_discard(page, cursor)

    # --- Part 5: 3-column wide split on 480x272 (05 Home status) ---
    _open_view(page, cursor, "05 Home status")
    _select_preview_size(page, cursor, 480, 272)
    top_v_div = page.locator("gm-view-editor .layout-divider.v:not(.full-seam)").first
    if top_v_div.count() > 0:
        cursor.hover(top_v_div, hold_ms=350)
        top_merge = top_v_div.locator(".merge-chip")
        cursor.hover(top_merge, hold_ms=700)
        cursor.click(top_merge, pause_before_ms=100, pause_after_ms=350)
        _wait_preview_settled(page, extra_ms=450)

        cursor.move_to(*_overlay_point(page, 0.35, 0.25), steps=18)
        page.wait_for_timeout(400)
        split_3 = (
            page.locator("gm-view-editor .cell-split-pill .pill-icon").filter(has_text="3⬌").first
        )
        if split_3.count() > 0:
            cursor.hover(split_3, hold_ms=750)
            cursor.click(split_3, pause_before_ms=100, pause_after_ms=450)
            _wait_preview_settled(page, extra_ms=850)


SCENARIOS: dict[str, Callable[[Any, str], None]] = {
    "custom-layout": scenario_custom_layout,
    "smalltv-max": scenario_smalltv_max,
}


def _encode_video(src_webm: Path, dst: Path, *, fps: int = 24) -> None:
    """Convert Playwright's WebM capture into MP4 or palette-optimized GIF."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is required to encode demo videos (brew install ffmpeg)")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.suffix.lower() == ".gif":
        vf = (
            f"fps={min(fps, 15)},scale=1120:-1:flags=lanczos,"
            "split[s0][s1];[s0]palettegen=max_colors=192[p];"
            "[s1][p]paletteuse=dither=bayer:bayer_scale=3"
        )
        cmd = ["ffmpeg", "-y", "-i", str(src_webm), "-vf", vf, str(dst)]
    else:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(src_webm),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            "-preset",
            "medium",
            "-movflags",
            "+faststart",
            "-r",
            str(fps),
            str(dst),
        ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def record(
    scenario: str,
    *,
    url: str,
    output: Path,
    width: int = 1280,
    height: int = 860,
    dark: bool = False,
) -> Path:
    """Run ``scenario`` in headless Chromium and save the encoded video to ``output``."""
    from playwright.sync_api import sync_playwright  # ty: ignore[import-not-found]

    _ensure_chromium()
    fn = SCENARIOS[scenario]
    with tempfile.TemporaryDirectory(prefix="gm-demo-") as tmp:
        tmp_dir = Path(tmp)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": width, "height": height},
                color_scheme="dark" if dark else "light",
                record_video_dir=str(tmp_dir),
                record_video_size={"width": width, "height": height},
            )
            page = context.new_page()
            video = page.video
            try:
                fn(page, url)
                page.wait_for_timeout(400)
            finally:
                context.close()
                browser.close()
            raw_webm = Path(video.path())
        _encode_video(raw_webm, output)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "scenario", nargs="?", choices=sorted(SCENARIOS), help="Demo scenario to record"
    )
    parser.add_argument(
        "--list", action="store_true", help="List available demo scenarios and exit"
    )
    parser.add_argument(
        "--url",
        default=_default_url(),
        help="Dev Home Assistant URL (default: from dev/.state/ports.env)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Output .mp4 or .gif path (default: dev/.state/demo-<scenario>.mp4)",
    )
    parser.add_argument("--width", type=int, default=1280, help="Viewport width (default: 1280)")
    parser.add_argument("--height", type=int, default=860, help="Viewport height (default: 860)")
    parser.add_argument("--dark", action="store_true", help="Use dark color scheme")
    args = parser.parse_args()

    if args.list:
        for name, fn in sorted(SCENARIOS.items()):
            doc = (fn.__doc__ or "").strip().splitlines()[0]
            print(f"  {name:16s} {doc}")
        return 0

    if not args.scenario:
        parser.error("specify a scenario or --list")

    out = args.output or (REPO_ROOT / "dev" / ".state" / f"demo-{args.scenario}.mp4")
    record(
        args.scenario,
        url=args.url,
        output=out,
        width=args.width,
        height=args.height,
        dark=args.dark,
    )
    size_kb = out.stat().st_size / 1024
    print(f"Recorded {args.scenario} -> {out} ({size_kb:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
