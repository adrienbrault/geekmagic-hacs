# Extending GeekMagic HACS

Step-by-step checklists and design contracts for adding widgets, layouts, themes, device profiles, entity platforms, AI tools, and samples.

---

## Design System (watchOS-Inspired) — Rules for Widget Authors

The default theme (`watchos`) is modelled on Apple's watchOS HIG: true-black background, system colours, opacity-based text hierarchy, tinted Activity-ring gauges, and no card chrome. `standby` is the same system on translucent white cards (iOS StandBy / Smart Stack); `night` is StandBy's bedside mode — a **monochrome** theme (`Theme.monochrome`), so the layout strips per-widget colours (`config.color`, `on_color`/`off_color`, thresholds, item colours) before rendering.

Every widget must follow these rules so themes stay consistent. Canonical references: `EntityWidget`, `ClockWidget`, `BarGauge`.

### Viewing Distance Rule

The panel is ~27 mm wide and read from **0.6 to 1 m** away (nightstand, desk edge, shelf). At 1 m a 12 px caption subtends ~3 arcminutes (below comfortable reading); a 40 px value, a 20 px tinted icon, and a colour fill are what actually register:

- **The value is the widget.** Every cell spends its height on the hero.
- **The icon carries identity and state.** A tinted glyph reads from a metre away where a word does not; an entity that is off/closed/away renders its icon in `var(--muted)` (`entity._MUTED_STATES`).
- **Captions are support, not structure.** Secondary tone, 10–18 px, one line, shrink-then-truncate (`_cardfit.fit_caption_sized`).
- **Colour is restrained.** One accent per cell, the theme's rotation across cells, semantic tints only where colour *is* the meaning.
- **Edge to edge.** Themes keep a 2–3 px outer margin and an 8 px gap between widgets; the gap does the separating.

### Card Anatomy (Entity / Gauge / Progress / Clock / Text)

One shared **header** (`_card.header_html`) and one **hero**:

```
┌──────────────┐   ┌──────────────┐
│  ◉ CAPTION   │   │      ◉       │   header: tinted icon + caps caption,
│              │   │   CAPTION    │   inline — or STACKED in narrow, tall
│    23.5°C    │   │    23.5°C    │   cells (`header_stacks(ctx)`)
└──────────────┘   └──────────────┘
```

- Inline vs stacked is decided from **cell geometry only** (`_card.header_stacks`), never from content, so every cell of a grid shares one header shape.
- **The glyph is big:** 2.3× the caption inline, 3× stacked (`HEADER_ICON_EM` / `STACK_ICON_EM`), floored at a share of the cell's short side and capped at 24% of cell height so it never costs the hero. When the caption would truncate beside it, the glyph gives up size first (1.5×), then the caption shortens by word.
- Header and hero are centred as one block with a gap that scales with the cell (`card_html(stack_gap_px=…)`). Three-band cards (with a chip strip) keep the kit's `space-evenly`.
- **Sibling harmony:** Widgets report `hero_hint(ctx, state) -> (kind, px)`; `Layout._hero_caps` caps equal-sized cells whose heroes share the same kind (`"num"` / `"word"`) to the smallest fitted size, floored at half a cell's own size. Read the cap from `ctx.extra["hero_px_cap"]` in any widget that fits a hero.

### Goals

1. **Information density first.** Never leave the bottom half of a cell empty if there is data to show. Three-band layout (caption / hero / supporting strip) is the default for cells ≥ 100×100.
2. **Hierarchy via size + weight + colour.** Bold + large for hero, secondary for supporting data, tertiary for captions.
3. **Theme consistency.** Colour comes from the theme, never hardcoded in the widget.
4. **Adapt to cell shape.** Pick layout from `(width, height)` at render time.

### Colour Rules — Pick by Intent, Not by RGB

Widgets MUST use **theme CSS variables** in markup, never hardcoded hex colors:

| CSS Variable | Use For |
|--------------|---------|
| `var(--text-primary)` | Default for hero values (white-ish on dark themes) |
| `var(--text-secondary)` | Supporting info (dates, units, `"Sunny"` condition) |
| `var(--text-tertiary)` | Caps captions, very-low-priority text |
| `var(--primary)` | Brand accent — fallback for chart / progress |
| `var(--secondary)` | Night, lightning, less-prominent accents |
| `var(--success)` | ON / connected / wind |
| `var(--warning)` | Sunny / hot temp / heating / caution |
| `var(--error)` | Problems: disconnected / extreme / alarm |
| `var(--info)` | Cool / cold / water / rain / cooling / humidity |
| `var(--muted)` | Off / closed / away / idle / fog / disabled |

Also available: `var(--bg)`, `var(--surface)`, `var(--surface-variant)`, `var(--border)`, `var(--accent-0..N)`, `var(--radius)`.

- Use `ctx.accent()` for the slot-cycled accent.
- A **level fill** (gauge ring/arc/bar, progress bar) with no configured colour uses `ctx.level_accent()` instead: the slot's accent unless it looks like the theme's error colour (e.g. watchOS pink in slot 1, which reads as "bad"). Rows of one widget cycle `theme.level_accent_colors`. Substitutions are pinned in `tests/test_watchos_design_system.py`.
- Inside **SVG paint attributes**, `var()` does not resolve — pass concrete colors via `css_rgb(ctx.theme.success)` etc.

**Hero value colour rule of thumb:**
- Default: no explicit color (inherits `var(--text-primary)`). Use for entity value, clock time, weather temp, climate temp, multi-progress hero.
- Tint a hero value **only** for:
  1. **Gauge family** (Bar/Ring/Arc) where the value matches the gauge's own accent (Apple Activity-ring style).
  2. **Status state** where colour *is* the meaning (`ON` in success green, `OFF` in muted — red is only for user-configured alarms).
  3. **Mode chip** reinforcing an explicit mode label (e.g. climate `HEATING` in warning).

**Don't:**
- Don't hardcode `SYSTEM_*` colors or hex literals in widget code (`tests/test_watchos_design_system.py` guards this; neutral `rgba(255,255,255,0.x)` tracks/overlays are the exception).
- Don't import colour values from `widgets/theme.py` in widgets.
- Don't tint a hero value just because it "looks nice" — tint the icon instead.
- Don't put inline `style="display: flex"` on an element carrying a `.hide-*` class — wrap it.
- Don't rely on `text-overflow: ellipsis` or `overflow: hidden` for built-in widget text — truncate in Python (`helpers.truncate_text`).
- Don't spread two bands with `space-evenly` — centre header + hero with `card_html(stack_gap_px=…)`. Three or more bands keep `space-evenly`; tall columns group their bands (see `progress.py`).

**Do:**
- Read `tests/test_watchos_design_system.py` before adding a widget — it documents the contract.
- Use `card_html()` from `widgets/_card.py` for standard caption/hero/chips cards.
- Tint gauge tracks with `css_rgba(accent, theme.tint_track_opacity)` when `theme.tint_track` is set (see `gauge.py`).
- Attach `.hide-short` / `.hide-small` to optional bands so cells degrade gracefully.

---

## Adding a New Widget

### Widget Interface

```python
class Widget(ABC):
    def render_html(self, ctx: CellContext, state: WidgetState) -> str:
        """Return an HTML fragment rasterized at the cell size."""

    def get_entities(self) -> list[str]:
        """Return entity IDs this widget depends on."""
```

`CellContext` (from `htmldoc.py`) carries `width`, `height`, `slot_index`, `theme`, `accent()`, `level_accent()`, and `is_compact`.

### Checklist

1. Create `custom_components/geekmagic/widgets/<name>.py` extending `Widget`.
2. Implement `render_html()` and (if entity-backed) `get_entities()`.
3. Register in `widgets/__init__.py` (`_ALL_WIDGETS` — `WIDGET_CLASSES` and schemas derive from it).
4. Populate `SCHEMA` with panel picker metadata:
   - `icon` (MDI), `category` (`values` / `home` / `time` / `history` / `pictures` / `custom`), one-line `description`, and `uses_label: False` if the widget ignores labels.
   - Conditional options use `visible_when` (`{"style": ["bar"]}`: every key must match one of its values against the stored value or option default). `tests/test_panel_metadata.py` validates all of this.
5. If introducing a new option type:
   - Add a fixture entry in `tests/fixtures/panel_option_shapes.json` (array editors end with the blank row inserted on "Add", from `frontend/src/panel-defaults.ts`). Both `tests/test_panel_contract.py` and `frontend/src/panel-contract.test.ts` validate this contract.
   - Add a validation branch in `ai/validation.py` (`validate_widget` or `ITEM_FIELDS`); `tests/ai/test_validation.py` feeds it every panel value.
6. If the widget needs a new kind of HA data input, add fetching to `FrameInputs.async_gather` (`frame.py`) and state handoff to `view.FrameData` / `view.assemble_widget_states` (`view.py`) — never to coordinator or preview alone.
7. Add unit tests in `tests/widgets/`.
8. Document and add samples:
   - Add a factory to `generate_widget_sizes()` in `scripts/generate_samples.py`.
   - Map the widget type to a sample name in `frontend/src/widget-previews.json` (or add to `WITHOUT_PREVIEW` in `tests/test_widget_previews.py`).
   - Run `uv run python scripts/update_samples.py`.
   - Add a section in `docs/widgets.md` (size row + options) and a row in `README.md`'s Widgets table (fullscreen / 2×2 / 3×3 only).

### Widget & Markup Helpers

Common helpers in `widgets/helpers.py`:
- `truncate_text`, `format_number`, `calculate_percent`, `parse_precision`, `stored_rgb`
- `get_binary_sensor_icon`, `get_domain_state_icon`, `translate_binary_state`

Markup helpers:
- `card_html`, `chip_html`, `header_html` in `widgets/_card.py`
- `mdi_span`, `svg_sparkline`, `svg_ring`, `svg_arc`, `image_data_uri` in `htmldoc.py`

---

## Adding a New Layout

### Layout Interface

```python
class Layout(ABC):
    def _calculate_slots(self) -> None:
        """Calculate slot rectangles (pure geometry)."""

    def render_image(self, renderer, widget_states) -> Image.Image:
        """Composite backdrop + widget cells + overlay engine-side."""
```

### Checklist

1. **Backend:**
   - `layouts/<name>.py` — create layout class extending `Layout`.
   - `layouts/__init__.py` — import and export the class.
   - `const.py` — add `LAYOUT_<NAME>` constant, entry in `LAYOUT_SLOT_COUNTS`, and display name in `LAYOUT_NAMES`.
   - `view.py` — add to `LAYOUT_CLASSES`.
2. **Frontend:** Nothing to do — the panel draws layout tiles from slot rects returned by `geekmagic/config` and the editor's click-to-select overlay from the rects returned by each preview.
3. **Documentation & Samples:**
   - Add to `generate_layout_samples()` in `scripts/generate_samples.py`.
   - Run `uv run python scripts/update_samples.py`.
   - Add image and row (name, ID, slots) to the matching family in `docs/layouts.md`.
4. **Tests:** Add a test class in `tests/layouts/test_layouts.py`.

---

## Adding a New Theme

Themes live in `custom_components/geekmagic/widgets/theme.py` (`Theme` dataclass). A theme is a complete design system, not just a palette swap — it owns colour roles, text-opacity hierarchy, per-cell chrome (`chrome_css`), fullscreen backdrop (`backdrop_css`), and optional overlay (`overlay_css`).

### Design Rules

- **Curated accents:** `accent_colors` is a small harmonised rotation (2–5 hues at comparable chroma/lightness). Note that `Theme.get_level_accent` automatically skips accents within `_ERROR_LOOKALIKE_DISTANCE` (redmean distance 80.0) of `theme.error`, except `theme.primary`.
- **Derived text hierarchy:** Dark themes composite white over their background at ~95% / ~62% / ~40% for primary / secondary / tertiary; light themes do the same with ink.
- **Restraint in chrome:** Hairlines over heavy borders, one consistent radius, subtle `inset 0 1px 0 rgba(255,255,255,0.06)` + y-offset shadow for elevated themes.
- **Font stack:** Include `const.SCRIPT_FAMILIES` right after the theme's primary face (before DejaVu) so CJK/Thai/Arabic/Devanagari render on HAOS.
- **Monochrome themes:** Set `monochrome=True` if the layout should strip per-widget colours before rendering (like `night`).

### Checklist

1. Define `THEME_<NAME>` in `widgets/theme.py`, register it in `THEMES`, and export it in `__all__`.
2. Run `uv run pytest tests/test_watchos_design_system.py` to verify colour/level-accent invariants.
3. Regenerate samples (`uv run python scripts/update_samples.py`) and add the theme to `README.md`.

---

## Adding a New Device Profile

Firmware profile adapters live in `custom_components/geekmagic/profiles.py`, built on `DeviceTransport` (`transport.py`) and data models in `models.py`.

### Checklist

1. Capture and document the device's HTTP endpoints under `docs/devices/<model>/` (use the `geekmagic-reverse-engineer` skill if probing a live device).
2. Add `MODEL_<NAME>` constant in `const.py`.
3. In `profiles.py`:
   - Add a `*_BUILTIN_MODES` mapping if the firmware has built-in clock/weather themes.
   - Implement a `FirmwareProfile` subclass declaring its `FirmwareCapabilities` and endpoint adapters (use `REBOOT_TIMEOUT` and `_reboot_request_reached_device` for reboot endpoints).
   - Wire it into `create_firmware_profile()` and `detect_firmware_profile()` (keep fingerprinting unambiguous and ordered so it doesn't shadow existing models).
4. Extend `dev/fake_device.py` if new endpoints or firmware behaviours need end-to-end coverage.
5. Add unit tests in `tests/test_device.py` and document compatibility in `docs/devices/README.md`.

---

## Adding a New Entity Platform

Home Assistant discovers entity platforms at `custom_components.<domain>.<platform>` (e.g. `custom_components.geekmagic.number`). Entity implementations live in `entities/` for organization, so **root-level stub modules are mandatory**:

```python
# custom_components/geekmagic/<platform>.py
"""<Platform> platform - re-exports from entities submodule."""

from .entities.<platform> import async_setup_entry

__all__ = ["async_setup_entry"]
```

### Checklist

1. Create implementation in `custom_components/geekmagic/entities/<platform>.py`.
2. Create stub at `custom_components/geekmagic/<platform>.py` re-exporting `async_setup_entry`.
3. Add `Platform.<PLATFORM>` to `PLATFORMS` in `custom_components/geekmagic/__init__.py`.

Omitting the root stub raises `ModuleNotFoundError: No module named 'custom_components.geekmagic.<platform>'`.

---

## Samples, Docs & README Image Conventions

### Regenerating Samples

```bash
uv run python scripts/update_samples.py
```

This runs:
- `scripts/generate_samples.py` (dashboard, widget size grids, layouts, themes)
- `scripts/generate_html_samples.py` (HTML widget gallery from `scripts/html_examples/*.html` → `samples/html/`; animated `.gif` examples must fit the 400 KB upload budget; `tests/test_html_examples.py` keeps template, image, and `docs/html-widget.md` in sync)
- `scripts/generate_hero.py` (`samples/hero.png`, perspective-lit onto `scripts/hero/screen-off.jpg` from `DEFAULT_SAMPLE` — change what it shows in the script, never edit the PNG directly)

Then it deletes any file under `samples/` that no generator produced (never hand-place files in `samples/`). Files are only rewritten when pixels change by more than `NOISE_TOLERANCE` (`scripts/sample_io.py`) so macOS and Linux renders do not fight over rounding noise.

The same run crops slot 0 of each mapped widget sample into `custom_components/geekmagic/frontend/previews/` (shipped with the integration, served at `/geekmagic_previews`; `samples/` itself is not installed by HACS). `frontend/src/widget-previews.json` maps widget types to samples and size classes.

**CI auto-regeneration (`.github/workflows/samples.yml`):** On same-repo PRs, CI regenerates samples on Linux and pushes a `chore: regenerate samples` commit if anything changed (you may need `git pull --rebase` before your next push). Fork PRs fail the check and instruct the contributor to run `update_samples.py`.

**UI screenshots** (`docs/panel-main.png`, `docs/panel-editor.png`, `docs/panel-layout-theme.png`, `docs/panel-widgets.png`, `docs/device-info.png`) are NOT samples: run `scripts/dev-ha screenshot` (`scripts/screenshot_panel.py`, headless Playwright) on demand.

### Docs Layout & Image Links

- `README.md` is rendered by HACS outside GitHub: use **absolute** `https://github.com/adrienbrault/geekmagic-hacs/blob/main/...` links and `https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/...` image URLs. Never link `github.com/user-attachments/...` uploads (they break in HACS).
- `docs/` pages link to each other and to `../samples/...` **relatively** (works on PR branches before samples reach `main`).
- **Outside tables:** always use `width="200"` for 240×240 sample renders.
- **Inside tables:** omit `width` so table columns dictate sizing.
- UI screenshots and `samples/hero.png` keep their own widths.

---

## AI Agent Tools (`ai/`, `llm.py`) & MCP Checks

`geekmagic__*` LLM tools let MCP clients and Assist edit views on HA 2026.11+. Add new tools in `ai/tools/` and register them in `TOOLS` (`ai/tools/__init__.py`, which defines agent presentation order).

### Rules

- **Admin-only & prefixed:** Every tool checks admin per call and uses the `geekmagic__` prefix (HA warns without it, errors from 2027.3).
- **Schema validation:** Writes go through `validate_widget` (`ai/validation.py`), driven by widget `SCHEMA`s.
- **Lazy import:** `homeassistant.helpers.llm` imported the `conversation` integration (needs `hassil`) before HA 2025.6, so `ai` is imported lazily and optionally from `__init__.py`.
- **Signed render links:** Tool results are text, so `geekmagic__render_view` returns a per-slot problem report plus a 10-minute unguessable `image_url` capability link. The HTTP view is registered at setup (aiohttp's router freezes once HA runs).
- **Eval-driven design:** Every write returns `async_report` (one call = one iteration); reports never echo options or templates (`_slot_summary`); `edit_widget` patches (`html_edits` are exact-once replacements); `render_view` renders drafts with stand-in states/forecasts/histories (`make_draft`); `eval_template` prints template output as text; animated views report `animation` (frame sheet, GIF, budget check).
- **Entity normalization:** `html` and `text` widgets store their entity in `options.entity_id`; the tools expose it as `entity_id` only (`widget_entity`).
- **Shared problem collector (`problems.py`, HA-free):** Used by both AI reports and the panel editor (`frontend/src/preview-problems.ts`) — never create a second checker. `view_problems` catches pre-render issues (entities, unusable stored options, HTML templates, numeric widgets on non-numeric entities); `render_checked` adds per-slot render exceptions, `ctx.extra["problems"]`, and `cellcheck` text cutoffs (including `text_cut_at_minimum` when `--text-shrink` still ellipsizes at 10 px). Give every new `Problem` kind structured fields for human phrasing and add a phrase in `preview-problems.ts`.
- **Template reference:** Keep `TEMPLATE_REFERENCE` (`widgets/html.py`) in sync with `docs/html-widget.md` (enforced by test).

### MCP & Agent Verification

Unit tests cannot exercise `llm.py` through core until `pytest-homeassistant-custom-component` ships HA 2026.11+. Two scripts verify against `scripts/dev-ha`:
- `scripts/dev-ha mcp-check` (`dev/mcp_check/`): deterministic stage runner (listing, MCP hints, read-only mode, editing session, signed render link, logs). Runs in the CI `e2e` job; run it after changing `ai/` and add checks for new tools or errors.
- `scripts/dev-ha agent-eval [scenario ...]` (`dev/agent_eval/`, scenarios: `desk`, `html`, `home`, `animated`; default `desk html`): runs a headless Claude Code agent (Sonnet; `AGENT_MODEL=opus`) with only dev HA MCP + `dev/screen_mcp.py`, then runs deterministic outcome checks. Outputs go to `dev/.state/agent-runs/<run>/` (`report.md`, `index.tsv`, `index.html`). Not in CI (costs money, requires Claude login). `KEEP=1` leaves views in place.

---

## Testing Details, E2E & CI Matrix

### Playwright E2E (`frontend/e2e/*.e2e.ts`)

`npm run e2e` (in `custom_components/geekmagic/frontend/`) starts or reuses `scripts/dev-ha` and runs serially against the shared HA + fake device.
- Each test uses a throwaway view (`fixtures.ts`) and must restore shared state (e.g. device view assignments).
- Call HA APIs through the page's own connection (`ws()`, `callService()`): CI's Node has no WebSocket.
- Assert on effects that cannot already be true (e.g. count fake-device uploads after an action, not `"status is Connected"`).
- HA UI gotchas: dropdown items are `menuitem`s; entity picker requires filling its own search box (stray keys open HA's quick bar) and pressing Enter (virtualized list never settles for click).

### CI Matrix = Home Assistant Matrix

`uv.lock` is gitignored on purpose so CI resolves fresh on every run. Each `pytest-homeassistant-custom-component` release pins one exact HA version and bumps `requires-python` in lockstep:

| CI Leg | Resolves To | Example (2026-09) |
|--------|-------------|-------------------|
| Python 3.12 | Oldest ptc supporting 3.12 | HA 2025.1.4 |
| Python 3.13 | Recent stable ptc | HA 2026.2.3 |
| Python 3.14 | Newest ptc (tracks HA betas) | HA 2026.9.0b6 |

The newest leg is **deliberately merge-blocking** so upstream deprecations surface before reaching users. If an upstream beta turns an unrelated PR red, fix it on `main`.

### Asyncio & Blocking Operations

Never block the HA event loop (no sync disk I/O, `urllib`, `time.sleep`, or CPU-heavy work in `async` functions). Offload image rendering and JPEG/PNG/GIF encoding via `await hass.async_add_executor_job(...)` (using `functools.partial` for kwargs). HTTP device communication uses `aiohttp` natively.
