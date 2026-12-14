# Widgets

Every widget is configured in the GeekMagic panel (**View Editor → Widgets**): pick a type, an entity, and the options listed below. Each one adapts to the cell it lands in, so the same widget is shown here at every size, from fullscreen (`1x1`) to a 3×3 grid cell.

Sizes read *rows × columns*: `1x2` is two cells side by side, `2x1` two stacked, `2x3` two rows of three.

**Contents:** [Entity](#entity) · [Date / Time](#date--time) · [Gauge](#gauge) · [Progress](#progress) · [Multi Progress](#multi-progress) · [Multi Entity](#multi-entity) · [Clock](#clock) · [Weather](#weather) · [Status](#status) · [Status List](#status-list) · [Climate](#climate) · [Chart](#chart) · [Candlestick Chart](#candlestick-chart) · [Media Player](#media-player) · [Camera](#camera) · [Image](#image) · [Text](#text) · [Attribute List](#attribute-list) · [HTML](#html) · [Templates in labels](#templates-in-labels)

## Entity

`entity` — any Home Assistant entity's state, with its icon, name and unit. Use **Entity Attribute** to show an attribute instead of the state.

Options: Layout (`stacked` / `inline`), Show Name / Unit / Icon, Icon Override, On Icon / Off Icon ([details](#different-icons-for-on-and-off)), Decimal Places, Entity Attribute, Color Thresholds.

With an **Icon Override**:

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/entity_icon_1x1.png" alt="Entity widget 1x1"> | <img src="../samples/widgets/entity_icon_1x2.png" alt="Entity widget 1x2"> | <img src="../samples/widgets/entity_icon_2x1.png" alt="Entity widget 2x1"> | <img src="../samples/widgets/entity_icon_2x2.png" alt="Entity widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/entity_icon_2x3.png" alt="Entity widget 2x3"> | <img src="../samples/widgets/entity_icon_3x2.png" alt="Entity widget 3x2"> | <img src="../samples/widgets/entity_icon_3x3.png" alt="Entity widget 3x3"> | |

With the entity's own icon (no override):

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/entity_plain_1x1.png" alt="Entity widget, entity icon 1x1"> | <img src="../samples/widgets/entity_plain_1x2.png" alt="Entity widget, entity icon 1x2"> | <img src="../samples/widgets/entity_plain_2x1.png" alt="Entity widget, entity icon 2x1"> | <img src="../samples/widgets/entity_plain_2x2.png" alt="Entity widget, entity icon 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/entity_plain_2x3.png" alt="Entity widget, entity icon 2x3"> | <img src="../samples/widgets/entity_plain_3x2.png" alt="Entity widget, entity icon 3x2"> | <img src="../samples/widgets/entity_plain_3x3.png" alt="Entity widget, entity icon 3x3"> | |

### Binary sensor states and icons

Binary sensors show human-readable states and state-specific icons based on their `device_class`. Icons come from Home Assistant's own icon definitions.

<p align="center">
  <img src="../samples/16_binary_sensors.png" alt="Binary sensor states" width="200">
  <img src="../samples/17_binary_sensors_more.png" alt="More binary sensor states" width="200">
</p>

### Domain state icons

Lights, switches, fans, locks, covers, media players and similar entities switch icons with their state, and so do alarm panels (`disarmed` → shield-off, `armed_away` → shield-lock, `triggered` → bell-ring), valves (`open`/`closed`), updates (`package-up` while one is available), presence (`account-arrow-right` when away), weather conditions, calendars, remotes and cameras. Icons come from Home Assistant's own icon definitions; an icon override set on the entity still wins.

The Entity widget derives those same glyphs, so `light.bedroom` off, an unlocked lock or a disarmed alarm each carry their own icon without configuring one.

<p align="center">
  <img src="../samples/18_domain_icons.png" alt="Domain state icons" width="200">
</p>

## Date / Time

`datetime` — a specialisation of Entity for sensors whose value is a timestamp (e.g. `2026-07-09T14:33:01+00:00`), which doesn't fit a 240×240 cell as a raw ISO string. Same icon/name/caption behaviour as Entity.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/datetime_1x1.png" alt="Date/Time widget 1x1"> | <img src="../samples/widgets/datetime_1x2.png" alt="Date/Time widget 1x2"> | <img src="../samples/widgets/datetime_2x1.png" alt="Date/Time widget 2x1"> | <img src="../samples/widgets/datetime_2x2.png" alt="Date/Time widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/datetime_2x3.png" alt="Date/Time widget 2x3"> | <img src="../samples/widgets/datetime_3x2.png" alt="Date/Time widget 3x2"> | <img src="../samples/widgets/datetime_3x3.png" alt="Date/Time widget 3x3"> | |

The **Format** option (`timestamp_format`) reformats any value that parses as an ISO-8601 timestamp:

| Value | Renders as | Example |
|-------|------------|---------|
| `relative` | Relative to now (default) | `in 1 hour`, `2 hours ago`, `now` |
| `time` | Local time | `14:33` |
| `date` | Local date | `Jul 09` |
| `datetime` | Local date + time | `Jul 09 14:33` |
| `custom` | Your `strftime` pattern | see below |
| `default` | Unchanged (raw value) | `2026-07-09T14:33:01+00:00` |

For `custom`, set **Custom Format** (`timestamp_custom_format`) to any [`strftime`](https://docs.python.org/3/library/datetime.html#strftime-and-strptime-format-codes) pattern such as `%H:%M` (default) or `%a %H:%M`. Aware timestamps are converted to Home Assistant's local timezone (or the widget's **Timezone**) before formatting; non-timestamp values pass through unchanged, and relative values refresh on the display's update interval. Works with **Entity Attribute** too, so a sensor's timestamp attribute can be formatted the same way.

## Gauge

`gauge` — a numeric value against a min/max range, in three styles. Value and fill share the gauge's tint, like Apple's Activity rings.

Options: Style (`bar` / `ring` / `arc`), Bar Orientation, Minimum, Maximum, Unit Override, Decimal Places, Show Name / Value / Unit, Icon, Entity Attribute, Color Thresholds.

Bar:

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/gauge_bar_1x1.png" alt="Bar gauge 1x1"> | <img src="../samples/widgets/gauge_bar_1x2.png" alt="Bar gauge 1x2"> | <img src="../samples/widgets/gauge_bar_2x1.png" alt="Bar gauge 2x1"> | <img src="../samples/widgets/gauge_bar_2x2.png" alt="Bar gauge 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/gauge_bar_2x3.png" alt="Bar gauge 2x3"> | <img src="../samples/widgets/gauge_bar_3x2.png" alt="Bar gauge 3x2"> | <img src="../samples/widgets/gauge_bar_3x3.png" alt="Bar gauge 3x3"> | |

Ring:

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/gauge_ring_1x1.png" alt="Ring gauge 1x1"> | <img src="../samples/widgets/gauge_ring_1x2.png" alt="Ring gauge 1x2"> | <img src="../samples/widgets/gauge_ring_2x1.png" alt="Ring gauge 2x1"> | <img src="../samples/widgets/gauge_ring_2x2.png" alt="Ring gauge 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/gauge_ring_2x3.png" alt="Ring gauge 2x3"> | <img src="../samples/widgets/gauge_ring_3x2.png" alt="Ring gauge 3x2"> | <img src="../samples/widgets/gauge_ring_3x3.png" alt="Ring gauge 3x3"> | |

Arc:

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/gauge_arc_1x1.png" alt="Arc gauge 1x1"> | <img src="../samples/widgets/gauge_arc_1x2.png" alt="Arc gauge 1x2"> | <img src="../samples/widgets/gauge_arc_2x1.png" alt="Arc gauge 2x1"> | <img src="../samples/widgets/gauge_arc_2x2.png" alt="Arc gauge 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/gauge_arc_2x3.png" alt="Arc gauge 2x3"> | <img src="../samples/widgets/gauge_arc_3x2.png" alt="Arc gauge 3x2"> | <img src="../samples/widgets/gauge_arc_3x3.png" alt="Arc gauge 3x3"> | |

## Progress

`progress` — progress toward a goal (steps, calories, water…).

Options: Target Value, Unit, Show Name, Show Target, Icon, Bar Height.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/progress_1x1.png" alt="Progress widget 1x1"> | <img src="../samples/widgets/progress_1x2.png" alt="Progress widget 1x2"> | <img src="../samples/widgets/progress_2x1.png" alt="Progress widget 2x1"> | <img src="../samples/widgets/progress_2x2.png" alt="Progress widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/progress_2x3.png" alt="Progress widget 2x3"> | <img src="../samples/widgets/progress_3x2.png" alt="Progress widget 3x2"> | <img src="../samples/widgets/progress_3x3.png" alt="Progress widget 3x3"> | |

## Multi Progress

`multi_progress` — several goals stacked in one cell, each with its own entity, label, target, colour and icon.

Options: Title, Progress Items.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/multi_progress_1x1.png" alt="Multi Progress widget 1x1"> | <img src="../samples/widgets/multi_progress_1x2.png" alt="Multi Progress widget 1x2"> | <img src="../samples/widgets/multi_progress_2x1.png" alt="Multi Progress widget 2x1"> | <img src="../samples/widgets/multi_progress_2x2.png" alt="Multi Progress widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/multi_progress_2x3.png" alt="Multi Progress widget 2x3"> | <img src="../samples/widgets/multi_progress_3x2.png" alt="Multi Progress widget 3x2"> | <img src="../samples/widgets/multi_progress_3x3.png" alt="Multi Progress widget 3x3"> | |

## Multi Entity

`multi_entity` — several entities' values as a titled list: icon, name and value with its unit per row. Multi Progress without the bars.

Options: Show Title, Title, Entities (entity, label and icon per row), Show Name, Show Icon, Show Unit, Decimal Places. A cell too narrow for a readable name drops the names on its own. A text reading too long for its row ends in "…" instead of shrinking the other rows or dropping their names; a long number shrinks on its own, then drops its unit, before it loses a digit.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/multi_entity_1x1.png" alt="Multi Entity widget 1x1"> | <img src="../samples/widgets/multi_entity_1x2.png" alt="Multi Entity widget 1x2"> | <img src="../samples/widgets/multi_entity_2x1.png" alt="Multi Entity widget 2x1"> | <img src="../samples/widgets/multi_entity_2x2.png" alt="Multi Entity widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/multi_entity_2x3.png" alt="Multi Entity widget 2x3"> | <img src="../samples/widgets/multi_entity_3x2.png" alt="Multi Entity widget 3x2"> | <img src="../samples/widgets/multi_entity_3x3.png" alt="Multi Entity widget 3x3"> | |

## Clock

`clock` — the current time, optionally with the date and seconds, in any timezone.

Options: Show Date, Show Seconds, Time Format (`24h` / `12h`), Timezone.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/clock_1x1.png" alt="Clock widget 1x1"> | <img src="../samples/widgets/clock_1x2.png" alt="Clock widget 1x2"> | <img src="../samples/widgets/clock_2x1.png" alt="Clock widget 2x1"> | <img src="../samples/widgets/clock_2x2.png" alt="Clock widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/clock_2x3.png" alt="Clock widget 2x3"> | <img src="../samples/widgets/clock_3x2.png" alt="Clock widget 3x2"> | <img src="../samples/widgets/clock_3x3.png" alt="Clock widget 3x3"> | |

## Weather

`weather` — current conditions from a `weather.*` entity with an optional daily forecast.

Options: Show Forecast, Forecast Days, Forecast Starts Tomorrow, Show Humidity, Show High/Low.

Show High/Low puts today's high and low under the temperature whenever no forecast strip is showing. They come from the same daily forecast, so this works with Show Forecast off. With a strip, each day shows its own high and low. A one-day strip that starts today would only repeat the current conditions, so the cell shows today's high and low instead. 3x3 tiles are too small for the pair and show the icon and temperature only.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/weather_1x1.png" alt="Weather widget 1x1"> | <img src="../samples/widgets/weather_1x2.png" alt="Weather widget 1x2"> | <img src="../samples/widgets/weather_2x1.png" alt="Weather widget 2x1"> | <img src="../samples/widgets/weather_2x2.png" alt="Weather widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/weather_2x3.png" alt="Weather widget 2x3"> | <img src="../samples/widgets/weather_3x2.png" alt="Weather widget 3x2"> | <img src="../samples/widgets/weather_3x3.png" alt="Weather widget 3x3"> | |

## Rain Radar

`radar` — up to the last two hours of rain radar around your home, animated, over a map. Radar comes from [LibreWXR](https://librewxr.net/) (open data: the EUMETNET OPERA composite in Europe, national radar networks elsewhere) or [RainViewer](https://www.rainviewer.com/); the map from [OpenStreetMap](https://www.openstreetmap.org/) or [NASA GIBS](https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api) (Earth at night, or from space), toned down so the rain reads on top. No account or API key is needed.

<img src="../samples/widgets/radar_animated.gif" alt="Rain Radar widget, animated" width="200">

The newest frame shows first and longest, then the history replays from its oldest frame. With **Smooth Motion** (the default) the rain glides: radar frames are 10 minutes apart, and every frame of the animation in between is drawn by moving the rain along its measured motion part of the way to the next radar frame. This only interpolates between observed frames; it never forecasts. Without it, frames 20 minutes apart play in steps (a smaller GIF). Rain is drawn on a colour ramp by intensity: translucent light blue for drizzle, deeper blues, then yellow, orange, red and magenta for heavy rain and hail. Each frame shows its time in a capsule (tinted in the warning colour when the newest frame is more than 30 minutes old, i.e. the source is behind); a timeline at the bottom marks the moment on screen, the "now" line, and, with a forecast entity, the next hour of rain. That forecast is the only future shown: radar sources offer no reliable map of the next hour. The red dot is the location. The animation plays when the device's **Animations** switch is on; otherwise, and in the panel preview, the newest frame is shown still.

Options:

| Option | Default | |
|--------|---------|---|
| Radar Source | LibreWXR | LibreWXR or RainViewer (RainViewer's free API is for personal use) |
| Map | Streets | Streets (OpenStreetMap, dimmed), Dark (NASA's Black Marble, 2016: the city lights at night, in grey, with the land lifted off the sea) or Satellite (NASA's Blue Marble, August 2004, with shaded relief, dimmed). Neither NASA map shows names; both are cloud-free composites, not today's sky |
| Zoom | Close | Close, Medium or Wide (radar zoom 7, 6, 5: about 160, 330, 650 km across a full screen at the equator; 105, 210, 420 km at 50° latitude) |
| History | 2 hours | 30 min, 1 hour or 2 hours of radar replayed before the newest frame |
| Animate | on | Off shows (and downloads) the newest frame only, without making the screen a GIF; its timeline then shows only the next hour, when there is a forecast entity |
| Smooth Motion | on | Draws the minutes between radar frames along the rain's motion. Off: frames 20 minutes apart, in steps. Smooth GIFs are larger: in widespread heavy rain at full screen, up to about 340 KB of the 400 KB budget, on any map |
| Show Time, Show Timeline | on | |
| Next-Hour Forecast Entity, Forecast Attribute | none, `1_hour_forecast` | An entity whose attribute holds a next-hour precipitation forecast: Météo-France's `1_hour_forecast` (minutes to "Temps sec" / "Pluie faible" / "Pluie modérée" / "Pluie forte"), a dict of minutes to mm/h, or a list of mm/h values over the hour. Unknown values are drawn muted |
| Latitude, Longitude | your home | Both must be set to show another place |

Small cells shed parts: the map and location dot always show, the time from 100 px wide, the timeline and attribution when both sides are at least 100 px.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/radar_1x1.png" alt="Rain Radar widget 1x1"> | <img src="../samples/widgets/radar_1x2.png" alt="Rain Radar widget 1x2"> | <img src="../samples/widgets/radar_2x1.png" alt="Rain Radar widget 2x1"> | <img src="../samples/widgets/radar_2x2.png" alt="Rain Radar widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/radar_2x3.png" alt="Rain Radar widget 2x3"> | <img src="../samples/widgets/radar_3x2.png" alt="Rain Radar widget 3x2"> | <img src="../samples/widgets/radar_3x3.png" alt="Rain Radar widget 3x3"> | |

(The samples use a synthetic map and rain.)

**Refresh.** Both sources publish a frame every 10 minutes. The frame list is fetched again once a new frame is due (at most every 2 minutes, a minute after a failure), and each radar image is downloaded once, then reused by every display and preview showing the same place. The map is stitched once per place, zoom and map and kept in memory (a map that failed is retried after 5 minutes); a place no display has shown for 15 minutes is forgotten, and its map stitched again if it comes back. Its tiles are also kept on disk, in `.storage/geekmagic.map_tiles` (at most 8 MB), for as long as the map server's caching headers allow (about a day for Streets, three days for Satellite; GIBS marks Dark's tiles not to be cached, so they're checked every hour), then checked with a conditional request that only downloads a tile that changed, as [OpenStreetMap's tile policy](https://operations.osmfoundation.org/policies/tiles/) asks: a restart doesn't download them again. Nothing else is written to disk. Every request names the integration in its User-Agent (`GeekMagic-HACS/<version>` and this project's URL). When the source can't be reached the last frames stay on screen; until the first ones arrive the cell shows a placeholder. Pressing the device's **Refresh Display** button fetches the frame list again.

**Privacy.** Your location, rounded to 0.1° (about 10 km), is sent to the radar source; the exact location never leaves Home Assistant. The map server (OpenStreetMap's for Streets, NASA GIBS for Dark and Satellite) only receives map tile numbers, but those still place you within roughly one tile (about 150 km at Close). Every service sees your Home Assistant's public IP address, like any web request it makes. If Home Assistant has no home location (0, 0) and the widget none of its own, nothing is fetched.

**Attribution.** Radar: LibreWXR (EUMETNET OPERA and national networks, CC BY 4.0) or RainViewer. Streets: map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the Open Database License. Dark and Satellite: we acknowledge the use of imagery provided by services from NASA's Global Imagery Browse Services (GIBS), part of NASA's Earth Science Data and Information System (ESDIS); Black Marble and Blue Marble by NASA Earth Observatory. NASA imagery is not under copyright in the United States ([NASA's media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/), [Earthdata data use guidance](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance)); its use here implies no endorsement by NASA. Cells from 100 px show the source and map, e.g. "LibreWXR · © OpenStreetMap contributors" (on two or three lines in a small cell) or "LibreWXR · NASA GIBS".

## Status

`status` — an on/off indicator for a binary sensor, switch, light or any entity with an on/off state. The icon's tint carries the state.

Options: On Text, Off Text, On Color, Off Color, Icon, On Icon / Off Icon, Show Status Text, Show Name.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/status_1x1.png" alt="Status widget 1x1"> | <img src="../samples/widgets/status_1x2.png" alt="Status widget 1x2"> | <img src="../samples/widgets/status_2x1.png" alt="Status widget 2x1"> | <img src="../samples/widgets/status_2x2.png" alt="Status widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/status_2x3.png" alt="Status widget 2x3"> | <img src="../samples/widgets/status_3x2.png" alt="Status widget 3x2"> | <img src="../samples/widgets/status_3x3.png" alt="Status widget 3x3"> | |

### Showing a centered icon

To get a single, centered icon with no ON/OFF text, use the Status widget and turn its text off:

1. Pick a **Status** widget and choose the entity (for example a `binary_sensor`).
2. Optionally set **Icon** (for example `mdi:email`); otherwise the entity's own icon is used.
3. Turn **Show Status Text** off. The icon becomes the centerpiece of the cell and its tint shows the state (green when on, grey when off by default).
4. Turn **Show Name** off as well if you don't want the small name caption above the icon.

In option terms, that is `show_status_text: false` and `show_name: false`.

### Different icons for on and off

The **Status** and **Entity** widgets can swap the glyph with the state, e.g. `mdi:lightbulb` when a light is on and `mdi:lightbulb-off` when it is off. Set **On Icon** (`on_icon`) and/or **Off Icon** (`off_icon`) in the widget options.

The icon shown is picked in this order:

1. The icon for the current state (`on_icon` or `off_icon`), when set.
2. The generic **Icon** / **Icon Override** (`icon`), when set.
3. The icon Home Assistant uses for the entity (device-class and state aware).

What counts as on and off follows what each widget already shows:

| Widget | On | Off |
|--------|----|-----|
| `status` | The same states that show the **On Text** (`on`, `open`, `home`, `unlocked`, `up`, `true`, `1`) | Everything else, including `locked` (a lock's resting state) and `unavailable`/`unknown` (the widget already shows **Off Text** for those) |
| `entity` | Any other live state (`on`, `playing`, `heat`, a number, …) | The states that grey the icon: `off`, `closed`, `disarmed`, `away`, `not_home`, `idle`, `standby`, `paused`, `false`, `0` |

On the `entity` widget, `unavailable`/`unknown` are neither on nor off and keep the generic icon. Leaving both options empty keeps the default behaviour.

## Status List

`status_list` — several on/off entities as a titled list: icon, name and a state pill per row.

Options: Title, Status Entities, On Color, Off Color.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/status_list_1x1.png" alt="Status List widget 1x1"> | <img src="../samples/widgets/status_list_1x2.png" alt="Status List widget 1x2"> | <img src="../samples/widgets/status_list_2x1.png" alt="Status List widget 2x1"> | <img src="../samples/widgets/status_list_2x2.png" alt="Status List widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/status_list_2x3.png" alt="Status List widget 2x3"> | <img src="../samples/widgets/status_list_3x2.png" alt="Status List widget 3x2"> | <img src="../samples/widgets/status_list_3x3.png" alt="Status List widget 3x3"> | |

## Climate

`climate` — a thermostat or HVAC entity: current temperature, with target, humidity and HVAC mode as chips.

Options: Show Name, Show Target Temp, Show Humidity, Show HVAC Mode.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/climate_1x1.png" alt="Climate widget 1x1"> | <img src="../samples/widgets/climate_1x2.png" alt="Climate widget 1x2"> | <img src="../samples/widgets/climate_2x1.png" alt="Climate widget 2x1"> | <img src="../samples/widgets/climate_2x2.png" alt="Climate widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/climate_2x3.png" alt="Climate widget 2x3"> | <img src="../samples/widgets/climate_3x2.png" alt="Climate widget 3x2"> | <img src="../samples/widgets/climate_3x3.png" alt="Climate widget 3x3"> | |

## Chart

`chart` — a sparkline of an entity's history over a chosen period.

Options: Period (5 min to 24 hours), Y-Axis Min/Max, Decimal Places, Show Name, Show Current Value, Show Min/Max Range, Fill Area, Value Gradient.

The line plots the period as 96 time-weighted averages (15 minutes each over 24 hours), so a short spike shows as a bump, not a peak. The range strip under it (Show Min/Max Range) gives the real extremes: `L` and `H` are the lowest and highest values recorded in the period, and `H` can sit above the line. Its middle tag is the period, or how much history there is when that's clearly less: a 24-hour chart of a sensor added 7 hours ago stretches those 7 hours over its full width and says `7h`.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/chart_1x1.png" alt="Chart widget 1x1"> | <img src="../samples/widgets/chart_1x2.png" alt="Chart widget 1x2"> | <img src="../samples/widgets/chart_2x1.png" alt="Chart widget 2x1"> | <img src="../samples/widgets/chart_2x2.png" alt="Chart widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/chart_2x3.png" alt="Chart widget 2x3"> | <img src="../samples/widgets/chart_3x2.png" alt="Chart widget 3x2"> | <img src="../samples/widgets/chart_3x3.png" alt="Chart widget 3x3"> | |

Binary sensors chart as a stepped on/off trace:

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/chart_binary_1x1.png" alt="Chart widget for a binary sensor 1x1"> | <img src="../samples/widgets/chart_binary_1x2.png" alt="Chart widget for a binary sensor 1x2"> | <img src="../samples/widgets/chart_binary_2x1.png" alt="Chart widget for a binary sensor 2x1"> | <img src="../samples/widgets/chart_binary_2x2.png" alt="Chart widget for a binary sensor 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/chart_binary_2x3.png" alt="Chart widget for a binary sensor 2x3"> | <img src="../samples/widgets/chart_binary_3x2.png" alt="Chart widget for a binary sensor 3x2"> | <img src="../samples/widgets/chart_binary_3x3.png" alt="Chart widget for a binary sensor 3x3"> | |

## Candlestick Chart

`candlestick` — OHLC (open/high/low/close) candles built from any numeric entity's history, e.g. a price sensor.

Options: Candle Interval (`1 hour` / `4 hours` / `1 day`), Number of Candles, Show Name, Show Current Value.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/candlestick_1x1.png" alt="Candlestick widget 1x1"> | <img src="../samples/widgets/candlestick_1x2.png" alt="Candlestick widget 1x2"> | <img src="../samples/widgets/candlestick_2x1.png" alt="Candlestick widget 2x1"> | <img src="../samples/widgets/candlestick_2x2.png" alt="Candlestick widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/candlestick_2x3.png" alt="Candlestick widget 2x3"> | <img src="../samples/widgets/candlestick_3x2.png" alt="Candlestick widget 3x2"> | <img src="../samples/widgets/candlestick_3x3.png" alt="Candlestick widget 3x3"> | |

<p align="center">
  <img src="../samples/candlestick_example.png" alt="Candlestick chart, BTC/USD" width="200">
</p>

## Media Player

`media` — now playing from a `media_player.*` entity, with album art, artist and progress.

Options: Show Album Art, Show Title on Art, Show Artist, Show Album, Show Progress.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/media_1x1.png" alt="Media Player widget 1x1"> | <img src="../samples/widgets/media_1x2.png" alt="Media Player widget 1x2"> | <img src="../samples/widgets/media_2x1.png" alt="Media Player widget 2x1"> | <img src="../samples/widgets/media_2x2.png" alt="Media Player widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/media_2x3.png" alt="Media Player widget 2x3"> | <img src="../samples/widgets/media_3x2.png" alt="Media Player widget 3x2"> | <img src="../samples/widgets/media_3x3.png" alt="Media Player widget 3x3"> | |

### Album art and art only

When the player provides a cover, the widget shows it full-bleed with the track details over its bottom edge. The options choose what goes on top of it:

- **Show Album Art** (`show_album_art`, on by default): turn it off to always use the text card, even when a cover is available. The cover is then not downloaded at all.
- **Show Title on Art** (`show_title`, on by default): the track title over the cover. It only applies over art: without a cover the title is what the card is about, so it always shows.
- **Show Artist** (`show_artist`), **Show Album** (`show_album`) and **Show Progress** (`show_progress`, the bar and the elapsed / total time) apply both over the cover and on the text card. Over the cover the album only appears in cells at least 130px on both sides.

Turn off the title, artist, album and progress to show only the cover, with no shading or text on it. A track without a cover still falls back to the text card, so the cell always says what is playing.

| Default | Art only | Art off | Progress only |
|:-:|:-:|:-:|:-:|
| <img src="../samples/05_media_player.png" alt="Media Player with album art"> | <img src="../samples/widgets/media_art_only.png" alt="Media Player showing only the album art"> | <img src="../samples/widgets/media_art_off.png" alt="Media Player with album art turned off"> | <img src="../samples/widgets/media_art_progress_only.png" alt="Media Player with album art and only the progress bar"> |

## Camera

`camera` — a camera snapshot, or the picture of an `image` entity (such as Frigate's latest detection, `image.front_camera_person`).

A `camera.*` snapshot is taken again on every refresh of the display. An `image.*` entity is read when it publishes a new picture (its state, `image_last_updated`, changes) and at least every 5 minutes otherwise, so a rarely changing picture isn't re-read and re-decoded every 10 seconds. If reading it fails, the last picture stays on screen and the read is retried a minute later, or as soon as the entity publishes a new picture. Pressing the device's **Refresh Display** button reads it again immediately. Pictures larger than 10 MB or 25 megapixels are refused, like the [Image](#image) widget's.

Options: Fit Mode (`cover` fills the cell, `contain` letterboxes), Show Label.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/camera_1x1.png" alt="Camera widget 1x1"> | <img src="../samples/widgets/camera_1x2.png" alt="Camera widget 1x2"> | <img src="../samples/widgets/camera_2x1.png" alt="Camera widget 2x1"> | <img src="../samples/widgets/camera_2x2.png" alt="Camera widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/camera_2x3.png" alt="Camera widget 2x3"> | <img src="../samples/widgets/camera_3x2.png" alt="Camera widget 3x2"> | <img src="../samples/widgets/camera_3x3.png" alt="Camera widget 3x3"> | |

## Image

`image` — a picture that isn't a Home Assistant entity: a logo, a weather-radar PNG, an alarm icon. (For an `image.*` entity, use the [Camera](#camera) widget.) Set **Image URL or Path** (`source`) to one of:

| Source | Example |
|--------|---------|
| HTTP(S) URL | `https://example.com/radar.png` |
| File in `<config>/www/` | `/local/logo.png` or `www/logo.png` |
| Other allowed folder | `/media/pictures/cat.jpg` |

Local files must be inside a folder Home Assistant allows external access to: `<config>/www/`, your media folders, or anything you list under [`allowlist_external_dirs`](https://www.home-assistant.io/integrations/homeassistant/#allowlist_external_dirs). Other paths (including `..` segments and symlinks that point elsewhere) are refused, so the widget can't read `secrets.yaml`.

Options: Image URL or Path, Fit Mode, Reload Every, Show Label.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/image_1x1.png" alt="Image widget 1x1"> | <img src="../samples/widgets/image_1x2.png" alt="Image widget 1x2"> | <img src="../samples/widgets/image_2x1.png" alt="Image widget 2x1"> | <img src="../samples/widgets/image_2x2.png" alt="Image widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/image_2x3.png" alt="Image widget 2x3"> | <img src="../samples/widgets/image_3x2.png" alt="Image widget 3x2"> | <img src="../samples/widgets/image_3x3.png" alt="Image widget 3x3"> | |

The picture is downloaded once and reused until **Reload Every** (`refresh`, default 1 hour) has passed; a failed reload keeps the last picture and retries a minute later. Pressing the device's **Refresh Display** button reloads it immediately. **Fit Mode** is `contain` (whole picture, letterboxed; the default), `cover` (fill and crop) or `stretch`. PNG/GIF transparency shows the theme background. Animated GIFs show their first frame: the device's animated path renders the whole screen from a CSS clock and can't step through a GIF's own frames.

The same sources work for the notify action's `image_url` ([details](automation.md#geekmagicnotify)).

## Text

`text` — static text, or an entity's state as text. Line breaks are kept.

Options: Text Content (accepts [templates](#templates-in-labels)), Entity.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/text_1x1.png" alt="Text widget 1x1"> | <img src="../samples/widgets/text_1x2.png" alt="Text widget 1x2"> | <img src="../samples/widgets/text_2x1.png" alt="Text widget 2x1"> | <img src="../samples/widgets/text_2x2.png" alt="Text widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/text_2x3.png" alt="Text widget 2x3"> | <img src="../samples/widgets/text_3x2.png" alt="Text widget 3x2"> | <img src="../samples/widgets/text_3x3.png" alt="Text widget 3x3"> | |

Multi-line:

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/text_multiline_1x1.png" alt="Multi-line Text widget 1x1"> | <img src="../samples/widgets/text_multiline_1x2.png" alt="Multi-line Text widget 1x2"> | <img src="../samples/widgets/text_multiline_2x1.png" alt="Multi-line Text widget 2x1"> | <img src="../samples/widgets/text_multiline_2x2.png" alt="Multi-line Text widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/text_multiline_2x3.png" alt="Multi-line Text widget 2x3"> | <img src="../samples/widgets/text_multiline_3x2.png" alt="Multi-line Text widget 3x2"> | <img src="../samples/widgets/text_multiline_3x3.png" alt="Multi-line Text widget 3x3"> | |

## Attribute List

`attribute_list` — several attributes of one entity as label/value rows (e.g. a bus arrival sensor's route, destination and ETA).

> **Note:** the panel's widget picker doesn't offer Attribute List yet (it has no editor schema), so it can't be added from the View Editor today.

| 1x1 | 1x2 | 2x1 | 2x2 |
|:-:|:-:|:-:|:-:|
| <img src="../samples/widgets/attribute_list_1x1.png" alt="Attribute List widget 1x1"> | <img src="../samples/widgets/attribute_list_1x2.png" alt="Attribute List widget 1x2"> | <img src="../samples/widgets/attribute_list_2x1.png" alt="Attribute List widget 2x1"> | <img src="../samples/widgets/attribute_list_2x2.png" alt="Attribute List widget 2x2"> |
| **2x3** | **3x2** | **3x3** | |
| <img src="../samples/widgets/attribute_list_2x3.png" alt="Attribute List widget 2x3"> | <img src="../samples/widgets/attribute_list_3x2.png" alt="Attribute List widget 3x2"> | <img src="../samples/widgets/attribute_list_3x3.png" alt="Attribute List widget 3x3"> | |

## HTML

`html` — design your own cell with HTML/CSS and Jinja templates, optionally animated. See **[HTML widget](html-widget.md)**.

## Templates in labels

Every widget's **Label** field (and the Text widget's content) accepts a Home Assistant template, so any widget can carry a live caption without a separate Text widget:

```
Widget Type: Camera
Entity: camera.birdnet_vogelbild
Label: {{ states('sensor.birdnet_go_last_detection') }}
```

These are regular Home Assistant templates (`states()`, `state_attr()`, `is_state()`, `now()`, filters like `| float | round(1)`), evaluated on every refresh. The widget's own entity is also available as `entity_id`, `state`, `name`, `unit` and `attributes`, and the rendering display is exposed as `display` (`display.device_id`, `display.name`, `display.area_id`, `display.area_name`). A label whose template evaluates to nothing is hidden; one with an error is shown as its raw text (and logged), so the mistake stays visible.
