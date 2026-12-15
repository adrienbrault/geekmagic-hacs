# Entities, services & automations

Each GeekMagic device gets a set of entities for control and monitoring, plus actions to change a display's views, show and skip them, and a `geekmagic.notify` action for temporary alerts. All of them work in automations, scripts and dashboards like any other Home Assistant entity or action.

**Contents:** [Entities](#entities) · [Flash memory writes](#flash-memory-writes) · [Presence-based sleep/wake](#presence-based-sleepwake) · [Rotation actions](#rotation-actions) · [Showing and skipping views](#showing-and-skipping-views) · [`geekmagic.notify`](#geekmagicnotify)

## Entities

Entity IDs follow the device's name: a device named "Desk Display" gets `number.desk_display_brightness`, and so on. Below, `<device>` stands for that prefix.

### Controls

| Entity | Type | Description |
|--------|------|-------------|
| `select.<device>_display` | Select | What the screen shows: one of the views assigned to the device (skipped ones included), or one of the firmware's built-in screens (clock, weather…). With View Cycling on, a built-in screen shows for one cycle interval, then the rotation resumes |
| `number.<device>_brightness` | Number | Display brightness (0-100%) |
| `switch.<device>_active` | Switch | Wake/sleep the display (see [below](#presence-based-sleepwake)) |
| `switch.<device>_view_cycling` | Switch | Automatically rotate through the assigned views, stepping over [skipped](#showing-and-skipping-views) ones (off by default; turning it on starts at 30 s) |
| `number.<device>_view_cycle_interval` | Number | Seconds between views when cycling (0-300 in 1 s steps, 0 = manual only). An interval shorter than the refresh interval also sets how often the display renders while cycling. The interval counts from the end of one upload, so each view stays up for the interval plus the time the next frame takes to render and upload (a couple of seconds) |
| `switch.<device>_animations` | Switch | Render [animated widgets](html-widget.md#animated-widgets-opt-in) as GIFs (off by default) |
| `switch.<device>_send_all_views` | Switch | SmallTV-PRO only: send every assigned view to the device, so a tap [browses them](devices/README.md#browsing-views-with-the-touch-button) and View Cycling runs on the device (off by default) |
| `number.<device>_refresh_interval` | Number | Seconds between renders (1-300) |
| `number.<device>_image_quality` | Number | JPEG quality of uploaded frames (1-95) |
| `select.<device>_display_rotation` | Select | Rotate the rendered image (0°, 90°, 180°, 270°) |

### Buttons

| Entity | Type | Description |
|--------|------|-------------|
| `button.<device>_refresh_display` | Button | Render and upload immediately |
| `button.<device>_next_screen` | Button | Switch to the next view in the rotation (skipped views are stepped over) |
| `button.<device>_previous_screen` | Button | Switch to the previous view in the rotation (skipped views are stepped over) |
| `button.<device>_reboot` | Button | Reboot the device, e.g. from an automation when it stops updating. The dashboard is pushed again once it is back. Stock Ultra/Pro use `/set?reboot=1`; SD_PRO and the legacy Weather Clock use `/restart`. Not created for unrecognised firmware |

### Sensors

| Entity | Type | Description |
|--------|------|-------------|
| `sensor.<device>_status` | Sensor | Connection status, with the host, refresh interval and number of assigned views as attributes |
| `sensor.<device>_storage_used` | Sensor | Device storage usage percentage |
| `sensor.<device>_storage_free` | Sensor | Free storage in kB |
| `image.<device>_display_preview` | Image | The frame most recently sent to the display. With Send All Views on: every view, side by side |

## Flash memory writes

Every upload is a write to the device's flash memory. A frame identical to the one already on the screen is not uploaded again: a static dashboard is re-sent only every 5 minutes (in case the device rebooted or was switched to another mode), plus right after a manual refresh, a settings change, a notification, or the device coming back online. Content that changes on every refresh (a clock with seconds, a live camera) is still uploaded every time, and so is every view change while View Cycling is on, so a longer refresh or cycle interval and the Active switch below remain the main levers.

With Send All Views on, each view that changed is uploaded, at most once a minute for the views not in `dashboard.jpg`: up to *views × updates* writes. View Cycling adds none, since the device moves between pictures it already has.

## Presence-based sleep/wake

The **Active** switch pauses the display when no one is in the room. When turned off, the screen dims to zero and all rendering stops (saving CPU cycles and flash memory writes). When turned on, brightness is restored and the display refreshes immediately.

Wire it to any presence sensor, motion sensor, media player or person tracker with an automation:

```yaml
automation:
  - alias: "GeekMagic: sleep when room is empty"
    triggers:
      - trigger: state
        entity_id: binary_sensor.office_presence
        to: "off"
        for: "00:05:00"   # optional: wait 5 min before sleeping
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.desk_display_active

  - alias: "GeekMagic: wake when room is occupied"
    triggers:
      - trigger: state
        entity_id: binary_sensor.office_presence
        to: "on"
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.desk_display_active
```

## Rotation actions

`geekmagic.add_view_to_rotation` and `geekmagic.remove_view_from_rotation` change which views a display cycles through, without opening the panel. Both take the same parameters:

| Parameter | Required | Description |
|-----------|----------|-------------|
| `device_id` | Yes | GeekMagic device(s) whose rotation should change |
| `view` | Yes | View name shown in the rotation list, or its internal view id |

The actions are idempotent: adding a view that is already in the rotation, or removing one that is not, succeeds without changing anything. Removing a view leaves the order of the others intact. Names are not case sensitive. A view name shared by more than one view is rejected; use the view id to choose one. A removed view is no longer skipped from View Cycling either: added back, it cycles again.

```yaml
action: geekmagic.add_view_to_rotation
data:
  device_id: "abc123"
  view: "Office"
```

```yaml
action: geekmagic.remove_view_from_rotation
data:
  device_id:
    - "abc123"
    - "def456"
  view: "Weather Forecast"
```

## Showing and skipping views

Two actions change which view a display shows. Both name the view as the panel does (not case sensitive), among the views assigned to that display.

**`geekmagic.show_view`** shows a view now. With a `duration`, View Cycling waits, then the display goes back to what it showed before (a view or a built-in screen). Showing something else in the meantime (the Display select, the panel, the next/previous buttons) ends it early. Without a duration it is the same as picking the view in the Display select. The way back is not kept across a Home Assistant restart or a reload of the integration: the view then stays until something else changes it.

| Parameter | Required | Description |
|-----------|----------|-------------|
| `device_id` | Yes | GeekMagic device(s) |
| `view` | Yes | The view's name |
| `duration` | No | How long to show it before going back (`"00:30:00"`, `{minutes: 30}` or seconds) |

**`geekmagic.set_view_cycling`** includes views in View Cycling or skips them. A skipped view stays on the display: `show_view` and the Display select still show it, but cycling and the next/previous buttons step over it. The setting is saved, and the panel shows it on each view of the display's rotation (**Skip when cycling** in the view's menu).

| Parameter | Required | Description |
|-----------|----------|-------------|
| `device_id` | Yes | GeekMagic device(s) |
| `view` | Yes | The view's name, or a list of names |
| `cycle` | Yes | `true` to include the views, `false` to skip them |

**A summary for half an hour after a shower:**

```yaml
action: geekmagic.show_view
data:
  device_id: "abc123"
  view: Shower
  duration:
    minutes: 30
```

**A view that only cycles while the car charges** (keep it skipped otherwise):

```yaml
automation:
  - alias: "GeekMagic: car charging view"
    triggers:
      - trigger: state
        entity_id: binary_sensor.car_charging
    actions:
      - action: geekmagic.set_view_cycling
        data:
          device_id: "abc123"
          view: Car charging
          cycle: "{{ trigger.to_state.state == 'on' }}"
```

**A view kept out of the rotation, shown on demand** (e.g. a camera when the doorbell rings): skip it once from the panel, then:

```yaml
action: geekmagic.show_view
data:
  device_id: "abc123"
  view: Front door
  duration: 60
```

## `geekmagic.notify`

Shows a temporary notification on the display, interrupting the normal view rotation.

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `device_id` | Yes | - | GeekMagic device(s) to show the notification on |
| `message` | No | - | Notification text. If omitted, the image/icon displays fullscreen |
| `icon` | No | - | MDI icon to display (e.g., `mdi:bell`, `mdi:alert`) |
| `image` | No | - | Entity for image source (`camera.*`, `image.*`, or `media_player.*`) |
| `image_url` | No | - | Picture by URL or local path (see the [Image widget](widgets.md#image) for allowed paths). Takes precedence over `image` |
| `duration` | No | 10 | How long to show the notification (1-300 seconds) |
| `theme` | No | `watchos` | Visual theme for the notification (any [theme](../README.md#themes) name) |

### Examples

**Simple text notification:**

```yaml
action: geekmagic.notify
data:
  device_id: "abc123"
  message: "Motion detected!"
  icon: mdi:motion-sensor
```

**Doorbell with camera snapshot:**

```yaml
action: geekmagic.notify
data:
  device_id: "abc123"
  message: "Someone at the door"
  image: camera.front_door
  duration: 30
```

**Latest Frigate detection (an `image` entity):**

```yaml
action: geekmagic.notify
data:
  device_id: "abc123"
  message: "Person at the front"
  image: image.front_camera_person
  duration: 20
```

**Fullscreen camera (no message):**

```yaml
action: geekmagic.notify
data:
  device_id: "abc123"
  image: camera.front_door
  duration: 15
```

**Now playing notification:**

```yaml
action: geekmagic.notify
data:
  device_id: "abc123"
  message: "Now Playing"
  image: media_player.spotify
  theme: neon
```

**Alarm picture from a file (no message):**

```yaml
action: geekmagic.notify
data:
  device_id: "abc123"
  image_url: /local/alarm-bell.png
  duration: 20
```
