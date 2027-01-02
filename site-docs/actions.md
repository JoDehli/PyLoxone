# Actions

All actions of the integration, by topic. You find them in Home Assistant under **Settings → Developer tools → Actions**, with a form for the fields, and you can use them in automations, scripts and dashboards.

Fields in **bold** are required. If nothing else is stated, choose the entity as the target:

```yaml
action: loxone.select_mood
target:
  entity_id: light.living_room
data:
  mood_id: 777
```

## Lighting

For the `light` entity of a `LightControllerV2`. The IDs of the moods are in the attribute `moods`, the keys of the circuits (such as `AI2`) in the attribute `circuits`. The actions for colours also take `masterColor` as the circuit, for the master colour.

### Moods

| Action | What it does | Fields |
|---|---|---|
| `loxone.select_mood` | Activates one mood and deactivates the others | **`mood_id`** |
| `loxone.add_mood` | Mixes a mood into the active ones | **`mood_id`** |
| `loxone.remove_mood` | Takes a mood out of the active ones, the others stay | **`mood_id`** |
| `loxone.next_mood`, `loxone.previous_mood` | Changes to the next or previous mood. Not yet checked on a Miniserver. | – |
| `loxone.set_next_mood` | Sets whether "next mood" steps through this mood | **`mood_id`**, **`enabled`** |
| `loxone.create_mood` | Saves the light as it is now as a new mood | **`name`** |
| `loxone.save_mood` | Overwrites a mood with the light as it is now | **`mood_id`** |
| `loxone.rename_mood` | Renames a mood. Not yet checked on a Miniserver. | **`mood_id`**, **`name`** |
| `loxone.move_mood` | Moves a mood to another position in the list, counted from 0 | **`mood_id`**, **`position`** |
| `loxone.delete_mood` | Deletes a mood. Static moods cannot be deleted. | **`mood_id`** |

### Circuits and brightness

| Action | What it does | Fields |
|---|---|---|
| `loxone.set_master_brightness` | Sets the master brightness in percent | **`brightness`** |
| `loxone.set_circuit` | Switches a circuit on or off, or sets the brightness of a dimmer in percent. A dimmer can only be switched off with `on`. | **`circuit`**, `on`, `brightness` |
| `loxone.rename_circuit` | Renames a circuit | **`circuit`**, **`name`** |
| `loxone.set_presence_detection` | Sets whether the light controller reacts to its presence and motion detectors | **`enabled`** |

### Colours

| Action | What it does | Fields |
|---|---|---|
| `loxone.set_color` | Sets a colour (hue and saturation) or a white tone (Kelvin) | **`circuit`**, `hue`, `saturation`, `color_temp_kelvin`, `brightness` |
| `loxone.set_color_sequence` | Cycles through at least two colours such as `hsv(313,86,100)` or `temp(82,4586)`, with `interval` seconds between them | **`circuit`**, **`interval`**, **`colors`** |
| `loxone.start_daylight` | Lets the white tone follow the daylight. To stop it, set a colour or white tone. | **`circuit`**, `brightness` |
| `loxone.set_daylight_config` | Sets when the daylight control runs (`sun` or `custom`) and its colour temperatures. At least one field is needed. | `mode`, `from_minutes`, `until_minutes`, `min_temp`, `max_temp` |
| `loxone.set_favorite_color` | Stores a colour as a favourite. The favourites cannot be read from the Miniserver. | **`circuit`**, **`slot`**, **`color`** |
| `loxone.remove_favorite_color` | Removes a favourite | **`circuit`**, **`slot`** |

## Blinds, windows and gates

For `cover` entities. The sun automation and shading actions also work on the central object for blinds, for all its members.

| Action | What it does | Fields |
|---|---|---|
| `loxone.enable_sun_automation`, `loxone.disable_sun_automation` | Turns the sun automation of a blind on or off | – |
| `loxone.quick_shade` | Moves a blind to its shading position, which Loxone chooses | – |
| `loxone.step_cover` | Moves a blind or window a short step, see [Moving a blind or window step by step](advanced.md#moving-a-blind-or-window-step-by-step) | **`direction`**, `action` |
| `loxone.window_slightly_open` | Moves a window to its partially open (ventilation) position | – |
| `loxone.gate_partially_open` | Moves a gate to its partially open position. Needs Miniserver 14.2.6.12 or newer. | – |

## Room controller

For the `climate` entity of an `IRoomControllerV2`.

| Action | What it does | Fields |
|---|---|---|
| `loxone.set_operating_mode` | Sets the operating mode: `auto`, `heating`, `cooling` or `off` | **`mode`** |
| `loxone.set_temperature_mode` | Starts `comfort`, `eco` or `building_protection` until the given time. Only in an automatic operating mode. | **`mode`**, **`until`** |
| `loxone.set_temporary_temperature` | Holds a temperature for a while, see [Temporary temperature for a chosen time](setup.md#temporary-temperature-for-a-chosen-time) | **`temperature`**, `duration` |
| `loxone.set_fixed_setpoint` | Holds a temperature until the given time. Without `until` it is unlimited and switches to the manual operating mode. | **`temperature`**, `until` |
| `loxone.step_temperature` | Raises or lowers the target temperature by a step, for example `0.5` or `-0.5` | **`step`** |
| `loxone.set_override_end` | Gives the running override a new end | **`until`** |
| `loxone.return_to_schedule` | Ends the running override, or leaves the manual operating mode | – |
| `loxone.set_temperature_setting` | Changes a stored temperature: `comfort_heating`, `comfort_cooling`, `eco_heating_offset`, `eco_cooling_offset`, `frost_protection` or `heat_protection`. For the eco settings, `value` is the offset from the comfort temperature, at least 0.5. | **`setting`**, **`value`** |
| `loxone.set_schedule`, `loxone.set_schedule_modes` | Changes the schedule, see [Heating and cooling schedule](setup.md#heating-and-cooling-schedule) | **`days`** or **`modes`** |

```yaml
action: loxone.set_temperature_mode
target:
  entity_id: climate.kitchen
data:
  mode: comfort
  until: "2027-01-09 22:00:00"
```

## Ventilation

For the `fan` entity of a `Ventilation`, see [Ventilation](advanced.md#ventilation). Not tested on a real Miniserver yet.

| Action | What it does | Fields |
|---|---|---|
| `loxone.start_ventilation_timer` | Sets speed and mode for a time of your choice | **`duration`**, `percentage`, `preset_mode` |

## Heating and cooling of the house

For the `sensor` entity of a `ClimateControllerUS`, see [Heating diagnostics](sensors.md#heating-diagnostics).

| Action | What it does | Fields |
|---|---|---|
| `loxone.set_climate_controller_mode` | Sets the operating mode: `auto`, `heating`, `cooling` or `off` | **`mode`** |
| `loxone.start_climate_controller_mode_timer` | Sets the operating mode until the given time | **`mode`**, **`until`**, **`mode_after`** |
| `loxone.stop_climate_controller_mode_timer` | Ends the mode timer | **`mode_after`** |
| `loxone.set_outdoor_temperature_limits` | Sets the outdoor temperatures at which cooling or heating stops. At least one field is needed. | `minimum_cooling`, `maximum_heating` |

## Presence

For the `binary_sensor` entity of a `PresenceDetector`, see [Presence on or off for a time](advanced.md#presence-on-or-off-for-a-time).

| Action | What it does | Fields |
|---|---|---|
| `loxone.activate_presence`, `loxone.deactivate_presence` | Turns presence on or off for a while | **`duration`** |
| `loxone.set_presence_overrun_time` | Sets how long presence stays on after the last detection | **`duration`** |

## Wallbox

For the `switch` entity of a `Wallbox2`, see [Wallbox](advanced.md#wallbox). Not tested on a real Miniserver yet.

| Action | What it does | Fields |
|---|---|---|
| `loxone.set_wallbox_mode` | Sets the charging mode | **`mode`** |
| `loxone.set_wallbox_limit` | Sets the charging limit in kW and changes to the manual mode | **`limit`** |
| `loxone.set_wallbox_unplug_mode` | Sets the charging mode for when the vehicle is unplugged | **`mode`** |

## Burglar alarm

For the `alarm_control_panel` entity of an `Alarm`, see [Burglar alarm](advanced.md#burglar-alarm). Acknowledging and arming at once also work on the central object (`CentralAlarm`). Not tested on a real Miniserver yet: acknowledging and the central object.

| Action | What it does | Fields |
|---|---|---|
| `loxone.alarm_acknowledge` | Acknowledges the alarm | `code` |
| `loxone.alarm_arm_now` | Arms at once, without the delay set in Loxone. `motion_detection` is on by default. | `motion_detection`, `code` |
| `loxone.alarm_set_motion_detection` | Switches motion detection on or off, without arming or disarming | **`enabled`**, `code` |

An alarm that is protected by a visualization password needs it as `code`, unless a default code is set in the options of the entity.

## Fire and water alarm

For the `binary_sensor` entity of a `SmokeAlarm`, see [Fire and water alarm](advanced.md#fire-and-water-alarm). These actions are not yet checked on a real Miniserver.

| Action | What it does | Fields |
|---|---|---|
| `loxone.smoke_alarm_acknowledge` | Acknowledges the alarm. Also ends a test alarm. | – |
| `loxone.smoke_alarm_mute` | Mutes the siren | – |
| `loxone.smoke_alarm_start_service_mode` | Starts the service mode for 1 minute to 23 hours and 59 minutes | **`duration`** |
| `loxone.smoke_alarm_stop_service_mode` | Ends the service mode | – |
| `loxone.smoke_alarm_start_test` | Starts a test alarm. **Warning:** this can set off the real sirens and your automations. Needs Miniserver 10.3 or newer. | – |

These actions send no password, so they do not work if the block needs a visualization password. Use `loxone.event_secured_websocket_command` instead.

## Schedule, alarm clock, maintenance counter and spot price

For the `sensor` entity of a `Daytimer`, see [Schedule (Daytimer)](sensors.md#schedule-daytimer), of an `AlarmClock`, see [Alarm clock](sensors.md#alarm-clock), of an `Hourcounter`, see [Maintenance counter](sensors.md#maintenance-counter), or of a `SpotPriceOptimizer`, see [Spot price optimizer](sensors.md#spot-price-optimizer).

| Action | What it does | Fields |
|---|---|---|
| `loxone.daytimer_start_override` | Overrides the output for a while | **`value`**, **`duration`** |
| `loxone.daytimer_stop_override` | Stops the override | – |
| `loxone.daytimer_activate` | Confirms the current entry, if it needs activation | – |
| `loxone.daytimer_set_schedule` | Replaces the entries of the operating modes you give | **`days`** |
| `loxone.alarm_clock_snooze`, `loxone.alarm_clock_dismiss` | Snoozes the ringing alarm, or dismisses the current one | – |
| `loxone.alarm_clock_set_entry` | Changes an existing alarm | **`entry`**, `active`, `time`, `name`, `modes`, `daily` |
| `loxone.alarm_clock_set_options` | Changes the durations and the wake sound | `ring_duration`, `prepare_duration`, `snooze_duration`, `wake_sound`, `wake_volume`, `wake_volume_rising` |
| `loxone.reset_maintenance_counter` | Marks the maintenance as done and starts its interval again | – |
| `loxone.start_price_cycle` | Turns the output on in the cheapest hours of a period | `demand`, `period` |
| `loxone.cancel_price_cycle` | Stops this automation | – |

## Information about a control

These actions return data, so they need a `response_variable` in a script or automation. They have no target. Give the entity as `device`; all except `loxone.get_icon` also take a `uuid` instead.

| Action | What it returns | Further fields |
|---|---|---|
| `loxone.get_control_history` | The [activity log](advanced.md#activity-log-of-a-control) | – |
| `loxone.get_control_notes` | The [note](advanced.md#note-of-a-control) entered in Loxone | – |
| `loxone.get_icon` | The [icon](advanced.md#icon-of-a-control) given in Loxone Config | – |
| `loxone.get_energy_flow` | The [values of an energy flow monitor](advanced.md#values-of-an-energy-flow-monitor) | `period`, `nodes` |
| `loxone.get_price_forecast` | The [prices to come](sensors.md#spot-price-optimizer) of a spot price optimizer | `demand`, `period` |

## Commands, areas and maintenance

These actions have no target.

| Action | What it does | Fields |
|---|---|---|
| `loxone.event_websocket_command` | Sends a command to a control, see [Websocket direct command service](advanced.md#websocket-direct-command-service) | `device` or `uuid`, `value` |
| `loxone.event_secured_websocket_command` | The same for a control with a visualization password | `device` or `uuid`, `value`, `code` |
| `loxone.sync_areas` | Assigns the Loxone devices and entities to the areas named like their room in Loxone. Areas that are already assigned stay. | `create_areas` |
| `loxone.reload` | Reloads the integration and reads all states again | – |
| `loxone.refresh_token` | Renews the login token of a Miniserver now. This normally happens by itself, see [Token storage](setup.md#token-storage). | **`config_entry_id`** |
