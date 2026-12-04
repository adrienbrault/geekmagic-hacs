"""Rain Radar widget: placeholder, frame timing, size rules and GIF budget."""

from __future__ import annotations

import itertools
import re
from datetime import UTC, datetime, timedelta
from typing import ClassVar
from zoneinfo import ZoneInfo

import pytest

from custom_components.geekmagic.ai.render import gif_frames
from custom_components.geekmagic.animation import frame_timing
from custom_components.geekmagic.const import MAX_IMAGE_SIZE
from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.layouts.fullscreen import FullscreenLayout
from custom_components.geekmagic.layouts.hero_simple import HeroSimpleLayout
from custom_components.geekmagic.renderer import Renderer
from custom_components.geekmagic.view import _radar_cell, render_animated, render_still
from custom_components.geekmagic.widgets import RadarWidget, WidgetConfig, build_widget
from custom_components.geekmagic.widgets.radar import LOOP_SECONDS, credit_lines, tick_windows
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import get_theme
from scripts.generate_samples import create_fake_radar

NEWEST = datetime(2026, 11, 16, 8, 20, tzinfo=UTC)
NOW = NEWEST + timedelta(minutes=6)
THEME = get_theme("watchos")


@pytest.fixture(scope="module")
def snapshot():
    return create_fake_radar(NEWEST)


@pytest.fixture(scope="module")
def heavy():
    return create_fake_radar(NEWEST, heavy=True)


def _widget(**options) -> RadarWidget:
    return RadarWidget(WidgetConfig(widget_type="radar", slot=0, options=options))


def _ctx(width: int, height: int) -> CellContext:
    return CellContext(width=width, height=height, slot_index=0, theme=THEME)


def _render(widget, snapshot, width=240, height=240, *, now=NOW, entities=None) -> str:
    cell = _radar_cell(snapshot, (0, 0, width, height), widget) if snapshot is not None else None
    state = WidgetState(radar=cell, now=now, entities=entities or {})
    return widget.render_html(_ctx(width, height), state)


# --- options ----------------------------------------------------------------------


def test_defaults():
    widget = _widget()
    assert widget.zoom == 7
    assert widget.source == "librewxr"
    assert widget.map_style == "streets"
    assert widget.history_seconds == 7200
    assert widget.frame_count == 13
    assert widget.smooth
    assert widget.is_animated()
    assert widget.animation_seconds() == LOOP_SECONDS
    assert widget.location is None
    assert widget.get_entities() == []


def test_options():
    widget = _widget(
        zoom="Wide",
        map_style="Satellite",
        history="1 hour",
        animate=False,
        latitude=50,
        longitude="8.5",
        forecast_entity="sensor.next_rain",
    )
    assert widget.zoom == 5
    assert widget.map_style == "satellite"
    assert widget.history_seconds == 3600
    assert widget.frame_count == 7
    assert not widget.is_animated()
    assert widget.animation_seconds() is None
    assert widget.location == (50.0, 8.5)
    assert widget.get_entities() == ["sensor.next_rain"]


@pytest.mark.parametrize(
    "options",
    [
        {"latitude": 50},
        {"latitude": "", "longitude": ""},
        {"latitude": 91, "longitude": 8},
        {"latitude": "x", "longitude": 8},
        {"latitude": float("nan"), "longitude": 8},
    ],
)
def test_incomplete_or_invalid_location_means_home(options):
    assert _widget(**options).location is None


def test_garbage_options_build():
    widget = build_widget(
        {
            "type": "radar",
            "options": {
                "zoom": 3,
                "map_style": ["Dark"],
                "history": None,
                "forecast_entity": 7,
                "latitude": [],
            },
        }
    )
    assert isinstance(widget, RadarWidget)
    assert widget.zoom == 7
    assert widget.source == "librewxr"
    assert widget.map_style == "streets"
    assert widget.history_seconds == 7200
    assert widget.frame_count == 13
    assert widget.smooth


# --- placeholder ------------------------------------------------------------------


@pytest.mark.parametrize("size", [240, 120, 72])
def test_placeholder_without_frames(size):
    html = _render(_widget(), None, size, size)
    assert "RADAR" in html.upper()
    assert "<img" not in html


# --- frame timing -----------------------------------------------------------------


def test_tick_windows():
    windows, hold = tick_windows(7, 28)
    assert hold == 10
    assert windows[0] == (9.5, 12.5)
    assert windows[-1] == (24.5, 27.5)
    windows, hold = tick_windows(4, 28)
    assert hold == 10
    assert [end for _, end in windows] == [15.5, 21.5, 27.5]
    # Smooth: one tick per moment after the newest frame's hold
    windows, hold = tick_windows(19, 28, older_ticks=18)
    assert hold == 10
    assert windows[0] == (9.5, 10.5)
    assert windows[-1] == (26.5, 27.5)


def test_frame_times():
    times = tuple(1000 + 600 * k for k in range(13))
    newest = times[-1]
    smooth = _widget().frame_times(times)
    assert len(smooth) == 19
    assert smooth[0] == times[0]
    assert smooth[-1] == newest
    steps = [b - a for a, b in itertools.pairwise(smooth)]
    assert all(390 <= step <= 410 for step in steps)  # 7200 s over 18 steps
    stepped = _widget(smooth=False).frame_times(times)
    assert stepped == tuple(newest - 1200 * k for k in range(6, -1, -1))
    assert _widget(history="1 hour", smooth=False).frame_times(times) == tuple(
        newest - 1200 * k for k in range(3, -1, -1)
    )
    assert _widget(animate=False).frame_times(times) == (newest,)
    assert _widget().frame_times((newest,)) == (newest,)
    assert _widget().frame_times(()) == ()


def _keyframes(html: str) -> dict[str, str]:
    return dict(re.findall(r"@keyframes (\w+)\{(.*?\})\}", html))


@pytest.mark.parametrize(
    ("options", "count"),
    [
        ({"history": "1 hour", "smooth": False}, 4),
        ({"history": "2 hours", "smooth": False}, 7),
        ({"history": "1 hour"}, 19),
        ({}, 19),
    ],
)
def test_newest_frame_shows_first_and_edges_avoid_ticks(snapshot, options, count):
    html = _render(_widget(**options), snapshot)
    frames = _keyframes(html)
    assert len(frames) == count
    newest = frames[f"rf{count - 1}"]
    assert newest.startswith("0%,")
    assert newest.split("{", 1)[1].startswith("opacity:1")
    ticks = frame_timing(LOOP_SECONDS).frame_count
    assert ticks == 28
    for name, body in frames.items():
        for pct in re.findall(r"([\d.]+)%", body):
            value = float(pct)
            if value in (0.0, 100.0):
                continue
            tick = value / 100 * ticks
            assert abs(tick - round(tick)) > 0.1, (name, value)
        # Older frames start hidden
        if name != f"rf{count - 1}":
            assert body.startswith("0%,") and body.split("{", 1)[1].startswith("opacity:0")


@pytest.mark.parametrize(("smooth", "newest"), [(True, "rf18"), (False, "rf6")])
def test_exactly_one_frame_visible_on_every_tick(snapshot, smooth, newest):
    html = _render(_widget(smooth=smooth), snapshot)
    frames = _keyframes(html)
    ticks = frame_timing(LOOP_SECONDS).frame_count

    def visible(body: str, pct: float) -> bool:
        for selectors, value in re.findall(r"([\d.%,]+)\{opacity:(\d)\}", body):
            bounds = [float(p.rstrip("%")) for p in selectors.split(",")]
            if bounds[0] <= pct <= bounds[-1]:
                return value == "1"
        raise AssertionError(pct)

    for tick in range(ticks):
        pct = tick / ticks * 100
        shown = [name for name, body in frames.items() if visible(body, pct)]
        assert len(shown) == 1, (tick, shown)
    assert [name for name, body in frames.items() if visible(body, 0.0)] == [newest]


def test_still_shows_only_the_newest_frame(snapshot):
    html = _render(_widget(animate=False), snapshot)
    assert "@keyframes" not in html
    assert html.count('style="position:absolute;left:0;top:0;width:100%') == 2  # base, frame
    assert "08:20" in html


def test_labels_use_frame_times_in_the_frame_timezone(snapshot):
    paris = NOW.astimezone(ZoneInfo("Europe/Paris"))
    html = _render(_widget(), snapshot, now=paris)
    assert "09:20" in html  # newest frame, UTC+1
    assert "07:20" in html  # oldest, two hours earlier
    # Unchanged data renders identical bytes, however late the frame
    assert html == _render(_widget(), snapshot, now=paris + timedelta(minutes=2))


def test_stale_label_turns_warning(snapshot):
    assert "var(--warning);white-space" not in _render(_widget(), snapshot)
    late = _render(_widget(), snapshot, now=NEWEST + timedelta(minutes=45))
    assert "color:var(--warning)" in late


# --- size rules -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("size", "shown"),
    [
        # (time capsule, timeline, credit)
        ((240, 240), (True, True, True)),
        ((228, 150), (True, True, True)),
        ((111, 111), (True, True, True)),
        ((228, 76), (True, False, False)),
        ((72, 72), (False, False, False)),
    ],
)
def test_cell_size_rules(snapshot, size, shown):
    capsule, timeline, credit = shown
    html = _render(_widget(), snapshot, *size)
    assert "background:var(--error)" in html  # home marker, always
    assert ("08:20" in html) is capsule
    assert ('background:rgba(0,0,0,0.55)">' in html) is timeline
    assert ("OpenStreetMap" in html) is credit
    # The map, then every frame
    assert html.count("<img") == 1 + 19


@pytest.mark.parametrize(
    ("options", "credit"),
    [
        ({}, "LibreWXR · ©\u00a0OpenStreetMap contributors"),
        ({"source": "RainViewer"}, "RainViewer · ©\u00a0OpenStreetMap contributors"),
        ({"map_style": "Dark"}, "LibreWXR · NASA GIBS"),
        ({"map_style": "Satellite", "source": "RainViewer"}, "RainViewer · NASA GIBS"),
    ],
)
def test_attribution_names_the_source_and_map(snapshot, options, credit):
    widget = _widget(**options)
    assert f">{credit}</div>" in _render(widget, snapshot)
    assert widget.source in {"librewxr", "rainviewer"}


@pytest.mark.parametrize("map_style", ["nope", 7, None, ""])
def test_an_unknown_map_style_is_streets(snapshot, map_style):
    widget = _widget(map_style=map_style)
    assert widget.map_style == "streets"
    assert _render(widget, snapshot) == _render(_widget(), snapshot)


@pytest.mark.parametrize("size", [(100, 100), (114, 114), (240, 114)])
def test_the_nasa_credit_fits_one_line_with_the_source(snapshot, size):
    """Short enough to sit beside the source even in the smallest credited cell."""
    width, height = size
    html = _render(_widget(map_style="Dark", source="RainViewer"), snapshot, width, height)
    lines = re.findall(r'<div style="white-space:nowrap">([^<]*)</div>', html)
    assert lines == ["RainViewer · NASA GIBS"]


@pytest.mark.parametrize("theme", ["watchos", "retro"])
@pytest.mark.parametrize("size", [(100, 100), (114, 114), (130, 130), (240, 114)])
def test_the_full_openstreetmap_credit_wraps_into_the_cell(snapshot, theme, size):
    """OpenStreetMap's tile policy: "© OpenStreetMap contributors", on the map."""
    width, height = size
    widget = _widget()
    cell = _radar_cell(snapshot, (0, 0, width, height), widget)
    ctx = CellContext(width=width, height=height, slot_index=0, theme=get_theme(theme))
    html = widget.render_html(ctx, WidgetState(radar=cell, now=NOW))

    lines = re.findall(r'<div style="white-space:nowrap">([^<]*)</div>', html)
    assert " ".join(lines).replace(" · ", " ") == "LibreWXR ©\u00a0OpenStreetMap contributors"
    inset = max(4.0, 6 * max(width, height) / 240)
    font = max(7.0, round(7.5 * max(width, height) / 240, 1))
    for line in lines:
        assert credit_lines([line], width - 2 * inset - 0.7 * font, font, ctx.theme) == [line]


def test_credit_lines_join_names_then_wrap_words():
    theme = get_theme("watchos")
    names = ["LibreWXR", "©\u00a0OpenStreetMap contributors"]
    assert credit_lines(names, 1000, 7, theme) == ["LibreWXR · ©\u00a0OpenStreetMap contributors"]
    assert credit_lines(names, 105, 7, theme) == ["LibreWXR", "©\u00a0OpenStreetMap contributors"]
    assert credit_lines(names, 80, 7, theme) == ["LibreWXR", "©\u00a0OpenStreetMap", "contributors"]
    # A word wider than the line keeps a line of its own
    assert credit_lines(names, 10, 7, theme) == ["LibreWXR", "©\u00a0OpenStreetMap", "contributors"]


def test_next_hour_segments(snapshot):
    forecast = EntityState(
        "sensor.next_rain",
        "x",
        {"1_hour_forecast": {"0 min": "Temps sec", "20 min": "Pluie forte", "40 min": "??"}},
    )
    html = _render(
        _widget(forecast_entity="sensor.next_rain"),
        snapshot,
        entities={"sensor.next_rain": forecast},
    )
    assert "background:var(--secondary)" in html
    assert "background:var(--muted)" in html
    # Two hours of past then one of forecast: "now" at two thirds
    assert "left:66.67%" in html


def test_no_hex_colours(snapshot):
    html = _render(_widget(forecast_entity="sensor.x"), snapshot)
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", re.sub(r'src="[^"]*"', "", html))


# --- rendered ---------------------------------------------------------------------


def _states(layout, snapshot):
    states = {}
    for slot in layout.slots:
        if slot.widget is None:
            continue
        states[slot.index] = WidgetState(
            radar=_radar_cell(snapshot, slot.rect, slot.widget), now=NOW
        )
    return states


def test_still_render_is_the_first_animation_frame(snapshot):
    renderer = Renderer()
    layout = FullscreenLayout()
    layout.set_widget(0, _widget())
    states = _states(layout, snapshot)
    timing = frame_timing(LOOP_SECONDS)
    frames = layout.render_animation(renderer, states, list(timing.times[:11]))
    assert frames is not None
    still = render_still(renderer, layout, states)
    assert still.tobytes() == frames[0].tobytes()
    # The newest frame holds the first ten ticks, then the oldest takes over
    assert frames[9].tobytes() == frames[0].tobytes()
    assert frames[10].tobytes() != frames[0].tobytes()


@pytest.mark.parametrize(
    ("layout_class", "smooth", "share"),
    [
        (FullscreenLayout, True, 0.8),
        (HeroSimpleLayout, True, 0.8),
        (FullscreenLayout, False, 0.5),
        (HeroSimpleLayout, False, 0.5),
    ],
)
def test_heavy_rain_gif_fits_the_upload_budget(heavy, layout_class, smooth, share):
    # Smooth motion changes most pixels on every tick: it costs far more
    # than stepped frames, but stays within the device's budget
    renderer = Renderer()
    layout = layout_class()
    layout.theme = get_theme("neon")  # the glow pass is the costliest
    layout.set_widget(0, _widget(smooth=smooth))
    timing = frame_timing(LOOP_SECONDS)
    frames = layout.render_animation(renderer, _states(layout, heavy), list(timing.times))
    assert frames is not None
    gif = renderer.to_gif(frames, fps=timing.fps)
    assert len(gif) < MAX_IMAGE_SIZE * share


def test_newest_frame_is_visible_without_animation(snapshot):
    html = _render(_widget(), snapshot)
    styles = re.findall(r'<img src="data:[^"]*" style="([^"]*)"', html)
    frame_styles = [st for st in styles if "animation:" in st]
    assert len(frame_styles) == 19
    assert "opacity:0" not in frame_styles[-1]
    assert all("opacity:0" in st for st in frame_styles[:-1])


def test_still_radar_fetches_and_shows_only_now(snapshot):
    still = _widget(animate=False)
    assert still.frames_to_fetch == 1
    assert _widget().frames_to_fetch == 13
    assert _widget(history="1 hour").frames_to_fetch == 7
    assert _widget(history="30 min").frames_to_fetch == 4
    # No past to show: no timeline without a forecast...
    assert "background:var(--warning)" not in _render(still, snapshot)
    # ...and only the next hour with one, "now" at its left edge
    forecast = EntityState("sensor.next_rain", "x", {"1_hour_forecast": [0, 3.0]})
    html = _render(
        _widget(animate=False, forecast_entity="sensor.next_rain"),
        snapshot,
        entities={"sensor.next_rain": forecast},
    )
    assert "left:0.00%;top:-2px" in html
    assert "left:50.00%" in html
    assert "background:var(--warning)" not in html


def _light_rain_snapshot(snapshot):
    """Rain without a single red pixel: nothing else in the GIF is red."""
    from io import BytesIO

    from PIL import Image, ImageDraw

    from custom_components.geekmagic.radar_tiles import RadarSnapshot

    rings = [
        ((194, 180, 130, 140), 200),
        ((108, 209, 235, 255), 150),
        ((0, 154, 213, 255), 100),
        ((0, 85, 136, 255), 50),
    ]
    tiles = []
    for k, (stamp, _) in enumerate(snapshot.frames):
        tile = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        for color, radius in rings:
            cx = 180 + 8 * k
            draw.ellipse((cx - radius, 300 - radius, cx + radius, 300 + radius), fill=color)
        buf = BytesIO()
        tile.save(buf, format="PNG")
        tiles.append((stamp, buf.getvalue()))
    return RadarSnapshot(tiles, (0, 0), snapshot.base)


@pytest.mark.parametrize("theme", ["watchos", "classic"])
@pytest.mark.parametrize("layout_class", [FullscreenLayout, HeroSimpleLayout])
def test_home_marker_stays_red_in_the_gif(snapshot, theme, layout_class):
    """The few marker pixels keep their own palette entry instead of turning tan."""
    from io import BytesIO

    from PIL import Image

    renderer = Renderer()
    layout = layout_class()
    layout.theme = get_theme(theme)
    layout.set_widget(0, _widget())
    timing = frame_timing(LOOP_SECONDS)
    states = _states(layout, _light_rain_snapshot(snapshot))
    frames = layout.render_animation(renderer, states, list(timing.times))
    assert frames is not None
    gif = renderer.to_gif(frames, fps=timing.fps, keep_colors=layout.animation_key_colors())
    first = Image.open(BytesIO(gif)).convert("RGB")
    x1, y1, x2, y2 = layout.slots[0].rect
    pixel = first.getpixel(((x1 + x2) // 2, (y1 + y2) // 2))
    assert isinstance(pixel, tuple)
    r, g, b = pixel[:3]
    assert r >= 220, (r, g, b)
    assert r - max(g, b) >= 100, (r, g, b)


@pytest.mark.parametrize("theme", ["watchos", "classic"])
@pytest.mark.parametrize("layout_class", [FullscreenLayout, HeroSimpleLayout])
def test_timeline_cursor_keeps_its_colour_in_the_gif(snapshot, theme, layout_class):
    """The timeline cursor's few pixels keep the theme's warning colour."""
    from io import BytesIO

    from PIL import Image

    renderer = Renderer()
    layout = layout_class()
    layout.theme = get_theme(theme)
    layout.set_widget(0, _widget())
    timing = frame_timing(LOOP_SECONDS)
    states = _states(layout, _light_rain_snapshot(snapshot))
    frames = layout.render_animation(renderer, states, list(timing.times))
    assert frames is not None
    gif = renderer.to_gif(frames, fps=timing.fps, keep_colors=layout.animation_key_colors())
    first = Image.open(BytesIO(gif)).convert("RGB")
    warning = tuple(layout.theme.warning[:3])
    colors = first.getcolors(maxcolors=first.width * first.height) or []
    exact = sum(count for count, color in colors if color == warning)
    assert exact >= 10, (warning, exact)


def test_over_budget_smooth_loop_falls_back_to_stepped(heavy, monkeypatch):
    # Over the upload budget, the smooth loop gives way to stepped frames
    # (smaller) instead of the device falling back to a still
    from custom_components.geekmagic import view

    renderer = Renderer()
    layout = FullscreenLayout()
    layout.set_widget(0, _widget())
    states = _states(layout, heavy)
    cell = states[0].radar
    assert cell.smooth
    assert cell.fallback is not None
    assert len(cell.fallback.frames) == 7
    smooth = render_animated(renderer, layout, states)
    assert smooth is not None
    monkeypatch.setattr(view, "MAX_IMAGE_SIZE", len(smooth.gif) - 1)
    # The budget isn't part of the remembered loop's input: a fresh layout
    fresh = FullscreenLayout()
    fresh.set_widget(0, _widget())
    stepped = render_animated(renderer, fresh, _states(fresh, heavy))
    assert stepped is not None
    assert len(stepped.gif) < len(smooth.gif)
    # Same newest frame first: the still doesn't change
    assert stepped.first_frame.tobytes() == smooth.first_frame.tobytes()
    # Both start the replay on the oldest frame; then the smooth one moves
    # on. Each GIF has its own palette: the same picture differs by its
    # quantization only
    fps = frame_timing(LOOP_SECONDS).fps
    smooth_played = gif_frames(smooth.gif, fps)
    stepped_played = gif_frames(stepped.gif, fps)
    assert _mean_difference(stepped_played[10], smooth_played[10]) < 3
    assert _mean_difference(stepped_played[12], smooth_played[12]) > 6


def _mean_difference(a, b) -> float:
    """Mean per-channel difference of two RGB frames (0-255)."""
    from PIL import ImageChops, ImageStat

    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


def test_a_remembered_over_budget_loop_is_not_drawn_again(heavy, monkeypatch):
    """The stepped fallback is remembered with the smooth loop's input.

    An over-budget loop is drawn twice (smooth, then stepped) once per
    snapshot; the next unchanged refresh makes no engine call and gets
    the stepped GIF again.
    """
    from custom_components.geekmagic import view
    from custom_components.geekmagic.htmldoc import render_layers_image

    renderer = Renderer()
    probe = FullscreenLayout()
    probe.set_widget(0, _widget())
    smooth = render_animated(renderer, probe, _states(probe, heavy))
    assert smooth is not None
    monkeypatch.setattr(view, "MAX_IMAGE_SIZE", len(smooth.gif) - 1)

    calls: list[None] = []

    def counting(*args, **kwargs):
        calls.append(None)
        return render_layers_image(*args, **kwargs)

    monkeypatch.setattr("custom_components.geekmagic.layouts.base.render_layers_image", counting)
    layout = FullscreenLayout()
    layout.set_widget(0, _widget())
    stepped = render_animated(renderer, layout, _states(layout, heavy))
    assert stepped is not None
    assert len(stepped.gif) < len(smooth.gif)
    assert len(calls) == 2 * frame_timing(LOOP_SECONDS).frame_count

    # The next refresh: new states, the same documents
    again = render_animated(renderer, layout, _states(layout, heavy))
    assert again is stepped
    assert len(calls) == 2 * frame_timing(LOOP_SECONDS).frame_count


def test_stepped_and_still_cells_have_no_fallback(snapshot):
    stepped = _radar_cell(snapshot, (0, 0, 240, 240), _widget(smooth=False))
    still = _radar_cell(snapshot, (0, 0, 240, 240), _widget(animate=False))
    assert stepped is not None and still is not None
    assert not stepped.smooth and stepped.fallback is None
    assert not still.smooth and still.fallback is None


def test_lighter_animation_is_the_stepped_cell(snapshot):
    widget = _widget()
    cell = _radar_cell(snapshot, (0, 0, 240, 240), widget)
    assert cell is not None and cell.fallback is not None
    state = WidgetState(radar=cell, now=NOW)
    lighter = widget.lighter_animation(state)
    assert lighter is not None
    assert lighter.radar is cell.fallback
    assert lighter.now == NOW
    # Nothing lighter than stepped frames, a still or no radar at all
    assert widget.lighter_animation(lighter) is None
    assert widget.lighter_animation(WidgetState()) is None
    other = build_widget({"type": "html", "options": {"html": "x", "animate": True}})
    assert other is not None and other.lighter_animation(state) is None


class _Counts:
    """Calls of the radar's expensive preparation steps."""

    def __init__(self, monkeypatch) -> None:
        from custom_components.geekmagic import radar_motion, radar_tiles

        self.decode = self.flow = self.morph = 0

        def wrap(module, name, attr):
            original = getattr(module, name)

            def counted(*args, **kwargs):
                setattr(self, attr, getattr(self, attr) + 1)
                return original(*args, **kwargs)

            monkeypatch.setattr(module, name, counted)

        wrap(radar_tiles, "decode_field", "decode")
        wrap(radar_motion, "image_flow", "flow")
        wrap(radar_motion, "image_morph", "morph")

    def total(self) -> tuple[int, int, int]:
        return self.decode, self.flow, self.morph


def _frame_documents(layout, snapshot, now=NOW) -> list[str]:
    """One refresh: the states assembled, then each cell's document."""
    from custom_components.geekmagic.view import assemble_widget_states

    class Data:
        chart_history: ClassVar[dict] = {}
        candlestick_data: ClassVar[dict] = {}
        weather_forecasts: ClassVar[dict] = {}
        source_images: ClassVar[dict] = {}
        templates: ClassVar[dict] = {}

        def __init__(self) -> None:
            self.radar = {slot.widget: snapshot for slot in layout.slots if slot.widget}

        def picture(self, entity_id, kind):
            return None

    states = assemble_widget_states(layout, lambda _: None, Data(), now)
    return [document for _, document, _ in layout.cell_documents(states)]


def test_refreshes_between_snapshots_prepare_the_radar_once(monkeypatch):
    """Decoding and motion run once per snapshot; later refreshes reuse them.

    The widget's documents come out identical, so the animated render
    can be skipped too.
    """
    counts = _Counts(monkeypatch)
    layout = FullscreenLayout()
    layout.set_widget(0, _widget())
    snapshot = create_fake_radar(NEWEST)

    first = _frame_documents(layout, snapshot)
    prepared = counts.total()
    assert prepared[0] == len(snapshot.frames)
    assert prepared[1] == len(snapshot.frames) - 1
    assert prepared[2] > 0
    later = _frame_documents(layout, snapshot, NOW + timedelta(minutes=3))

    assert counts.total() == prepared
    assert later == first


def test_a_new_snapshot_prepares_again(monkeypatch):
    counts = _Counts(monkeypatch)
    layout = FullscreenLayout()
    layout.set_widget(0, _widget())
    before = _frame_documents(layout, create_fake_radar(NEWEST))
    prepared = counts.total()

    after = _frame_documents(layout, create_fake_radar(NEWEST + timedelta(minutes=10)))

    assert counts.decode == 2 * prepared[0]
    assert counts.flow == 2 * prepared[1]
    assert after != before


@pytest.mark.parametrize("options", [{"history": "1 hour"}, {"smooth": False}, {"animate": False}])
def test_an_option_change_crops_again(monkeypatch, options):
    """Same snapshot, other moments: new crops; decoding and motion are kept."""
    counts = _Counts(monkeypatch)
    snapshot = create_fake_radar(NEWEST)
    layout = FullscreenLayout()
    layout.set_widget(0, _widget())
    before = _frame_documents(layout, snapshot)
    decoded, flows, _ = counts.total()

    layout.set_widget(0, _widget(**options))
    after = _frame_documents(layout, snapshot)

    assert (counts.decode, counts.flow) == (decoded, flows)
    assert after != before


def test_only_staleness_changes_the_html_over_time(snapshot):
    """Within one snapshot, the widget's HTML moves once: when it goes stale."""
    widget = _widget()
    fresh = _render(widget, snapshot, now=NEWEST + timedelta(minutes=1))
    assert _render(widget, snapshot, now=NEWEST + timedelta(minutes=29)) == fresh
    stale = _render(widget, snapshot, now=NEWEST + timedelta(minutes=31))
    assert stale != fresh
    assert _render(widget, snapshot, now=NEWEST + timedelta(hours=5)) == stale
