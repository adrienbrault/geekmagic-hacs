"""Constants for GeekMagic integration."""

DOMAIN = "geekmagic"

# Device models
MODEL_ULTRA = "ultra"
MODEL_PRO = "pro"
MODEL_SD_PRO = "sd_pro"
MODEL_WEATHER_CLOCK_LEGACY = "weather_clock_legacy"
MODEL_UNKNOWN = "unknown"

# Display dimensions
DISPLAY_WIDTH = 240
DISPLAY_HEIGHT = 240

# Supersampling factor for the composite canvas: Blitz renders each
# pass at this device-pixel ratio and the final image is downscaled
# once with Lanczos for crisp edges.
SUPERSAMPLE_SCALE = 2

# Animated widgets (opt-in via the Animations switch entity): widgets
# that declare CSS animations are rendered at several timestamps
# (render_layers with a per-frame clock) and the display receives an
# animated GIF
# instead of a JPEG. Loop length and rate are fixed — 1.6s at 10fps
# (16 frames) keeps the GIF small enough for the device to store and
# decode smoothly.
CONF_ENABLE_ANIMATIONS = "enable_animations"
DEFAULT_ENABLE_ANIMATIONS = False
ANIMATION_SECONDS = 1.6
ANIMATION_FPS = 10

# Default settings
DEFAULT_REFRESH_INTERVAL = 10  # seconds

# Weather forecasts are fetched with the weather.get_forecasts action, which
# HA records in its action history (2026.11+). A daily forecast barely moves
# within the hour, so the coordinator caches it instead of calling the action
# on every render tick (issue #224). A failed fetch is retried sooner so a
# weather integration that is still starting up recovers quickly.
WEATHER_FORECAST_TTL = 30 * 60  # seconds
WEATHER_FORECAST_RETRY = 60  # seconds after a failed fetch

# Image widget sources (URLs and local files) are fetched once and cached:
# a static picture must not be re-downloaded on every render tick. Each
# widget picks its refresh interval (default below); a failed fetch keeps
# the last good picture and is retried after IMAGE_SOURCE_RETRY.
IMAGE_SOURCE_DEFAULT_REFRESH = "1 hour"
IMAGE_SOURCE_REFRESH_SECONDS = {
    "1 min": 60,
    "5 min": 5 * 60,
    "15 min": 15 * 60,
    "1 hour": 60 * 60,
    "6 hours": 6 * 60 * 60,
    "24 hours": 24 * 60 * 60,
}
IMAGE_SOURCE_RETRY = 60  # seconds after a failed fetch
DEFAULT_JPEG_QUALITY = 92  # High quality for crisp display

# Backoff settings for offline device handling
# When device is unreachable, increase update interval exponentially
# to reduce log spam and resource usage
MAX_BACKOFF_MULTIPLIER = 16  # Max 160s (~2.7 min) between retries (10s * 2^4)
BACKOFF_LOG_INTERVAL = 30  # Log summary every 30 failures (~5 min at max backoff)
# After a reboot the integration asked for, the device is expected to be
# unreachable for a while (ESP restart + Wi-Fi reconnect). Failures inside
# this window are logged at debug and do not back off; past it, a device
# that has not come back is handled as offline like any other.
REBOOT_GRACE_SECONDS = 120
DEFAULT_DISPLAY_ROTATION = 0  # No rotation
MAX_IMAGE_SIZE = 400 * 1024  # 400KB max size for device uploads
# A frame byte-identical to the last successful push is not re-uploaded
# (each upload is a flash write, issue #96), but it is still re-pushed at
# least this often: the device may have rebooted, lost the image, or been
# switched to another mode on its own web UI.
FORCED_REPUSH_INTERVAL = 300  # seconds

# Config keys
CONF_HOST = "host"
CONF_NAME = "name"
CONF_REFRESH_INTERVAL = "refresh_interval"
CONF_JPEG_QUALITY = "jpeg_quality"
CONF_DISPLAY_ROTATION = "display_rotation"
CONF_LAYOUT = "layout"
CONF_CUSTOM_SLOTS = "custom_slots"
CONF_WIDGETS = "widgets"
CONF_MANAGE_PRO_ALBUM = "manage_pro_album"
CONF_PROFILE_ID = "profile_id"
CONF_MODEL_NAME = "model_name"
CONF_FIRMWARE_VERSION = "firmware_version"

# Multi-screen config keys
CONF_SCREENS = "screens"
CONF_SCREEN_NAME = "screen_name"
CONF_SCREEN_CYCLE_INTERVAL = "screen_cycle_interval"
CONF_CURRENT_SCREEN = "current_screen"
CONF_SCREEN_THEME = "theme"
DEFAULT_SCREEN_CYCLE_INTERVAL = 0  # 0 = manual only, >0 = seconds between screens
# Assigned views View Cycling steps over (ids, in assigned order). They stay
# on the display: the Display select, the panel and geekmagic.show_view can
# still show them (issue #160).
CONF_SKIPPED_VIEWS = "skipped_views"
# Per-display slot overrides for assigned views:
# {view_id: {"0": {"entity_id": "sensor.bedroom_temp", "label": "Bedroom"}}}.
# Lets one shared view adapt its entities/labels on each display (issue #345).
CONF_VIEW_OVERRIDES = "view_overrides"

# Theme types
THEME_WATCHOS = "watchos"
THEME_STANDBY = "standby"
THEME_NIGHT = "night"
THEME_BEDSIDE = "bedside"
THEME_CLASSIC = "classic"
THEME_MINIMAL = "minimal"
THEME_NEON = "neon"
THEME_RETRO = "retro"
THEME_SOFT = "soft"
THEME_LIGHT = "light"
THEME_OCEAN = "ocean"
THEME_SUNSET = "sunset"
THEME_FOREST = "forest"
THEME_CANDY = "candy"
THEME_BLUEPRINT = "blueprint"
THEME_INK = "ink"
THEME_AURORA = "aurora"
THEME_BRUTAL = "brutal"

# Theme display names for UI
# watchOS is listed first so it appears at the top of the dropdown — it's
# the new default theme (Apple watchOS HIG-inspired).
THEME_OPTIONS = {
    THEME_WATCHOS: "watchOS",
    THEME_STANDBY: "StandBy",
    THEME_NIGHT: "Night",
    THEME_BEDSIDE: "Bedside",
    THEME_CLASSIC: "Classic",
    THEME_MINIMAL: "Minimal",
    THEME_NEON: "Neon",
    THEME_RETRO: "Retro",
    THEME_SOFT: "Soft",
    THEME_LIGHT: "Light",
    THEME_OCEAN: "Ocean",
    THEME_SUNSET: "Sunset",
    THEME_FOREST: "Forest",
    THEME_CANDY: "Candy",
    THEME_BLUEPRINT: "Blueprint",
    THEME_INK: "Ink",
    THEME_AURORA: "Aurora",
    THEME_BRUTAL: "Brutal",
}

# Layout types
LAYOUT_GRID_2X2 = "grid_2x2"
LAYOUT_GRID_2X3 = "grid_2x3"
LAYOUT_GRID_3X2 = "grid_3x2"
LAYOUT_GRID_3X3 = "grid_3x3"
LAYOUT_HERO = "hero"
LAYOUT_SPLIT_H = "split_horizontal"  # Side by side (left/right)
LAYOUT_SPLIT_V = "split_vertical"  # Stacked (top/bottom)
LAYOUT_THREE_COLUMN = "three_column"
LAYOUT_THREE_ROW = "three_row"
LAYOUT_SPLIT_H_1_2 = "split_h_1_2"  # Narrow left (1/3), wide right (2/3)
LAYOUT_SPLIT_H_2_1 = "split_h_2_1"  # Wide left (2/3), narrow right (1/3)
LAYOUT_SIDEBAR_LEFT = "sidebar_left"  # Wide left + 3 right rows
LAYOUT_SIDEBAR_RIGHT = "sidebar_right"  # 3 left rows + wide right
LAYOUT_HERO_TL = "hero_corner_tl"  # 2x2 hero top-left
LAYOUT_HERO_TR = "hero_corner_tr"  # 2x2 hero top-right
LAYOUT_HERO_BL = "hero_corner_bl"  # 2x2 hero bottom-left
LAYOUT_HERO_BR = "hero_corner_br"  # 2x2 hero bottom-right
LAYOUT_HERO_SIMPLE = "hero_simple"  # 1 large hero + 1 footer
LAYOUT_FULLSCREEN = "fullscreen"  # Single widget, full display, no padding
LAYOUT_CUSTOM = "custom"  # User-defined split/merge grid layout

# Widget types
WIDGET_CAMERA = "camera"
WIDGET_CLOCK = "clock"
WIDGET_ENTITY = "entity"
WIDGET_MEDIA = "media"
WIDGET_CHART = "chart"
WIDGET_TEXT = "text"
WIDGET_GAUGE = "gauge"
WIDGET_PROGRESS = "progress"
WIDGET_MULTI_PROGRESS = "multi_progress"
WIDGET_MULTI_ENTITY = "multi_entity"
WIDGET_STATUS = "status"
WIDGET_STATUS_LIST = "status_list"
WIDGET_WEATHER = "weather"

# Layout slot counts
LAYOUT_SLOT_COUNTS = {
    LAYOUT_GRID_2X2: 4,
    LAYOUT_GRID_2X3: 6,
    LAYOUT_GRID_3X2: 6,
    LAYOUT_GRID_3X3: 9,
    LAYOUT_HERO: 4,
    LAYOUT_SPLIT_H: 2,
    LAYOUT_SPLIT_V: 2,
    LAYOUT_THREE_COLUMN: 3,
    LAYOUT_THREE_ROW: 3,
    LAYOUT_SPLIT_H_1_2: 2,
    LAYOUT_SPLIT_H_2_1: 2,
    LAYOUT_SIDEBAR_LEFT: 4,
    LAYOUT_SIDEBAR_RIGHT: 4,
    LAYOUT_HERO_TL: 6,
    LAYOUT_HERO_TR: 6,
    LAYOUT_HERO_BL: 6,
    LAYOUT_HERO_BR: 6,
    LAYOUT_HERO_SIMPLE: 2,
    LAYOUT_FULLSCREEN: 1,
}

# Layout display names for the panel. Every layout needs one
# (tests/test_panel_metadata.py); \u00d7 is the multiplication sign.
LAYOUT_NAMES = {
    LAYOUT_GRID_2X2: "Grid 2\u00d72",
    LAYOUT_GRID_2X3: "Grid 2\u00d73",
    LAYOUT_GRID_3X2: "Grid 3\u00d72",
    LAYOUT_GRID_3X3: "Grid 3\u00d73",
    LAYOUT_HERO: "Hero",
    LAYOUT_SPLIT_H: "Split",
    LAYOUT_SPLIT_V: "Stacked",
    LAYOUT_THREE_COLUMN: "Three columns",
    LAYOUT_THREE_ROW: "Three rows",
    LAYOUT_SPLIT_H_1_2: "Split ⅓ + ⅔",
    LAYOUT_SPLIT_H_2_1: "Split ⅔ + ⅓",
    LAYOUT_SIDEBAR_LEFT: "Sidebar left",
    LAYOUT_SIDEBAR_RIGHT: "Sidebar right",
    LAYOUT_HERO_TL: "Hero top-left",
    LAYOUT_HERO_TR: "Hero top-right",
    LAYOUT_HERO_BL: "Hero bottom-left",
    LAYOUT_HERO_BR: "Hero bottom-right",
    LAYOUT_HERO_SIMPLE: "Hero + footer",
    LAYOUT_FULLSCREEN: "Fullscreen",
    LAYOUT_CUSTOM: "Custom",
}

# Widget type display names for UI
WIDGET_TYPE_NAMES = {
    WIDGET_CAMERA: "Camera",
    WIDGET_CLOCK: "Clock",
    WIDGET_ENTITY: "Entity",
    WIDGET_MEDIA: "Media Player",
    WIDGET_CHART: "Chart",
    WIDGET_TEXT: "Text",
    WIDGET_GAUGE: "Gauge",
    WIDGET_PROGRESS: "Progress",
    WIDGET_MULTI_PROGRESS: "Multi Progress",
    WIDGET_MULTI_ENTITY: "Multi Entity",
    WIDGET_STATUS: "Status",
    WIDGET_STATUS_LIST: "Status List",
    WIDGET_WEATHER: "Weather",
}

# Colors (RGB tuples) - from the Bold and Dark2 palettes
# These are colorblind-friendly and professionally curated

# Base colors
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK = (0, 0, 0)
COLOR_GRAY = (150, 150, 150)  # Increased from 100 for WCAG AA contrast (4.7x vs 3.5x)
COLOR_DARK_GRAY = (50, 50, 50)  # Increased from 40 for better visibility
COLOR_PANEL = (18, 18, 18)

# Primary UI colors from Bold_6 palette (vibrant, distinguishable)
# Bold_6: Purple, Teal, Blue, Yellow, Pink, Green
COLOR_PURPLE = (127, 60, 141)
COLOR_TEAL = (17, 165, 121)
COLOR_BLUE = (57, 105, 172)
COLOR_YELLOW = (242, 183, 1)
COLOR_PINK = (231, 63, 116)
COLOR_GREEN = (128, 186, 90)

# Accent colors from Dark2_8 palette (colorblind-friendly)
COLOR_CYAN = (27, 158, 119)  # Teal variant
COLOR_ORANGE = (217, 95, 2)
COLOR_LIME = (102, 166, 30)
COLOR_GOLD = (230, 171, 2)
COLOR_RED = (231, 76, 60)  # Custom red for alerts/errors

# Standard placeholder strings for missing data
PLACEHOLDER_VALUE = "--"
PLACEHOLDER_NAME = "Unknown"

# Raw Home Assistant states that are the ABSENCE of a value, not a value.
# ``unavailable``/``unknown`` are HA's own "no reading" states, ``none`` is
# what a few integrations publish, and ``""`` is an entity mid-setup.
# Every widget that turns a state into a headline maps these to
# PLACEHOLDER_VALUE: absence reads as absence, never as the literal word
# (or, worse, as a confident zero).
ABSENT_STATES = frozenset({"unavailable", "unknown", "none", ""})

# The embedded Noto faces for the scripts Nunito and DejaVu Sans lack
# (scripts/subset_fonts.py). Every stack names them right after its own
# face: the engine only falls back to fonts a stack names, then to the
# host's, and Home Assistant OS has none for these scripts, so they drew
# as missing-glyph boxes (issue #320). Order matters twice: Han shared by
# Japanese and Chinese comes from the first face that has it, and they
# go before DejaVu Sans, whose partial Arabic would split Urdu words
# across two fonts. HTML widgets get the list as var(--script-fonts).
SCRIPT_FAMILIES = (
    '"Noto Sans JP", "Noto Sans SC", "Noto Sans TC", "Noto Sans KR", '
    '"Noto Sans Thai", "Noto Sans Arabic", "Noto Sans Devanagari"'
)
