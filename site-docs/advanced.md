# Advanced usage and examples

Ways to go beyond the supported entities: send websocket commands, use virtual inputs and build your own sensors.

## Websocket direct command service
If you want to send data directly to Loxone inputs or blocks that are not (yet) supported, you can use this service to send a command:

```yaml
{
"uuid":"0f1e0b31-0179-7f77-ffff403fb0c34b9e",
"value":"pulse"
}
```
You can choose to send the commands using the UUID or the entity-name. See Developer Tools -> Services for more details.
Websocket direct commands enable you to, for example, send data captured by devices integrated in Home Assistant immediately to the miniserver using a VI on the miniserver.

## Activity log of a control

The service `loxone.get_control_history` returns the activity log the Miniserver keeps for a control: what happened and when. Specify the control with an entity (`device`) or with its UUID (`uuid`). If you give both, the entity is used. For an entity that stands for one aspect of a control, such as the charging mode of a wallbox, the log of the whole control is returned.

The service answers with a list called `entries`. Each entry has a Unix timestamp (`ts`), a text (`what`) in the language of the Miniserver, and further details as the Miniserver sends them. Entries can contain user names. Use a `response_variable` to read the answer:

```yaml
action: loxone.get_control_history
data:
  device: climate.living_room
response_variable: log
```

The service fails with an error if the Miniserver is not connected, does not answer, or rejects the request.

## Note of a control

The service `loxone.get_control_notes` returns the note (help text) entered for a control in Loxone. Specify the control with `device` or `uuid`, as for the activity log. The answer is `notes`, which is empty if the control has none.

```yaml
action: loxone.get_control_notes
data:
  device: light.living_room
response_variable: note
```

## Alarm clock entries

The sensor **Entries** of a Loxone alarm clock shows its alarms by time, for example "Work 06:30, Weekend 09:00" ("off" after one that is switched off). The attribute `entries` lists them in detail: each with `id`, `name`, `time`, `active`, `modes` (the operating modes by name), `mode_ids`, `summary` ("Work 06:30 (Monday, Tuesday)") and, with a nightlight, `daily`; `entry_count` is their number. Two actions change them; target the **Entries** sensor.

- `loxone.set_alarm_clock_entry` adds an alarm when `entry` is left out (then `name`, `time` and `modes` or `daily` are needed), else changes the entry `entry` (its id or name); fields left out keep their value. `modes` are the operating modes it rings on, by id or name (Monday to Sunday are 3 to 9); `daily` adds all weekdays, or for an entry with a nightlight rings every day. A name can not contain "/".
- `loxone.delete_alarm_clock_entry` removes the entry `entry` (its id or name).

```yaml
action: loxone.set_alarm_clock_entry
target:
  entity_id: sensor.bedroom_alarm_entries
data:
  name: Work
  time: "06:30:00"
  modes: [Monday, Tuesday, Wednesday, Thursday, Friday]
```

## Operating mode schedule

The Miniserver switches operating modes (holiday, vacation, ...) on at dates kept in its operating mode schedule (Loxone document "Operating Mode Schedule"). These actions read and change it. The Miniserver allows them to users with administrative rights only; for other users they fail with an error. With several Miniservers, give the Miniserver with `config_entry_id`.

- `loxone.get_operating_mode_schedule` answers with `entries` (each with `uuid`, `name`, `operatingMode`, `calMode` and the dates, as the Miniserver sends them, plus `operatingModeName`) and `operating_modes` (id → name, from the structure file).
- `loxone.create_operating_mode_entry` adds an entry: `name`, `operating_mode` (id or name), `calendar_mode` and `attributes`.
- `loxone.update_operating_mode_entry` changes the entry `entry_uuid`, with the same fields.
- `loxone.delete_operating_mode_entry` removes the entry `entry_uuid`.

| `calendar_mode` | `attributes` |
| --- | --- |
| `yearly_date` (0) | `<month>/<day>` |
| `easter` (1) | days before (negative) or after Easter Sunday, e.g. `1` for Easter Monday |
| `specific_date` (2) | `<year>/<month>/<day>` |
| `specific_timespan` (3) | `<year>/<month>/<day>/<year>/<month>/<day>` |
| `yearly_timespan` (4) | four numbers; the Loxone document names them `<startYear>/<startMonth>/<endYear>/<endMonth>` |
| `weekday` (5) | `<month>/<weekday>/<occurrence>`: month 1–12 or 13 for every month, weekday 0 (Monday) – 6 (Sunday), occurrence 0 every, 1–4 the first to fourth, 5 the last |

```yaml
action: loxone.create_operating_mode_entry
data:
  name: Christmas Eve
  operating_mode: Holiday
  calendar_mode: yearly_date
  attributes: "12/24"
```
## Operating mode calendar
The calendar **Operating mode schedule** on the Miniserver device shows the operating mode schedule of the Miniserver: an all-day event on each day an entry switches an operating mode (holiday, vacation, ...) on. The title is the name of the entry, with the operating mode in brackets; the description names the operating mode. The calendar is read-only and is read again every hour and after a reconnect.
The Miniserver gives the schedule to users with administrative rights only. For another user the calendar stays unavailable, a warning is logged once, and the Miniserver is asked again once a day.
Entries of the kind "yearly timespan" have four numbers, which the Loxone document names `<startYear>/<startMonth>/<endYear>/<endMonth>`. A timespan that repeats every year has no year, so the calendar reads them as start month and day, end month and day. This is not checked against a real Miniserver yet.
## Schedule calendars
With the integration option **"Show schedules and alarm clocks as calendars"** (off by default), every schedule (Loxone "Schedule" block, and the schedules inside the intelligent room controllers and the pool controller) and every alarm clock has a calendar **Schedule** on its device. Turning the option off again removes these calendars; the operating mode calendar stays.

A schedule's calendar shows its entries as events. The title starts with the name of the schedule, so the events of all calendars can be told apart: for a room controller the temperature profile, such as "Office Heating and Cooling: Comfort temperature" from 06:00 to 22:00 or "Office Heating and Cooling: 22.5 °C (heating)"; for a digital schedule the "on" text of the block. The description names the operating mode, and says "Needs activation" for an entry that waits for an activation.
A day shows the entries of one operating mode:
- today: the operating mode the Miniserver reports for the schedule;
- another day: an operating mode that the operating mode schedule switches on that day (holiday, vacation, ...) and that the schedule has entries for. If there are several, the order of the schedule's mode list decides. Otherwise the weekday (Loxone modes 3 to 9, Monday to Sunday).

The other days need the [operating mode calendar](#operating-mode-calendar), and so a user with administrative rights. For another user they show the weekday entries only. The calendar is read-only: the entries are changed in the Loxone app or in Loxone Config. How the Miniserver chooses between operating modes is not documented by Loxone. The choice above is checked with tests only, not against a real Miniserver: on another day the calendar can differ from what the Miniserver does.
An alarm clock's calendar shows its alarms, titled "<alarm clock>: <alarm name>", from the alarm time for the ring duration (at least a minute). An alarm set to every day rings each day; another rings on the days of its operating modes, chosen as above (an operating mode of the operating mode schedule that one of its alarms uses, else the weekday). A switched off alarm clock has no events.

To keep the events in Home Assistant's own **Local Calendar**, an automation can copy them with `calendar.get_events` and `calendar.create_event`.
## Audioserver connection

The Miniserver does not tell what an Audio zone (AudioZoneV2) plays: only the Audioserver knows, on its own connection. With the integration option **"Connect to the Audioserver"** (off by default), Home Assistant opens that connection to every Audioserver of the structure file, with the user and the token of the Miniserver connection, and then shows on each zone's media player:

- the title, artist, album, cover, position and duration of what plays, and its source (Spotify, Radio, AirPlay, ...);
- seek, shuffle and repeat;
- the zone favourites by name as sources (choosing one plays it, through the Miniserver);
- a media browser with the favourites and the queue (playing a queue item jumps to it).

Each zone also gets the switch **Loudness** (Audioserver 18.1 or newer; unavailable on older versions).

Why it is off by default:

- **The Audioserver's API is not published by Loxone.** This uses what the community found out (the [Loxone API documentation](https://github.com/mr-manuel/Loxone_api_documentation) and PyLoxone issues #523 and #525, measured on Audioserver 17.2). A firmware update may change it.
- **The connection is not encrypted** (`ws://`, port 7091 on the local network; the Audioserver has no TLS port). The Miniserver token is sent encrypted, but with a key the Audioserver itself hands out, so someone on your network who can intercept the traffic could pose as the Audioserver. Do not make port 7091 reachable from the internet.

Linking and unlinking zones (grouping) is not offered: no documented command does it.

## Heating and cooling period
The binary sensors **Heating period** and **Cooling period** on the Miniserver device are on while today lies in the heating or cooling period set on the Miniserver (Loxone document "Operating Mode Schedule"). The attributes `start` and `end` give the first and the last day as `MM-DD`; a period can span New Year, such as `10-15` to `04-15`. Without a period both attributes are empty and the sensor is off. The periods are read every hour and after a reconnect; any Miniserver user may read them.

## Importing the Miniserver's statistics

The Miniserver records the history of its counters, for example the energy of a meter. The action `loxone.import_statistics` copies that history, hour by hour, into Home Assistant's long-term statistics, so it shows in the energy dashboard and in statistics graphs from before Home Assistant ran.

- Give the control with `entity_id` (any of its entities, such as the meter's sensor) or `uuid`; with several Miniservers also `config_entry_id`.
- Only controls with the newer statistics (`statisticV2`, Miniserver 13.0 and later, for example a Meter) and only their counters (such as `total` and `totalNeg`) are imported. Power values and the older statistics are not.
- Each counter becomes a statistic `loxone:<uuid>_<output>`, named after the control and the data point, for example "Grid Grid import". In the energy dashboard, pick it in place of the sensor or next to it. The sum starts at 0 when the Miniserver started recording; importing again recomputes the whole history.
- The answer, `imported`, lists the statistics and their number of hours.
- The Miniserver serves the statistics over HTTP with the user's password (basic authentication). Over an encrypted connection (`https`) this is safe; over plain `http` the password would travel unencrypted on your network, so the action refuses unless `allow_unencrypted: true` is set.
- It needs the recorder, which Home Assistant runs by default.

```yaml
action: loxone.import_statistics
data:
  entity_id: sensor.grid_total
response_variable: result
```

## Miniserver settings

The diagnostic sensors **Time server**, **Time zone offset** and **Update channel** on the Miniserver device show the Miniserver's time server, its time zone offset and its firmware update channel, as the Miniserver reports them (`jdev/cfg/ntp`, `jdev/cfg/timezoneoffset`, `jdev/cfg/updatelevel`). They are read every 6 hours and after a reconnect. A setting the Miniserver does not report stays unknown. These commands come from the community [Loxone API documentation](https://github.com/mr-manuel/Loxone_api_documentation), not from the Loxone documents.

## Moving a blind or window step by step

The action `loxone.step_cover` works like the "up" and "down" buttons in Loxone. It exists for Jalousie and Window covers; a Gate is rejected with an error.

- `direction`: `open` or `close`.
- `action`: `pulse` (default) is a tap and moves a short step. While the cover is moving, a tap stops it. `start` moves the cover until `stop` is sent with the same direction.

```yaml
action: loxone.step_cover
target:
  entity_id: cover.office_door
data:
  direction: close
```

Use `start` and `stop` for a button that moves the cover only while it is held down. If `stop` is never sent, the cover keeps moving.

## Position and slats in one command

`loxone.set_position_and_tilt` moves a blind with slats to a position and turns its slats with one command (`manualPosBlind`), so the slats do not move twice. Both values are percent, 100 = open (slats horizontal).

```yaml
action: loxone.set_position_and_tilt
target:
  entity_id: cover.living_room_blind
data:
  position: 30
  tilt_position: 50
```

## AC control, energy manager and other actions

These actions send commands of the structure file that have no entity of their own. The ones marked "not yet checked" were not tried on a Miniserver.

| Action | Target | What it does |
|---|---|---|
| `loxone.ac_start_pause` | AC control (`climate`) | Pauses the AC for `duration` seconds. |
| `loxone.ac_set_override` | AC control | Runs the AC for `duration` seconds with another `mode`, `fan_speed`, `airflow` (ids) and `temperature`; 0 keeps a value. |
| `loxone.ac_rename` | AC control | Renames an operating mode, fan speed or airflow (`kind`, `id`, `name`). |
| `loxone.set_energy_manager_load` | Energy manager sensor "Active loads" | `activate` or `deactivate` a load until midnight, or set it back to `automatic`. The load is its name, uuid or id (attribute `loads`). |
| `loxone.set_energy_manager_load_order` | Energy manager sensor "Active loads" | The priority of all loads, highest first (`loads`: every load once). |
| `loxone.activate_presence_schedule` | Intelligent Room Controller V2 | Switches to the presence-based schedule. Not yet checked. |
| `loxone.set_mood_id`, `loxone.set_mood_short_name` | Light controller | Changes the id or the short name of a mood. Not yet checked. |
| `loxone.move_mood` with `list: favorite` or `additional` | Light controller | Moves a mood within the favourite or additional moods. Not yet checked. |
| `loxone.set_favorite_sequence`, `loxone.set_daylight_type` | Light controller | Stores a favourite colour sequence (at most 6 colours); sets direct or indirect daylight of a colour circuit. Not yet checked. |

```yaml
action: loxone.set_energy_manager_load
target:
  entity_id: sensor.energy_manager_active_loads
data:
  load: Car
  action: activate
```

## Automations for closed covers after a restart

After a start of Home Assistant or a reload of the integration, blinds, gates and windows are `unknown` until the Miniserver sends the first position. A cover that is closed then changes from `unknown` to `closed`, which also fires a trigger with only `to: closed`. Exclude `unknown` and `unavailable` if the automation should only run when the cover really closes:

```yaml
triggers:
  - trigger: state
    entity_id: cover.garden_gate
    not_from:
      - unknown
      - unavailable
    to: closed
```

## Some examples

### Using a TextInput to control a block's API Connector

The TextInput Virtual Input in the Miniserver enables some neat advanced applications.  
The Audioserver for example, has limited API-support. If you want to switch presets from Home Assistant, this is not possible using the traditional Audio Player API interface.

A neat way around this, is by adressing the Audio Player block's API Connector using a VTI (Virtual Text Input). This enables all of the block's functionality in Home Assistant.

First, create a VTI and connect it to the block's API Connector.

![Virtual text input in the Loxone configuration](assets/vti.png)

Second, send anything you want to this VTI from Home Assistant. In this use case, we want the Audio Player to switch to preset 4:

```
service: loxone.event_websocket_command
data:
  value: SET(Ap;Fav;4)
  device: text.ingang_vti1
```
You can even directly address the Audio Player's TTS engine.
```
service: loxone.event_websocket_command
data:
  device: text.ingang_vti1
  value: SET(AP;TTS;Woop-woop, that's the sound of da police)

```
### Using a Slider to send data from Home Assistant to the Loxone Miniserver

The Miniserver connects to/interfaces with a wide range of third party devices and services. However, support is quite limited in comparison to Home Assistant.  
If you take the DSMR P1 digital meter interface for example. This (serial) interface is supported on a wide range of platforms, but not on the Miniserver.  
A workaround could be creating a VI on the Miniserver and configuring it as a Slider. This VI will then appear in this integration as a Number entity to which you can send any numerical value.  
Any change in the sensor value in Home Assistant should trigger an automation that sets the new value to the entity in the Loxone integration.

## Advanced usage: what to do if your device is not supported
You can integrate nearly every Loxone Entity in your Home Assistant system by adding a custom sensor to your yaml file. 

### Example 1 with a RoomComfortTemperature
Here is a example of a sensor which is displaying the comfort temperature of a room controller v2:
```yaml
sensor:
  - name: RoomComfortTemperature
    platform: loxone
    uuidAction: "15beed5b-01ab-d81d-ffff2b06d5b9c660"
    unit_of_measurement: "°C"
    device_class: "temperature"    # Use device classes from homeassitant for example temperature, humidity, voltage   
    state_class: "total"           # measurement, total or total_increasing see https://developers.home-assistant.io/docs/core/entity/sensor/#long-term-statistics
```
In this example a sensor with the name roomcomforttemperature (sensor.roomcomforttemperature) is created. The sensor is listening to all events from the loxone system with the specified uuid ([How do you get the uuid?](#how-do-you-get-the-uuid)).

You can also send any websocket to a loxone entity for example to increase and decrease the temperature of a room controller v2. Here is a script that raises and lowers the temperature in 0.5 °C steps:

```yaml
script:
  tempup:
    alias: TempUp
    mode: single
    sequence:
    - data_template:
        uuid: "15beed5b-01ab-d81f-ffff403fb0c34b9e" 
        value: "setComfortTemperature/{{ states('sensor.roomcomforttemperature')|float+0.5}}"
      service: loxone.event_websocket_command
  tempdown:
    alias: TempDown
    mode: single
    sequence:
    - data_template:
        uuid: "15beed5b-01ab-d81f-ffff403fb0c34b9e"
        value: "setComfortTemperature/{{ states('sensor.roomcomforttemperature')|float-0.5}}"
      service: loxone.event_websocket_command
```

### Example 2 with a UpDownAnalog

- First get the uuidAction as described above for example. Let's assume your uuidAction for the UpDownAnalog is 152ecfaa-03ac-f715-ffff403fb0c34b9e.
- Create a Sensor do display the current value of the UpDownAnalog like this:
```yaml
sensor:
  - name: "Up and Down Sensor"
    platform: loxone
    uuidAction: "152ecfaa-03ac-f715-ffff403fb0c34b9e"
    unit_of_measurement: ""
```
- Create a script for incrementing up and down like this:
```yaml
down:
  alias: Down
  mode: single
  sequence:
  - data_template:
      uuid: "152ecfaa-03ac-f715-ffff403fb0c34b9e"
      value: "{{ states('sensor.up_and_down_sensor')|float-1}}"
    service: loxone.event_websocket_command

up:
  alias: Up
  mode: single
  sequence:
  - data_template:
      uuid: "152ecfaa-03ac-f715-ffff403fb0c34b9e"
      value: "{{ states('sensor.up_and_down_sensor')|float+1}}"
    service: loxone.event_websocket_command
```

The commands for each entity can be found in the structure file. You can download it from the [Loxone Homepage](https://www.loxone.com/dede/kb/api/).

## How do you get the uuid?

If you need the UUID of an entity to use it in a service call or to manually add it to Home Assistant, you can get it from your Loxone setup by visit the following site with your prefered browser:

```
http://{ip-address-of-your-loxone}:{port}/data/LoxAPP3.json

{ip-address-of-your-loxone} --> replace with the ip of your loxone 

{port} --> replace with your port (default: 80)
```
After entering your username and password you will see your LoxApp3.json. You can paste it in your prefered JSON editor/viewer (eg. https://jsonformatter.org/). 
In this file you can find all your uuid ids for all your devices.  


Here is a example of a Room Controller V2: 
```json
        "15beed5b-01ab-d81f-ffff403fb0c34b9e": {
            "name": "Intelligente Raumregelung",
            "type": "IRoomControllerV2",
            "uuidAction": "15beed5b-01ab-d81f-ffff403fb0c34b9e",
            "room": "13efd3e5-019d-8ad2-ffff403fb0c34b9e",
            "cat": "152c22de-0338-94b5-ffff403fb0c34b9e",
            "defaultRating": 2,
            "isFavorite": false,
            "isSecured": false,
            "details": {
                "timerModes": [
                    {
                        "name": "Anwesend",
                        "description": "Komfortbetrieb",
                        "id": 1
                    },
                    {
                        "name": "Abwesend",
                        "description": "Sparbetrieb",
                        "id": 0
                    },
                    {
                        "name": "Aus",
                        "description": "Geb\u00e4udeschutz",
                        "id": 2
                    }
                ],
                "format": "%.1f\u00b0",
                "connectedInputs": 0
            },
            "states": {
                "tempActual": "15beed5b-01ab-d7f7-ffff2b06d5b9c660",
                "tempTarget": "15beed5b-01ab-d81d-ffff2b06d5b9c660",
                "comfortTemperature": "15beed5b-01ab-d7ff-ffff2b06d5b9c660",
                "comfortTolerance": "15beed5b-01ab-d800-ffff2b06d5b9c660",
                "absentMinOffset": "15beed5b-01ab-d801-ffff2b06d5b9c660",
                "absentMaxOffset": "15beed5b-01ab-d802-ffff2b06d5b9c660",
                "frostProtectTemperature": "15beed5b-01ab-d803-ffff2b06d5b9c660",
                "heatProtectTemperature": "15beed5b-01ab-d804-ffff2b06d5b9c660",
                "activeMode": "15beed5b-01ab-d7f1-ffff2b06d5b9c660",
                "comfortTemperatureOffset": "15beed5b-01ab-d7ec-ffff2b06d5b9c660",
                "overrideEntries": "15beed5b-01ab-d7ed-ffff2b06d5b9c660",
                "prepareState": "15beed5b-01ab-d7ee-ffff2b06d5b9c660",
                "useOutdoor": "15beed5b-01ab-d7ef-ffff2b06d5b9c660",
                "operatingMode": "15beed5b-01ab-d7f2-ffff2b06d5b9c660",
                "overrideReason": "15beed5b-01ab-d7f4-ffff2b06d5b9c660",
                "openWindow": "15beed5b-01ab-d7f8-ffff2b06d5b9c660",
                "modeList": "15beed5b-01ab-d7f3-ffff2b06d5b9c660"
            },
            "subControls": {
                "15beed5b-01ab-d7eb-ffff2b06d5b9c660": {
                    "name": "Heating and Cooling",
                    "type": "IRCV2Daytimer",
                    "uuidAction": "15beed5b-01ab-d7eb-ffff2b06d5b9c660",
                    "defaultRating": 0,
                    "isFavorite": false,
                    "isSecured": false,
                    "details": {
                        "analog": true,
                        "format": "%.1f\u00b0"
                    },
                    "states": {
                        "entriesAndDefaultValue": "15beed5b-01ab-d7eb-ffff2b06d5b9c660",
                        "mode": "15beed5b-01ab-d81e-ffff2b06d5b9c660",
                        "modeList": "15beed5b-01ab-d7f3-ffff2b06d5b9c660",
                        "value": "15beed5b-01ab-d7f1-ffff2b06d5b9c660"
                    }
                }
            }
        },
```
