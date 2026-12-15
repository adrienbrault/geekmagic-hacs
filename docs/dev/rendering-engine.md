# Rendering Engine Reference (`blitz-py`)

All drawing in this integration happens in the **Blitz HTML/CSS engine** via the `blitz-py` package (Stylo CSS + Taffy layout + Parley text + Vello raster — no browser). Pillow only composites passes where needed and encodes JPEG/PNG/GIF.

`blitz-py` is REQUIRED for rendering and is declared in `manifest.json` requirements (PyPI wheels for Linux glibc/musl `x86_64` + `aarch64`, macOS, Windows), so Home Assistant installs it automatically. Without it, the display renders an install-hint error screen.

---

## Version History & Pinning Policy

`manifest.json` pins `blitz-py` **exactly** (`==0.8.1`), and `pyproject.toml` MUST stay on the same `==` pin so CI tests what users run. With `>=`, HA installs the newest `blitz-py` on every fresh install, exposing users to untested engine releases.

Moving to a new `blitz-py` version is an integration change:
1. Bump both `manifest.json` and `pyproject.toml` to the exact `==` version.
2. Run the full test suite (`uv run pytest`).
3. Regenerate samples (`uv run python scripts/update_samples.py`) and diff them visually.
4. Release.

### Release Milestones

| Version | Changes & Notes |
|---------|-----------------|
| **0.4.2** | Functional pipeline floor (`engine.ENGINE_FLOOR`). `ellipsize`, `register_fonts`, `render_layers`. A working older install ≥ 0.4.2 keeps rendering rather than showing the install-hint screen; pre-0.4.2 fallback paths (per-document renders + Pillow premultiplied compositing) were removed — do not reintroduce version-gated pipelines. |
| **0.6.0** | Fixed a native memory leak of ~16 KB per render call (a new render thread per call; ~5.8 MB/hour per display at 10 s refresh, issue #209). |
| **0.7.0** | Built from the `blitz-py` branch of `adrienbrault/blitz` (upstream main + fork fix branches; Stylo 0.24, Parley 0.13, `vello_cpu` 0.4). Text shifts by ~1 px; engine now paints `text-shadow`, `text-overflow: ellipsis`, `outline-offset`, `background-clip: text`, and CSS `filter: blur()`/`drop-shadow()`. No Python API change. |
| **0.8.0** | Added the `--text-shrink` custom property (`adrienbrault/blitz#3`). Documents that do not set `--text-shrink` render pixel-identically to 0.7.0 (all samples unchanged). |
| **0.8.1** | Cascades a reused `Template`'s `<style>` blocks in document order (`blitz-py#8`: previously followed recycled node IDs, causing equal-specificity rules in two blocks to swap between `set_html` calls). Fresh renders are unchanged. |

### Adopted vs. Unadopted Capabilities

**Adopted:**
- `measure_text` (0.3.0) and `ellipsize` (0.4.0) drive `widgets/_textfit.py` — engine-native shaping over the embedded fonts using the same stacks the documents draw with (`_textfit._FAMILY_CSS`).
- `register_fonts` (0.4.0) registers fonts process-wide once under a lock.
- `render_layers` (0.4.0) composites the whole screen engine-side (theme backdrop + per-cell layers + optional overlay; glow themes paint each cell blurred beneath its sharp pass using per-layer `blur`/`opacity`).
- `--text-shrink` (0.8.0) fits HTML widget text: `htmldoc.TEXT_FIT_CSS` (`:root { --text-shrink: 10px ellipsis; }`) is prefixed to every HTML widget fragment (`widgets/html.TEXT_FIT_STYLE`), so the template's own CSS overrides it. Built-in widgets do not set it yet because their Python fitters carry semantics the property lacks (suffix reserve, identity rules, and `fit_hero` **growing** text to cell height). Moving built-ins means putting `TEXT_FIT_CSS` in `build_cell_document` and dropping Python fitters one widget at a time with a sample diff each (`_cardfit.fit_caption_sized` first); `fit_hero` stays until a grow counterpart exists.

**Available, not yet adopted:**
- `fit_font_size` / `line_clamp` / `wrap_balanced` — Python fitters in `_cardfit`/`media` carry extra semantics (suffix reserve, identity rules) that need mapping first.
- `Template.get_box` / `boxes()` — could replace CSS-math mirrors like `label_px`.
- `Template` mutate-and-re-render fast path.
- Native `render_layers_jpeg` encode — encoding stays in `renderer.py` while supersample-then-Lanczos remains the quality baseline.
- `text-overflow: ellipsis` (0.7.0+) — single-line `nowrap` + `overflow: hidden` only; built-in widgets keep truncating in Python because measured fitting decides what to drop and `overflow: hidden` still crops glyphs.

---

## Blitz Engine Gotchas

Verified on 0.4.2 and re-verified on 0.5.0 (none fixed by 0.5.0 — keep every workaround). 0.7.0 added `"…"` for `text-overflow: ellipsis`, `text-shadow`, `background-clip: text`, and `blur()`/`drop-shadow()` filters; 0.8.0 added `--text-shrink`. Everything else below remains active:

- **`--text-shrink: none | [<px> | <percentage>] ellipsis?` (0.8.0):** An inherited custom property read by the engine. A block whose *unbreakable* text (a `nowrap` line, or a word longer than the line) is wider than its content box lays its text out smaller by one factor (font size, letter/word spacing, absolute line-height) down to the minimum, then `ellipsis` cuts it with `"…"` regardless of `overflow`.
  - The minimum applies to the **block's own font size**, so a smaller inline span (e.g. a `0.4em` unit) ends up below it.
  - The block's height follows the smaller text (the box shrinks; a `space-evenly` column re-spreads).
  - Height never triggers it, and text that can wrap is not fitted (only an overly long word shrinks its paragraph).
  - A fitted flex/grid item's min-content drops (to zero with `ellipsis`), so it shrinks with its container without `min-width: 0`.
  - Unset or `none` renders byte-identically. Only HTML widget cells set it (`TEXT_FIT_CSS`); built-ins still fit and truncate in Python.
- **`var(--x)` in SVG paint attributes:** Does NOT resolve inside SVG paint attributes — always pass concrete colors (`css_rgb(theme.x)`) to SVG helpers.
- **`text-overflow: ellipsis` and `overflow: hidden`:** Paints `"…"` only since 0.7.0 and only on a single `nowrap` line. `overflow: hidden` cuts glyphs mid-stroke, crops ascenders/descenders on tight line-heights (`.t-hero`'s `0.85`), and `overflow-x` clips **both** axes. CSS can contain overflow but never resolve it cleanly — keep truncating long strings in Python (`helpers.truncate_text`, or measured `_textfit` metrics for design-critical text).
- **NaN sanitization in `_textfit._ref_width`:** All Python-side fitting is open-loop (predict, then draw) and funnels through `_textfit._ref_width`, which sanitizes degenerate engine measurements (`NaN` / `<= 0` fall back to a conservative estimate). A `NaN` leaking into `fit_hero` disables both the width bound and truncation (every comparison is `False`) and paints the value at the height cap across the bezel (the "massive text" field bug). Keep that choke point intact.
- **Inline `style="display: flex"` vs `.hide-*`:** Inline `display` beats the fluid kit's `.hide-*` media rules — put hide classes on a wrapper `div` without inline `display`.
- **Inline `<svg>` sizing:** Sized from its `viewBox` aspect ratio, not from `height: 100%` against a flex parent — measure the plot box in Python and pass a matching `aspect`/`viewBox`.
- **Percentage padding:** Resolves against cell **width** on both axes — use `px` padding when vertical space is tight.
- **`<style>` blocks and `.hide-*`:** `<style>` blocks inside widget fragments work, including `@media` queries. However, an element carrying both `.hide-*` and your own breakpoint loses to the kit's `display: none !important`; drop the `.hide-*` class when self-managing visibility.
- **Paint order of positioned siblings:** Blitz paints non-positioned subtrees *before* absolutely-positioned siblings. A `.hide-*` wrapper around overlay text puts it under the scrim unless the wrapper itself is `position: absolute; inset: 0` (and it must fill the cell — absolute boxes resolve against the parent, so a zero-height wrapper collapses the overlay).
- **Fixed-height flex children:** Shrink when the column overflows — give bars/tracks `flex: none` or they collapse to hairlines.
- **`white-space: normal` wrapping:** Not clipped by `.cell`'s percentage padding — engine-wrapped text bleeds into the margin. Emit one block `div` per line (see `_cardfit`).
- **Canonical text measurement:** Text measured for fitting must use the theme's real face and case — `widgets/_textfit.py` (`metrics_for(theme)`) is the canonical measurer; `_cardfit.py` builds card geometry on top of it.
- **Supported & unsupported CSS features:**
  - **Unsupported:** Container queries; colour `filter` functions (`grayscale()`, `brightness()`, etc. are ignored, and only the first function in a `filter` list applies).
  - **Supported:** `filter: blur()` and `drop-shadow()`, `text-shadow`, `background-clip: text` (0.7.0+), linear/radial/conic gradients, `box-shadow`, borders, `object-fit`, SVG (including `linearGradient`, bezier paths, `stroke-dasharray`), and CSS math (`clamp`/`min`/nested).

---

## Fluid Typography Kit & Embedded Fonts

The fluid kit (injected into every cell document by `htmldoc.py`) scales text with the cell viewport via `clamp()` + `vmin`/`vw` (width-capped so ~5-char values never overflow) and sheds optional bands via `@media` queries:

| Class | Role |
|-------|------|
| `.t-hero` | Primary value — as big as the cell allows (weight 700, `-0.02em`) |
| `.t-value` | Secondary emphasized value |
| `.t-unit` | Unit suffix (secondary color) |
| `.t-label` | Caps caption (secondary color, `0.05em` tracking) |
| `.t-date` | Plain secondary line (e.g., clock date) |
| `.caption-row` / `.card-head` | Inline / stacked header (see `_card.header_html`) |
| `.icon` + `.i-lg` / `.i-md` / `.i-sm` | MDI glyphs (embedded font) |
| `.hide-short` | Hidden when cell `< 100px` tall |
| `.hide-narrow` | Hidden when cell `< 100px` wide |
| `.hide-small` | Hidden when either dimension `< 130px` |
| `.cell` / `.cell.row` | Flex scaffold, `space-evenly` |
| `.chips` / `.chip` / `.caption-row` | Supporting strip (see `_card.py`) |

**Best practices:**
- Use kit classes; add inline `style` only for widget-specific layout.
- Make text as big as possible — this is a 2" display read from across a desk/nightstand.
- Prefer one fragment for all sizes: hide optional bands with `.hide-*` instead of branching in Python where possible (`ctx.is_compact` exists for cases CSS cannot express).

### Embedded Fonts & Script Subsets

Fonts embedded in every render (`custom_components/geekmagic/fonts/`):
- **Nunito** (400 / 600 / 700 / 800)
- **DejaVu Sans**
- **Material Design Icons**
- Variable-weight **Noto Sans** subsets for scripts those lack: JP, SC, TC, KR, Thai, Arabic, Devanagari (`scripts/subset_fonts.py` lists what each keeps and rebuilds them).

**Registration & fallback rules:**
- Fonts are registered process-wide once under a lock (`register_fonts`, `htmldoc.font_param()`) — no per-call font bytes.
- If registration ever fails, the same embedded font bytes ride every measurement call AND every render layer so measurement and rendering can never resolve different fonts (that divergence causes fitted text to overflow the panel).
- The engine only falls back to a registered font that the CSS font stack explicitly names (then host fonts, and HAOS has none for these scripts: issue #320). Every `theme.font_stack` lists `const.SCRIPT_FAMILIES` right after its own face (the first family sets the line box; before DejaVu, whose partial Arabic would split Urdu words). HTML widgets receive it as `var(--script-fonts)`.

---

## Animation Path & Memo Internals

When a device's Animations switch is on and any placed widget returns `is_animated() == True`, the coordinator calls `layout.render_animation` instead of `render_still`:

- Each frame is ONE `render_layers` call with the frame's clock on animated layers (and their glow underlays).
- Frames are encoded with `Renderer.to_gif` (1.6 s @ 10 fps, palette quantized without dithering) and uploaded as `dashboard.gif` (must fit the device's 400 KB upload budget).
- Frame generation and encoding live in `view.render_animated` (timing from `animation.frame_timing`), shared by the coordinator, the editor's autoplaying preview (`geekmagic/preview/render` with `animate=True`), and the HTML sample generator. The animated preview is byte-identical to an unrotated device's GIF.
- **Memoization (`Layout.animation_memo`):** Because the coordinator renders on every refresh, `render_animated` caches each layout's last loop keyed on its exact inputs:
  - The layers handed to the engine (`Layout.animation_layers`)
  - The layers of the cells' lighter fallback states (`Widget.lighter_animation`, used when a loop exceeds the upload budget)
  - Frame times, canvas size, GIF rate, rotation, and kept colours
- **Key-completeness rule:** That memo key is complete ONLY while a layer draws nothing from outside its HTML. Always pass pictures as `data:` URIs — never as engine `resources` or `file://` URLs — unless you also add them to the memo key.

---

## Subprocess Engine Self-Test Gate

Issue #262: a native crash in `blitz-py` (e.g. `SIGILL` on an HAOS VM without expected CPU instructions) killed Home Assistant Core on every boot with no traceback until the integration was deleted. To prevent this, **the engine is never imported at module level and never loaded into HA before a subprocess self-test passes**.

### Rules

1. **Single door (`engine.py`):** Every engine call goes through `engine.get_engine()` (or `engine_available()` for "usable and above `ENGINE_FLOOR`"). Never write `import blitz_py` anywhere else, and never create module-level engine state (`HAS_*` constants, `try: import`). `tests/test_engine_probe.py` verifies in a fresh interpreter that importing the integration and its platforms leaves `blitz_py` out of `sys.modules`.
2. **Never memoize an engine-less answer:** Components like `_FontRegistry` and `_textfit._ref_width` must not cache `None` / fallback results permanently — the gate can open after an earlier call.
3. **HA gate lifecycle (`engine_probe.py`):** `async_setup` holds the gate closed and starts ONE self-test per HA process (a task stored under a `HassKey`). Every HA render path awaits `async_engine_ready(hass)` first (entry setup before first refresh, `geekmagic/preview/render`). While held or blocked, `get_engine()` returns `None`.
4. **HA-free self-test child (`engine_selftest.py`):** Spawned with `-s -P -X faulthandler`, Core's environment, and Core's `sys.path`. It imports submodules *without* `custom_components.geekmagic.__init__`, so everything it reaches must stay HA-free: `htmldoc`, `engine`, `layouts/`, `widgets/`, `renderer`, `const`, `icons`, `cellcheck`. It renders one neon 2×3 frame through `Layout.render_image` (including an HTML cell exercising `--text-shrink` down to `"…"`) and lays its cells out as `cellcheck` does. Any new engine capability adopted in production belongs in that test frame too.
5. **Caching & failure handling:**
   - A pass is cached in HA `Store` keyed by `blitz-py` version + Python version + machine + CPU flags hash + integration version.
   - Failures are **never** cached. A failure blocks the engine for the process, logs one error (signal, versions, child stderr tail), raises the `engine_crashed` repair issue, and displays paint `"Rendering engine disabled"` (`Layout._render_missing_blitz`).
6. **Tests & scripts:** Scripts and plain unit tests never touch the gate (it starts open). HA integration tests receive a passing self-test from the autouse `probe_spawns` fixture in `tests/conftest.py`.
