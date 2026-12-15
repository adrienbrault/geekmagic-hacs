# GeekMagic HACS Integration

Home Assistant custom integration for GeekMagic displays (SmallTV Pro, Ultra, SD_PRO, and similar ESP8266-based 240×240 devices).

## Development

Use `uv` for all Python operations:

```bash
uv sync                       # Install dependencies (prebuilt blitz-py wheel from PyPI)
uv run pytest                 # Run unit tests (mocked, no HA or device required)
uv run pytest -v              # Verbose test run
uv run ruff check .           # Lint
uv run ruff format .          # Format
uv run ty check               # Type check (CI-enforced)
uv run pre-commit run --all   # Run all hooks (ruff, ty, pytest, frontend checks)
```

### Local Home Assistant (`scripts/dev-ha`)

`scripts/dev-ha` (Docker) starts a throwaway HA mounting this checkout read-only, with an emulated SmallTV Ultra (`dev/fake_device.py`) and 11 seeded views (no onboarding/login). `scripts/dev-ha restart` picks up Python changes.

- Ports live in `dev/.state/ports.env`; auth token in `dev/.state/token`. Always use `127.0.0.1`, never `localhost` (the venv's `aiodns` breaks on `localhost`).
- `GET http://127.0.0.1:<FAKE_PORT>/_fake/state` returns displayed file, theme, brightness, and recent requests (status ≥ 400 means the fake lacks an endpoint).
- Last pushed frame PNG: `GET /api/image_proxy/image.fake_display_display_preview`. On static view `"11 Camera"`, `geekmagic/preview/render` must be byte-identical to it.
- MCP checks: `scripts/dev-ha mcp-check` (deterministic, runs in CI `e2e`) and `scripts/dev-ha agent-eval` (headless Claude eval).

### Frontend Panel Build

```bash
cd custom_components/geekmagic/frontend
npm ci                # First time / lockfile changes
npm run typecheck     # TypeScript check
npm test              # Vitest unit tests
npm run build         # Rebuild dist/
npm run e2e           # Playwright E2E against scripts/dev-ha
```

**Always commit `dist/`** alongside `frontend/src/` changes — HACS clones the repo directly with no build step. The panel uses content-hash cache busting (`?h={sha256}`).

## Git Workflow

Follow **Conventional Commits** (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`, `style:`) and make small, atomic commits (one logical change per commit). Always run `uv run pre-commit run --all` before committing.

## Release Process

HACS detects new versions via GitHub releases. When asked to release:

1. Pick the semver bump: **Patch** (fixes), **Minor** (backward-compatible features), **Major** (breaking changes).
2. On an up-to-date `main` (`git pull --ff-only`), update `version` in `custom_components/geekmagic/manifest.json`.
3. Commit and push on `main`: `chore: bump version to X.Y.Z`.
4. Wait for CI, HACS, and Hassfest to pass **on the bump commit** (`gh run list --branch main`, `gh run watch <id>`). Never tag a red commit.
5. Tag the bump commit and push the tag:
   ```bash
   git tag -s X.Y.Z <bump-sha> -m "X.Y.Z"   # drop -s if signing fails
   git push origin X.Y.Z
   ```
6. Publish the release:
   ```bash
   gh release create X.Y.Z --verify-tag --generate-notes --title X.Y.Z
   ```
7. Append the curated Highlights section using the `release-highlights` skill (`.agents/skills/release-highlights/`) and run its verifier.
8. Report the release URL, PR list, and highlights.

**Critical release rules:**
- Tag MUST match `manifest.json` `version` exactly (verify with `git show <bump-sha>:custom_components/geekmagic/manifest.json`).
- Tag the bump commit, never an earlier commit.
- Plain semver tags only (`X.Y.Z`, no leading `v`).
- Never release unprompted and never move/reuse a published tag (fix forward with a new patch).

## Project Structure

```
custom_components/geekmagic/
├── __init__.py          # Integration entry, setup, platform registration
├── config_flow.py       # Device setup & options flow
├── coordinator.py       # DataUpdateCoordinator, render loop, push dedup
├── runtime.py           # Shared coordinator lookup, view-change fan-out, preview timeout
├── store.py             # Persistent view storage
├── panel.py             # Custom HA sidebar panel registration & static assets
├── websocket.py         # WebSocket API (views, config, devices, preview/render)
├── services.py          # geekmagic.show_view / set_view_cycling services
├── frame.py             # FrameInputs.async_gather (shared by coordinator & preview)
├── view.py              # HA-free core: build_layout, widget states, render_still/animated
├── animation.py         # Shared GIF frame timing (coordinator, preview, samples)
├── history.py           # Recorder history for chart/candlestick widgets
├── templating.py        # Jinja template evaluation helpers
├── entity_images.py     # Camera snapshot & media player album art fetching
├── image_source.py      # Image widget picture fetching
├── image_decode.py      # HA-free bounded picture decode
├── radar_source.py      # Rain Radar fetch + HA-wide cache (LibreWXR/RainViewer, OSM/GIBS)
├── map_tile_cache.py    # HA-free on-disk map tile cache (HTTP cache headers)
├── radar_tiles.py       # HA-free radar geometry, dBZ decoding, colour ramp, per-cell crops
├── radar_motion.py      # HA-free motion field + in-between frames (optional numpy)
├── htmldoc.py           # Blitz document assembly, fluid CSS kit, SVG helpers
├── renderer.py          # Canvas compositing & JPEG/PNG/GIF encoding
├── engine.py            # Single door to blitz_py (lazy import + self-test gate)
├── engine_probe.py      # Subprocess engine self-test, Store cache, repair issue
├── engine_selftest.py   # HA-free self-test child frame
├── problems.py          # HA-free per-cell problem collector (AI reports + editor warnings)
├── cellcheck.py         # Overflow / truncation detection for HTML cells
├── device.py            # High-level device facade
├── profiles.py          # Firmware profile adapters (Pro, Ultra, SD_PRO, Weather Clock)
├── transport.py         # Async HTTP transport & error handling
├── models.py            # Device & firmware data models
├── live_transaction.py  # Atomic upload-and-display transaction helper
├── icons.py             # Embedded MDI icon codepoint map
├── const.py             # Constants, layout IDs, config keys, SCRIPT_FAMILIES
├── ai/                  # LLM tools (prompt, lookup, validation, drafts, report, render, tools/)
├── llm.py               # HA 2026.11+ LLM platform (admin-only geekmagic__* tools)
├── widgets/             # Widget HTML fragments (base, _card, _cardfit, _textfit, theme, helpers, …)
├── layouts/             # Pure-geometry layouts (base, grid, hero, hero_simple, split, sidebar,
│                        # corner_hero, fullscreen, custom)
├── entities/            # Entity implementations (base, button, number, select, sensor, switch)
├── {button,image,number,select,sensor,switch}.py  # Root re-export stubs for HA discovery
├── frontend/            # TypeScript panel (src/, e2e/, committed dist/ & previews/)
├── fonts/               # Embedded Nunito, DejaVu Sans, MDI, Noto script subsets
├── manifest.json        # HACS metadata & exact blitz-py pin
└── strings.json         # UI translations
```

## Core Architecture & Seams

### Rendering Pipeline & Frame Deduplication
All drawing runs in the **Blitz HTML/CSS engine** (`blitz-py`, Stylo + Taffy + Parley + Vello; no browser), pinned **exactly** in `manifest.json` and `pyproject.toml`. Pillow handles pass compositing and JPEG/PNG/GIF encoding.

1. Coordinator triggers an update on interval (offloaded to executor for CPU work).
2. `Layout` computes slot rectangles (pure geometry).
3. One `render_layers` call composites the theme backdrop, one cell layer per widget (`htmldoc.build_cell_document` = theme CSS variables + fluid kit + `theme.chrome_css`), and optional `theme.overlay_css` (glow themes add blurred cell underlays). Each cell keeps its own CSS viewport (`vmin`/`vw`, `@media`) and is clipped to its rect.
4. Encoded JPEG (or `dashboard.gif` when animated, ≤ 400 KB) is uploaded unless byte-identical to the last successful push (`coordinator._async_push_frame` — avoids ESP8266 flash wear, issue #96). Call `_invalidate_push()` from any path that changes what the device displays behind the coordinator's back.

### Preview Parity & HA-Free Core
**The panel preview is the device frame.** Both the coordinator and `geekmagic/preview/render` flow through:
`view.build_layout` → `FrameInputs.async_gather` (`frame.py`) → `FrameInputs.widget_states` → `view.render_still` / `view.render_animated`.

- Any new widget data source goes into `FrameInputs` + `view.FrameData`/`assemble_widget_states`, **never** into the coordinator or preview alone.
- `view.py`, `htmldoc.py`, `layouts/`, `widgets/`, `renderer.py`, `problems.py`, `cellcheck.py`, `radar_tiles.py`, and `engine_selftest.py` MUST stay **HA-free** (no `homeassistant` imports) so CLI tools, sample generators, and the subprocess engine self-test can import them standalone.
- `tests/test_preview_parity.py` asserts byte-identical PNGs between coordinator and preview.

### Subprocess Engine Self-Test Gate
To prevent a native crash in `blitz-py` (e.g. `SIGILL` on an HAOS VM, issue #262) from crash-looping Home Assistant Core:
- **Never** `import blitz_py` at module level or store module-level `HAS_*` flags. Always go through `engine.get_engine()` / `engine_available()`.
- `async_setup` holds the gate closed and runs one subprocess self-test (`engine_probe.py` → `engine_selftest.py`). Every HA render path awaits `async_engine_ready(hass)` first.

### AI Agent Tools & Shared Problem Collector
- `ai/` + `llm.py` expose admin-only `geekmagic__*` tools on HA 2026.11+ (imported lazily from `__init__.py` for compatibility with older HA).
- `ai/` uses `runtime.py` for coordinator lookup and view-change fan-out — never import `websocket.py` from `ai/`.
- `problems.py` (HA-free) + `cellcheck.py` are the single source of truth for per-cell issues, shared by AI `describe_view`/`render_view` reports and the panel editor (`frontend/src/preview-problems.ts`).

### Frontend Panel Pattern
- `frontend/src/geekmagic-panel.ts` is the shell; `components/` holds Lit elements (`gm-device-card`, `gm-view-editor`, `gm-widget-options`, `gm-screen`, `gm-dialog`, `gm-menu`).
- Pure business logic lives in tested TS modules (`view-ops.ts`, `option-visibility.ts`, `rotation.ts`, `preview-queue.ts`, `animation-preview.ts`, `minute-timer.ts`, `preview-problems.ts`, `widget-previews.ts`, `format.ts`) with Vitest coverage.
- Use stable HA elements only; dialogs and menus are our own (`gm-dialog`, `gm-menu`).
- **Panel ↔ Widget Contract:** `tests/fixtures/panel_option_shapes.json` is validated by both `tests/test_panel_contract.py` and `frontend/src/panel-contract.test.ts`. A broken widget costs only its own cell (`BrokenWidget`), never the device update loop.

### Device API & Display Constraints
- HTTP endpoints: `POST /doUpload?dir=/image/`, `GET /set?img=/image/{file}`, `GET /set?theme=3`, `GET /set?brt={0-100}`, `GET /app.json` (profile-specific variants live in `profiles.py`).
- Display: 240×240 px (~4 cm diagonal, viewed from 0.6–1 m), minimum font size 10–12 px, high-contrast light-on-dark, JPEG preferred (~2.5 s vs ~5.8 s PNG), animated GIF ≤ 400 KB.

## Critical Invariants & Sharp Edges

1. **No module-level `blitz_py` import:** Every engine call goes through `engine.get_engine()`; never memoize an engine-less `None` result (`tests/test_engine_probe.py` enforces this).
2. **Exact `blitz-py` pin:** Keep `manifest.json` and `pyproject.toml` on the same `==` pin; moving versions requires running tests + `scripts/update_samples.py`.
3. **Preview parity:** All widget data inputs belong in `FrameInputs` (`frame.py`) + `view.FrameData` (`view.py`), never duplicated in coordinator or preview.
4. **HA-free rendering core:** Never import `homeassistant` inside `view.py`, `htmldoc.py`, `engine*.py`, `widgets/`, `layouts/`, `renderer.py`, `problems.py`, or `cellcheck.py`.
5. **No hardcoded widget colours:** Widgets MUST use theme CSS variables (`var(--text-primary)`, `ctx.accent()`, `ctx.level_accent()`) — never `SYSTEM_*` or hex literals (`tests/test_watchos_design_system.py`). Inside SVG paint attributes, `var(--x)` does NOT resolve: pass `css_rgb(ctx.theme.<role>)`.
6. **Keep `_textfit._ref_width` NaN sanitization intact:** A `NaN` leaking into `fit_hero` disables width bounds and truncation ("massive text" bug). Truncate built-in widget text in Python (`helpers.truncate_text` / `_textfit`), not via `overflow: hidden`.
7. **Animation memo completeness:** Always pass pictures as `data:` URIs (never engine `resources` or `file://` URLs) so `Layout.animation_memo` keys stay complete.
8. **HA platform discovery stubs:** Every entity platform in `entities/<platform>.py` MUST have a root stub `custom_components/geekmagic/<platform>.py` re-exporting `async_setup_entry`.
9. **No raw `hass.data` string lookups or deprecated HA APIs:** Use `dr.async_get(hass)` / `er.async_get(hass)` / `ar.async_get(hass)` and `dr.async_entries_for_config_entry`. Never block the event loop (offload rendering/encoding via `hass.async_add_executor_job`).
10. **Commit `frontend/dist/` and keep samples/contracts in sync:** Any new option type updates `tests/fixtures/panel_option_shapes.json` and `ai/validation.py`; UI changes rebuild `dist/`; visual changes run `uv run python scripts/update_samples.py`.

## Deep-Dive Documentation

- **Rendering engine, `blitz-py` history, CSS/Blitz gotchas, fluid kit, fonts, animations & self-test gate:** [`docs/dev/rendering-engine.md`](docs/dev/rendering-engine.md)
- **Extending the integration (design system, adding widgets/layouts/themes/profiles/platforms, samples, AI tools, E2E & CI matrix):** [`docs/dev/extending.md`](docs/dev/extending.md)
- **User & hardware reference docs:** [`docs/README.md`](docs/README.md)
