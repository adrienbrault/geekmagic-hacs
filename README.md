# GeekMagic Display for Home Assistant

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

**Turn a GeekMagic display into a small Home Assistant dashboard.**

<img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/hero.png" alt="GeekMagic Display running Home Assistant dashboard" width="260" align="left" hspace="12">

- **No flashing.** Keeps the stock firmware: Home Assistant renders each screen with [Blitz](https://github.com/DioxusLabs/blitz) and uploads it over Wi-Fi.
- **Works with** the SmallTV Ultra, SmallTV-PRO and Smart Weather Clock.
- **18 widgets, 19 layouts, 18 themes**, readable from across a desk.
- **A visual editor** in the sidebar, previewing the display's exact frame.
- **Views** made once, shared between displays and cycled automatically.
- **Automations**: brightness, sleep and the view are entities, and `geekmagic.notify` shows alerts and camera snapshots. Views can also be added to or removed from the rotation from an automation.
- **Install** from HACS as a custom repository.

<br clear="left">

## Contents

- [The panel](#the-panel)
- [Dashboard samples](#dashboard-samples)
- [Features](#features)
- [Installation](#installation)
- [Widgets](#widgets)
- [Layouts](#layouts)
- [Themes](#themes)
- [Configuration](#configuration)
- [Entities, services & automations](#entities-services--automations)
- [AI agents](#ai-agents)
- [Device compatibility](#device-compatibility)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [Background & Credits](#background--credits)

More detail lives in [`docs/`](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/README.md): [every widget at every size](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md), the [HTML widget](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/html-widget.md), [layouts](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/layouts.md), [entities & actions](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/automation.md), [AI agents](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/ai-agents.md), [device compatibility](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/devices/README.md) and [development](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/development.md).

## The panel

Build views and assign them to displays from a **GeekMagic** sidebar panel. The preview is the real render, and you click a cell on it to edit that widget. Each display also gets a device page with its entities. See [Using the GeekMagic panel](#using-the-geekmagic-panel).

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-main.png" alt="GeekMagic panel: a display with its live screen and rotation, and the views gallery" height="300">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-editor.png" alt="GeekMagic View Editor" height="300">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-widgets.png" alt="GeekMagic View Editor's widget picker: every widget type, previewed at the cell's size" height="240">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-layout-theme.png" alt="GeekMagic View Editor's Layout &amp; theme tab: layout tiles and the view rendered in every theme" height="240">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/device-info.png" alt="GeekMagic Device Info" height="240">
</p>

## Dashboard samples

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/01_system_monitor.png" alt="System Monitor" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/02_smart_home.png" alt="Smart Home" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/03_weather.png" alt="Weather" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/21_overview.png" alt="Overview: clock, weather, gauge, chart, camera and lock" width="200">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/05_media_player.png" alt="Media Player" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/06_energy_monitor.png" alt="Energy Monitor" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/07_fitness.png" alt="Fitness Tracker" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/08_clock_dashboard.png" alt="Clock Dashboard" width="200">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/09_network_monitor.png" alt="Network Monitor" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/10_thermostat.png" alt="Thermostat" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/11_batteries.png" alt="Batteries" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/12_security.png" alt="Security" width="200">
</p>

## Features

- **18 widget types**: entity, date/time, gauge (bar/ring/arc), progress, multi progress, multi entity, clock, weather, status, status list, climate, chart, candlestick, media player, camera (also shows `image.*` entities such as Frigate detections), image, text, and a free-form HTML widget
- **19 layouts**: fullscreen, grids, splits, columns/rows, hero variants and sidebars
- **18 themes**: complete design systems (type, shapes, chrome, effects), not just palettes; the default is watchOS-inspired
- **Visual configuration**: a GeekMagic sidebar panel with a live preview
- **Global views**: create views once, assign them to any number of devices, and cycle through them automatically
- **HTML widget**: design your own cells with HTML/CSS and Jinja, with forecasts, history, pictures and the built-in rings, sparklines and icons, optionally animated
- **Live labels**: every widget's label accepts a Home Assistant template
- **Notifications**: a `geekmagic.notify` action shows temporary alerts with text, icons, camera images, or any picture by URL/path
- **Automation-friendly**: brightness, sleep/wake, view selection and cycling are all entities
- **AI agents**: Assist (with an LLM) and MCP clients like Claude can build and edit views for you
- **Configurable refresh**: every 1-300 seconds

## Installation

### HACS (recommended)

1. Open HACS in Home Assistant
2. Click "Custom repositories"
3. Add this repository URL (type: Integration)
4. Install "GeekMagic Display"
5. Restart Home Assistant

### Manual

1. Copy `custom_components/geekmagic` to your Home Assistant's `custom_components` folder
2. Restart Home Assistant

## Widgets

Every widget adapts to the cell it lands in. Here is each one fullscreen, in a 2×2 grid and in a 3×3 grid; click a name for every size and its options.

| Widget | Fullscreen | 2×2 grid | 3×3 grid |
|--------|:-:|:-:|:-:|
| **[Entity](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#entity)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/entity_icon_1x1.png" alt="Entity 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/entity_icon_2x2.png" alt="Entity 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/entity_icon_3x3.png" alt="Entity 3x3"> |
| **[Date / Time](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#date--time)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/datetime_1x1.png" alt="Date / Time 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/datetime_2x2.png" alt="Date / Time 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/datetime_3x3.png" alt="Date / Time 3x3"> |
| **[Gauge (Bar)](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#gauge)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_bar_1x1.png" alt="Gauge (Bar) 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_bar_2x2.png" alt="Gauge (Bar) 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_bar_3x3.png" alt="Gauge (Bar) 3x3"> |
| **[Gauge (Ring)](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#gauge)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_ring_1x1.png" alt="Gauge (Ring) 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_ring_2x2.png" alt="Gauge (Ring) 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_ring_3x3.png" alt="Gauge (Ring) 3x3"> |
| **[Gauge (Arc)](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#gauge)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_arc_1x1.png" alt="Gauge (Arc) 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_arc_2x2.png" alt="Gauge (Arc) 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/gauge_arc_3x3.png" alt="Gauge (Arc) 3x3"> |
| **[Progress](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#progress)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/progress_1x1.png" alt="Progress 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/progress_2x2.png" alt="Progress 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/progress_3x3.png" alt="Progress 3x3"> |
| **[Multi Progress](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#multi-progress)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/multi_progress_1x1.png" alt="Multi Progress 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/multi_progress_2x2.png" alt="Multi Progress 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/multi_progress_3x3.png" alt="Multi Progress 3x3"> |
| **[Multi Entity](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#multi-entity)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/multi_entity_1x1.png" alt="Multi Entity 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/multi_entity_2x2.png" alt="Multi Entity 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/multi_entity_3x3.png" alt="Multi Entity 3x3"> |
| **[Clock](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#clock)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/clock_1x1.png" alt="Clock 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/clock_2x2.png" alt="Clock 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/clock_3x3.png" alt="Clock 3x3"> |
| **[Weather](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#weather)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/weather_1x1.png" alt="Weather 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/weather_2x2.png" alt="Weather 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/weather_3x3.png" alt="Weather 3x3"> |
| **[Rain Radar](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#rain-radar)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/radar_1x1.png" alt="Rain Radar 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/radar_2x2.png" alt="Rain Radar 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/radar_3x3.png" alt="Rain Radar 3x3"> |
| **[Status](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#status)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/status_1x1.png" alt="Status 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/status_2x2.png" alt="Status 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/status_3x3.png" alt="Status 3x3"> |
| **[Status List](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#status-list)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/status_list_1x1.png" alt="Status List 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/status_list_2x2.png" alt="Status List 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/status_list_3x3.png" alt="Status List 3x3"> |
| **[Climate](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#climate)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/climate_1x1.png" alt="Climate 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/climate_2x2.png" alt="Climate 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/climate_3x3.png" alt="Climate 3x3"> |
| **[Chart](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#chart)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/chart_1x1.png" alt="Chart 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/chart_2x2.png" alt="Chart 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/chart_3x3.png" alt="Chart 3x3"> |
| **[Candlestick](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#candlestick-chart)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/candlestick_1x1.png" alt="Candlestick 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/candlestick_2x2.png" alt="Candlestick 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/candlestick_3x3.png" alt="Candlestick 3x3"> |
| **[Media Player](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#media-player)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/media_1x1.png" alt="Media Player 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/media_2x2.png" alt="Media Player 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/media_3x3.png" alt="Media Player 3x3"> |
| **[Camera](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#camera)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/camera_1x1.png" alt="Camera 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/camera_2x2.png" alt="Camera 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/camera_3x3.png" alt="Camera 3x3"> |
| **[Image](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#image)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/image_1x1.png" alt="Image 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/image_2x2.png" alt="Image 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/image_3x3.png" alt="Image 3x3"> |
| **[Text](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#text)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/text_1x1.png" alt="Text 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/text_2x2.png" alt="Text 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/widgets/text_3x3.png" alt="Text 3x3"> |
| **[HTML](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/html-widget.md)** | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/html_widget_fluid_1x1.png" alt="HTML 1x1"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/html_widget_grid.png" alt="HTML 2x2"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/html_widget_fluid_3x3.png" alt="HTML 3x3"> |

The HTML widget takes any HTML/CSS and Jinja you write, animated with CSS if you like. Templates can read forecasts, history and camera pictures, and draw with the built-in widgets' rings, sparklines and icons. [23 example templates](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/html-widget.md#examples), each shown with its source:

<p align="center"><img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/html/anim_radar.gif" alt="Radar sweep" width="200"> <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/html/anim_vinyl.gif" alt="Now playing" width="200"> <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/html/anim_turbine.gif" alt="Wind turbine" width="200"> <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/html/anim_washer.gif" alt="Washing machine" width="200"></p>

Made one you like? Share it, and see what others made, in [Share your HTML widgets](https://github.com/adrienbrault/geekmagic-hacs/discussions/341).

Every widget's label also accepts a Home Assistant template ([details](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#templates-in-labels)).

### State icons

Entity widgets pick icons and wording from the entity's state: binary sensors by `device_class` (door open/closed, motion detected/clear, lock locked/unlocked…, from Home Assistant's own icon definitions), and lights, switches and fans by on/off ([details](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/widgets.md#binary-sensor-states-and-icons)).

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/16_binary_sensors.png" alt="Binary sensor states" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/17_binary_sensors_more.png" alt="More binary sensor states" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/18_domain_icons.png" alt="Domain state icons" width="200">
</p>

## Layouts

19 layouts split the screen into slots. A few of them:

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_fullscreen.png" alt="Fullscreen" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_grid_2x2.png" alt="Grid 2x2" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_grid_3x3.png" alt="Grid 3x3" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_hero.png" alt="Hero" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_hero_corner_tl.png" alt="Hero corner" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_sidebar_left.png" alt="Sidebar left" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_split_h_1_2.png" alt="Split 1:2" width="200">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_three_row.png" alt="Three rows" width="200">
</p>

See [all layouts](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/layouts.md) with their slot counts.

## Themes

The panel's **Typography** button sets a global font for all views. A theme can
inherit that choice, use its original font, or select its own font. The available
fonts are Nunito, DejaVu Sans, DejaVu Serif and DejaVu Sans Mono. The default
preserves each theme's original typography. Changes apply to the preview and
displays using the theme. Explicit font styles in HTML widgets still take
precedence.

Choose from **18 built-in themes** that go beyond colours: each applies a complete design system with its own typography (rounded Nunito on most themes), spacing, shapes, tinted gauge tracks, and visual effects.

The default `watchOS` theme is inspired by Apple's watchOS Human Interface Guidelines: true-black background, Apple system colors, opacity-based text hierarchy, tinted Activity-ring style gauges, and no card chrome, so widgets float on the background for maximum information density. `StandBy` is the same system on translucent cards, like iOS StandBy widgets; `Night` is a warm ember bedside mode and `Bedside` is a dimmer pure-red-only mode for 1% brightness in a dark room.

| watchOS | StandBy | Night | Classic |
|:-:|:-:|:-:|:-:|
| <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_watchos.png" alt="watchOS"><br>**Default**, Apple watchOS HIG-inspired | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_standby.png" alt="StandBy"><br>Translucent cards, like iOS StandBy | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_night.png" alt="Night"><br>Red-on-black bedside mode | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_classic.png" alt="Classic"><br>Subtle card chrome, system colors |
| **Minimal** | **Neon** | **Retro** | **Soft** |
| <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_minimal.png" alt="Minimal"><br>Sharp, monochrome | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_neon.png" alt="Neon"><br>Cyberpunk with glow | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_retro.png" alt="Retro"><br>Terminal scanlines | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_soft.png" alt="Soft"><br>Cozy, very rounded |
| **Ocean** | **Sunset** | **Forest** | **Light** |
| <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_ocean.png" alt="Ocean"><br>Deep blue, nautical | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_sunset.png" alt="Sunset"><br>Warm coral/orange | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_forest.png" alt="Forest"><br>Natural earth tones | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_light.png" alt="Light"><br>Clean white background |
| **Candy** | **Blueprint** | **Ink** | **Aurora** |
| <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_candy.png" alt="Candy"><br>Playful pastels | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_blueprint.png" alt="Blueprint"><br>Engineering drawing on drafting-grid paper | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_ink.png" alt="Ink"><br>Warm newsprint with one pot of red ink | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_aurora.png" alt="Aurora"><br>Luminous mesh-gradient poster, frosted glass |
| **Brutal** | **Bedside** | | |
| <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_brutal.png" alt="Brutal"><br>Neo-brutalism: hard borders, harder shadows | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/layouts/layout_theme_bedside.png" alt="Bedside"><br>Dim pure-red LED clock on true black | | |

### StandBy and Night

The dashboards above in the **StandBy** theme (widgets on translucent cards) and the **Night** theme (a single red ramp for the bedside, overriding every widget colour):

| StandBy | | | |
|:-:|:-:|:-:|:-:|
| <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/19_standby_smart_home.png" alt="StandBy: Smart Home"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/19_standby_energy.png" alt="StandBy: Energy"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/19_standby_clock.png" alt="StandBy: Clock"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/19_standby_thermostat.png" alt="StandBy: Thermostat"> |
| **Night** | | | |
| <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/20_night_clock.png" alt="Night: Clock"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/20_night_weather.png" alt="Night: Weather"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/20_night_thermostat.png" alt="Night: Thermostat"> | <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/samples/20_night_batteries.png" alt="Night: Batteries"> |

## Configuration

### Adding a device

1. Go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for "GeekMagic"
4. Enter your device's IP address

### Changing a device's address

If DHCP moves your device to a new IP, use **Reconfigure** on the integration entry (the three-dot menu next to the device) and enter the new address. The entry keeps its views, options and entity IDs, so automations referencing the device keep working.

### Using the GeekMagic panel

After installation, a **GeekMagic** item appears in your sidebar.

#### Displays and views

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-main.png" alt="GeekMagic panel: a display with its live screen and rotation, and the views gallery" width="700">
</p>

- **Each display** shows its live screen, what it is showing now, previous/next, brightness, and **Rotate views** with its interval (the same controls as its entities, see [Entities, services & automations](#entities-services--automations))
- **Its rotation** is the strip of views below: tap a view to show it now; reorder by dragging or with each view's menu; **+ Add** puts more views in the rotation. The view on screen is ringed
- Every preview (the screens, the rotation, the gallery) re-renders once a minute while the page is open, so clocks and readings stay current
- **Views** below are every view you have, with which display shows them. Click one to edit it; its menu duplicates or deletes it. **+ Add view** creates one
- Picking one of the device's built-in modes (Clock, Weather...) with its **Display** select while rotation is on shows it for one interval, then the rotation resumes. Turn rotation off to stay on a built-in mode

#### View editor

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-editor.png" alt="GeekMagic View Editor" width="700">
</p>

- **The preview is the editor**: it is the real render, and you click a cell on it to edit that widget (arrow keys move between cells, dragging one cell onto another swaps them)
- **Animated views play on their own**: a view with [animated widgets](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/html-widget.md#animated-widgets-opt-in) shows its still, then the GIF an unrotated display is sent; after an edit the still updates at once and the animation follows a second later (a recently rendered version plays instantly), and a playing GIF re-renders each minute so a clock in it stays current
- **Problems are marked on the cell**: text the cell cuts off, a template error, an entity that doesn't exist, a gauge on something that isn't a number, a widget that failed to draw... A cell with one gets a marker on the preview, and its tab lists what's wrong (hovering the cell shows the list too). These are the checks [AI agents](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/ai-agents.md) get with every render
- **Widgets** are picked from a grouped list, each previewed as it renders in a cell the size of the one you're filling; only the options that apply to your choices are shown
- **Layout & theme**: 19 layouts drawn as tiles, and 18 themes shown as your own view in each theme
- **Per-display overrides**: when a view is shared across multiple displays, pick a display above the preview to override any slot's entity or label for that display only (and preview `display.area_name` / `display.name` templates live) — no need to duplicate the view per room
- **Save** keeps you in the editor; leaving with unsaved changes asks first

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-per-display-overrides.gif" alt="Customizing a shared view per display in the View Editor" width="700">
</p>

Per-display overrides: switch to a display above the preview, override a slot's entity or label for that display only, and keep the shared view untouched for every other room.

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-widgets.png" alt="GeekMagic View Editor's widget picker: every widget type, previewed at the cell's size" width="600">
</p>

The widget picker: every widget type, grouped, each previewed as it renders in a cell the size of the one you're filling.

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/panel-layout-theme.png" alt="GeekMagic View Editor's Layout &amp; theme tab: layout tiles and the view rendered in every theme" width="700">
</p>

The **Layout & theme** tab: pick a layout from its tiles, and a theme by how your own view looks in it.

#### Device info page

Each device exposes entities for brightness, refresh interval, the displayed view, and status (see [Entities, services & automations](#entities-services--automations)):

<p align="center">
  <img src="https://raw.githubusercontent.com/adrienbrault/geekmagic-hacs/main/docs/device-info.png" alt="GeekMagic Device Info" width="700">
</p>

## Entities, services & automations

Each device gets entities to control it from automations: a **Display** select (which view or built-in screen is shown), **Brightness**, an **Active** switch to sleep/wake the screen, **View Cycling** with its interval, **Animations**, refresh interval, image quality, rotation, and buttons to refresh or step through views. `geekmagic.add_view_to_rotation` / `geekmagic.remove_view_from_rotation` change a display's views, `geekmagic.show_view` shows one, for a while if you like, and `geekmagic.set_view_cycling` takes views in and out of View Cycling. A `geekmagic.notify` action shows temporary alerts, with a camera snapshot or any picture by URL/path:

```yaml
action: geekmagic.notify
data:
  device_id: "abc123"
  message: "Someone at the door"
  image: camera.front_door
  duration: 30
```

See [Entities, services & automations](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/automation.md) for the full entity list, how the integration limits flash writes, showing and skipping views, every notify option, and a presence-based sleep/wake automation.

## AI agents

Ask an AI agent to build a view for you: "make a view with the living room temperature as a ring and the time below it, and put it on the desk display". MCP clients such as Claude, ChatGPT or Claude Code (through Home Assistant's MCP Server integration), and Assist with an LLM conversation agent, get tools to read the widget catalog, find entities, create and edit views, assign them to displays, and render them to check the result.

They need Home Assistant 2026.11 or later and are part of its **Home Assistant** AI API, so they are for administrators only; the MCP Server's read-only mode keeps just the ones that change nothing. See [AI agents](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/ai-agents.md) for the setup and every tool.

Tried one? Tell us how it went with your client and model, good or bad, in [AI agents building your views (MCP): how did it go?](https://github.com/adrienbrault/geekmagic-hacs/discussions/342).

## Device compatibility

| Device / firmware | Support |
| --- | --- |
| SmallTV Ultra, stock firmware | Full |
| SmallTV-PRO, stock firmware | Full, with a managed picture album (select the Picture app on the device once after setup) |
| Ultra with SD_PRO community-style firmware | Through the Photo slideshow |
| Smart Weather Clock, legacy web-form firmware | Through Photo mode, slot 1 |

Other GeekMagic devices may work if they expose one of those APIs. See [Device compatibility](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/devices/README.md) for how each profile is detected, per-device reports, open-source firmware, and how to capture a report for a device that doesn't work yet.

## Troubleshooting

**The display shows "Rendering engine disabled"** and Settings > Repairs has a "GeekMagic rendering engine disabled" issue. Before loading its rendering engine (blitz-py, native code) into Home Assistant, the integration renders a test frame with it in a separate process. That test crashed on your system, so the engine was not loaded: the same crash inside Home Assistant would have taken it down. Home Assistant and your devices' entities keep working; only the dashboards are replaced by that screen. The test runs again at every restart and the issue clears itself once it passes.

Please [open an issue](https://github.com/adrienbrault/geekmagic-hacs/issues) with the error logged by `custom_components.geekmagic.engine_probe` (Settings > System > Logs, show raw logs): it names the signal, the blitz-py and Python versions, the platform, and the test's last output. If Home Assistant runs in a virtual machine, include the CPU model the VM is configured with.

**The display shows "blitz-py >= 0.4.2 required"**: the rendering engine is not installed. Home Assistant installs it from the integration's requirements; restart Home Assistant and check its logs for a failed `blitz-py` install.

## Development

```bash
uv sync                    # install dependencies
uv run pytest              # run tests
scripts/dev-ha             # throwaway Home Assistant with a fake device and demo views (Docker)
```

See [Development](https://github.com/adrienbrault/geekmagic-hacs/blob/main/docs/development.md) for the local Home Assistant, regenerating samples and screenshots, and testing against a real device.

## Background & Credits

I have a **GeekMagic Ultra** with ESP8266, which has [limited possibilities for flashing with ESPHome](https://community.home-assistant.io/t/installing-esphome-on-geekmagic-smart-weather-clock-smalltv-pro/618029). Instead of fighting the hardware, this integration takes a different approach: render everything server-side and push images to the device.

Special thanks to:
- The [Home Assistant Community thread](https://community.home-assistant.io/t/installing-esphome-on-geekmagic-smart-weather-clock-smalltv-pro/618029) for documenting GeekMagic device capabilities
- **[Aydar (@aydarik)](https://community.home-assistant.io/t/installing-esphome-on-geekmagic-smart-weather-clock-smalltv-pro/618029/214)** for sharing the [bash script](https://gist.github.com/aydarik/e81edaf63041a85fb0325a1c8c2e4bac) that demonstrated how to push images to these devices - the core inspiration for this integration

## License

MIT
