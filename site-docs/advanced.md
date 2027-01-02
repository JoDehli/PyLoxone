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

The log of a presence detector, a burglar alarm or a fire/water alarm has only `ts` and `what`. The Miniserver sends its times as local time, without a time zone. If Home Assistant and the Miniserver are in different time zones, entries from before the last change to or from daylight saving time can be an hour off.

If the control has no log, `entries` is empty. The service fails with an error if the Miniserver is not connected, does not answer, or rejects the request.

Not every control has a log. The entities of those that do have the attribute `history_max_entries`: the most entries the Miniserver keeps, not how many there are now.

## Values of an energy flow monitor

The service `loxone.get_energy_flow` asks the Miniserver for values that the sensor of an energy flow monitor (`EFM`) does not have: totals per period, the storage level and the values of nodes inside groups. Specify the monitor with `device` or `uuid`.

- `period`: `actual` (default, the power now), `day`, `week`, `month`, `year` or `lifetime`.
- `nodes`: the UUIDs of the nodes you want, from the `nodes` attribute of the sensor. By default the top-level nodes.

```yaml
action: loxone.get_energy_flow
data:
  device: sensor.energy_flow
  period: day
response_variable: flow
```

The answer has the `period`, the `unit`, the `values` of the whole monitor and the values per node UUID in `nodes`. Names and signs are those of the Miniserver, for example `Import` and `Export` in `values`, and `total`, `totalNeg` and `storage` (the storage level, not in `unit`) for a node.

Two things seen on a real Miniserver (firmware 17.3.12.11):

- The rest node has a live value in the sensor, but the Miniserver leaves it out of the answer, even if you ask only for that node.
- Without a storage, `Discharge` is not 0 but the same as `Import`. Use `Charge` and `Discharge` only if the monitor has a storage.

The request goes to the Miniserver over HTTP, separate from the normal connection. Ask only when you need the values. The service fails with an error if the Miniserver is not connected, does not answer, or rejects the request.

## Note of a control

The service `loxone.get_control_notes` returns the note (help text) entered for a control in Loxone. Specify the control with `device` or `uuid`, as for the activity log. The answer is `notes`, which is empty if the control has none.

```yaml
action: loxone.get_control_notes
data:
  device: light.living_room
response_variable: note
```

## Icon of a control

If a control has been given an icon of its own in Loxone Config, its entities have the attribute `loxone_icon` with the name of the file on the Miniserver, for example `IconsFilled/house.svg`. A "Status" block has the icon of its current state. Home Assistant itself does not show the icon; a dashboard card can use the attribute.

The action `loxone.get_icon` returns the picture for such an entity:

```yaml
action: loxone.get_icon
data:
  device: switch.living_room
response_variable: icon
```

The answer has the `content_type` (`image/svg+xml`, `image/png` or `image/jpeg`) and the file as `content`, in base64. PyLoxone loads each icon once and keeps it until the integration is reloaded. An uploaded SVG is passed on unchanged and could contain a script. A card can safely show it as an image or a CSS mask. A card that inserts the SVG into the page must clean it first, for example with [DOMPurify](https://github.com/cure53/DOMPurify), as the Loxone app does.

The action fails with an error if the entity has no `loxone_icon`, or if the Miniserver is not connected or does not have the file.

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

## Presence on or off for a time

`loxone.activate_presence` turns the presence of a `PresenceDetector` on for a `duration`, also while it is deactivated, and `loxone.deactivate_presence` turns it off, whatever the sensors detect. `loxone.set_presence_overrun_time` sets how long presence stays on after the last detection. It fails when that time is set by the logic in Loxone Config.

```yaml
action: loxone.deactivate_presence
target:
  entity_id: binary_sensor.living_room
data:
  duration: "01:30:00"
```

## Ventilation

The functions in this section are not tested on a real Miniserver yet.

In Home Assistant, a speed or preset of a `Ventilation` applies for one hour. `loxone.start_ventilation_timer` sets them for a time of your choice. Without `percentage` the current speed stays, or 30% if the fan is off; `percentage: 0` switches the ventilation off for this time. Without `preset_mode` the current mode stays. The preset `Auto` ends the timer early.

```yaml
action: loxone.start_ventilation_timer
target:
  entity_id: fan.ventilation
data:
  duration: "00:30:00"
  percentage: 80
```

The action fails while the ventilation is stopped by the logic in Loxone or by frost protection. The Loxone app does not start a timer then either.

An attribute is missing if the Miniserver does not have the value:

- `ventilation_reason`: why the ventilation runs as it does: `basic`, `humidity`, `temperature`, `air_quality`, `stopped`, `window_open`, `turbo`, `manual` (a timer runs), `exhaust`, `fall_asleep` or `frost_protection`
- `timer_until`: when the timer ends, empty without a timer
- `stopped_by`: the name of the logic that stopped the ventilation, otherwise empty

## Wallbox

The functions in this section are not tested on a real Miniserver yet.

The switch *Charging allowed* of a `Wallbox2` is enough to show and control the whole wallbox, for example in a card. Its actions do the same as the entities *Charging mode* and *Manual limit*, and its attributes include what the other entities show.

`loxone.set_wallbox_mode` sets the charging mode; `mode` is its name or ID. `loxone.set_wallbox_limit` sets the charging limit in kW (`limit`) and changes to the manual mode. It refuses a value outside the range the wallbox allows. `loxone.set_wallbox_unplug_mode` sets the charging mode the wallbox changes to when the vehicle is unplugged. `mode` is the name or ID of a charging mode that has a name in Loxone, or `0` to keep the current mode. The manual mode is not possible.

```yaml
action: loxone.set_wallbox_unplug_mode
target:
  entity_id: switch.wallbox_charging_allowed
data:
  mode: "Eco"
```

The switch *Charging allowed* has these attributes. One is missing if the Miniserver does not have the value, or if the input it needs is not connected in Loxone:

| Attribute | Meaning |
|---|---|
| `vehicle_connected`, `charging`, `phase_switching` | The same as the binary sensors |
| `mode`, `mode_id`, `modes` | Current charging mode, and the names of all modes by ID |
| `limit`, `min_limit`, `max_limit` | Limit in force and the range the wallbox allows, in kW. While charging is not allowed, `limit` is 0, not the limit that was set. |
| `charging_power`, `meter_reading` | Current power and meter reading, in `power_unit` and `energy_unit` |
| `session_connected_at`, `session_disconnected_at` | When the vehicle was connected and disconnected |
| `session_started_at` | When charging was last enabled |
| `session_energy`, `session_power`, `session_price` | Charged energy, power and cost of this session |
| `session_user` | ID of the Loxone user |
| `session_approved_by`, `session_vehicle`, `session_requested_energy`, `state_of_charge` | External service that approved the session, ID of the vehicle, requested energy and charge of the battery. Only if the Miniserver sends them. |
| `price_per_kwh`, `price_per_hour` | Prices, empty if there is none |
| `currency` | Currency of the prices and the cost, as set in Loxone |
| `unplug_mode`, `unplug_mode_id` | Mode after unplugging; ID `0` without a name keeps the current mode |
| `unplug_modes` | The modes that `loxone.set_wallbox_unplug_mode` accepts, by ID; `0` is always possible too |
| `load_shedding` | `none`, `paused` or `reduced` |
| `temporary_limitation` | Limit set by the grid operator: `none`, `blocked`, `reduced`, `increased` or `start_delayed` |
| `limited_by` | What a Wallbox Manager limits the power by: `eco`, `line_protection`, `parent_line_protection`, `max_total_power` |
| `priority`, `managed` | Whether the wallbox has priority, and whether a Wallbox Manager controls it |
| `allowed_by_logic` | Whether the input *Allow charging* is connected in Loxone. The logic may then override the switch. |

All entities of a wallbox have the attribute `state_key`, the name of the Loxone state they show.

The power, the meter reading and the energy, power and cost of the session are not in the history of Home Assistant, because they change all the time. For a history or the energy dashboard, create a template sensor:

```yaml
template:
  - sensor:
      - name: Wallbox energy
        unique_id: wallbox_energy
        device_class: energy
        state_class: total_increasing
        unit_of_measurement: kWh
        state: "{{ state_attr('switch.wallbox_charging_allowed', 'meter_reading') }}"
        availability: "{{ state_attr('switch.wallbox_charging_allowed', 'meter_reading') is not none }}"
```

## Burglar alarm

The functions in this section are not tested on a real Miniserver yet.

`loxone.alarm_acknowledge` acknowledges the alarm of an `Alarm`. `loxone.alarm_arm_now` arms it at once, without the delay set in Loxone; with `motion_detection: false` it does not react to motion. `loxone.alarm_set_motion_detection` switches motion detection on or off (`enabled`) without arming or disarming. If the alarm is protected by a visualization password, give it as `code` or set a default code in the options of the entity.

```yaml
action: loxone.alarm_arm_now
target:
  entity_id: alarm_control_panel.home
data:
  motion_detection: false
```

The state is `pending` when an armed alarm was triggered but its first alarm level has not started yet, and `triggered` from the first level on.

The entity has these attributes, as far as the control has the values:

- `alarm_level` and `next_alarm_level`: `none`, `silent`, `acoustic`, `optical`, `internal`, `external` or `remote`
- `alarm_started`: when the alarm started. The Miniserver sends its local time; it is read in the time zone of Home Assistant.
- `triggered_by`: the last two triggers since the alarm started, oldest first. `loxone.get_control_history` returns the [whole log](#activity-log-of-a-control).
- `motion_detection`: whether motion detection is on
- `motion_detection_available`: whether a presence detector is connected to the alarm in Loxone

The central object for burglar alarms (`CentralAlarm`) is one alarm panel for all its members. It can arm (away) and disarm; `loxone.alarm_acknowledge` and `loxone.alarm_arm_now` also work on all members. It cannot arm without motion detection or switch it, use the single alarms for that. If one member needs a visualization password, give it as `code`.

It is `triggered`, `pending` or `arming` as soon as one member is, and `disarmed` only if all members are. If only some members are armed, it is `armed_custom_bypass`. The attribute `members` lists the members and their state.

## Fire and water alarm

The `binary_sensor` of a `SmokeAlarm` has [actions](actions.md#fire-and-water-alarm) to acknowledge and mute an alarm, for the service mode and for a test alarm. The actions and the attributes below are not yet checked on a real Miniserver.

!!! warning
    `loxone.smoke_alarm_start_test` can set off the real sirens and everything else connected to the alarm. It is not known yet whether the binary sensor turns on during a test alarm, so your automations in Home Assistant may run, too. They can check the attribute `test_alarm`. To end the test alarm, use `loxone.smoke_alarm_acknowledge`.

```yaml
action: loxone.smoke_alarm_start_service_mode
target:
  entity_id: binary_sensor.fire_alarm
data:
  duration: "01:30:00"
```

A service mode without end is deliberately not offered, because it could be forgotten. If the block needs a visualization password, these actions do not work, as they send no password. Use `loxone.event_secured_websocket_command` instead.

An attribute is missing if the Miniserver does not have the value:

| Attribute | Meaning |
|---|---|
| `next_alarm_level` | `none`, `silent`, `acoustic`, `optical`, `internal`, `external` or `remote` |
| `alarm_started` | When the alarm started, empty without an alarm. Read in the time zone of Home Assistant. |
| `triggered_by` | The last two entries of the log since the alarm started, oldest first. `loxone.get_control_history` returns the whole log. |
| `acoustic_alarm`, `test_alarm` | Whether the acoustic alarm or a test alarm is active |
| `signals_off` | Whether the alarm signals are off because the alarm was acknowledged |
| `service_mode` | Whether the service mode is active |
| `service_mode_until` | When the service mode ends, empty if it is off or has no end. Calculated from the remaining time, so it can be a few seconds off. |

## Changes in Loxone

When you save in Loxone Config or change something with the Loxone app, the Miniserver closes the connection. The integration connects again, notices the change and reloads itself. The entities of this Miniserver are `unavailable` until that is done. Changes that do not matter here, such as favourites, do not cause a reload. Blinds are `unknown` for a moment after a reload, see also [the note on closed covers](#automations-for-closed-covers-after-a-restart).

| Change in Loxone | In Home Assistant |
|---|---|
| New control | Appears with its device. |
| Control renamed | The device and its entities get the new name. Names you gave yourself and the entity IDs stay. |
| Control moved to another room | The device moves to the area of the new room, if it was still in the area of the old one. An area you chose yourself stays. |
| Room renamed | The attribute `room` changes, the area keeps its name. |
| Control removed | Its entities are `unavailable`. A repair issue under **Settings → System → Repairs** lists the devices, so you can delete them. Nothing is deleted automatically: a control is also missing if the Loxone user may no longer see it. |

A move to another room is only noticed while Home Assistant is running.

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

PyLoxone creates a `number` entity for this control, so you usually do not need this. The example shows how to do the same by hand.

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
