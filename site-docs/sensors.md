# Sensors

What the sensors of the integration show, beyond their plain value.

## Device classes

The device class of a sensor is detected from its unit, name and Loxone category. You can add your own keywords for sensors that are not recognized, see [Sensor device classes](sensor-device-classes.md).

## Door and window contacts

In Home Assistant, `on` of a door or window means open. Some contacts send 1 when they are closed, so they are shown the wrong way round. To correct them:

1. Open **Settings → Devices & Services → PyLoxone → Configure**.
2. Open **Door and window contacts**. Under **Invert Open/Closed state**, select the contacts that send 1 when closed. The list shows every digital input (`InfoOnlyDigital`) with its room and the Loxone label for 1.

Only the chosen contacts are inverted. If a template or an automation already corrects one of them, change that first. To show a contact as a door, window, or garage door, open the entity settings and change **Show as**.

## Heating diagnostics

PyLoxone supports heating diagnostics on both `ClimateController` and
`ClimateControllerUS` when the Miniserver reports the corresponding native
states: `stage`, `currentStatus`, `demandHeat`, `demandCool`, and `threshold`.
Availability depends on the controller and firmware. Loxone's V17 structure
file lists these states under `ClimateControllerUS`.

The HVAC summary sensor exposes `stage` (0 off, 1 first stage, 2 second
stage) and `current_status` (the native status bitmask) as independent values.
`current_status_flags` decodes the status bitmask using the documented flag
names, such as `heating_stage_1` and `insufficient_heating_demand`. A zero
status yields an empty list. Unknown bits remain available in the raw
`current_status`. The `heat_demand` and `cool_demand` attributes count linked
rooms requesting heat or cooling.

The summary sensor also has these attributes, each only when the Miniserver
reports it:

| Attribute | Meaning |
|---|---|
| `operating_mode`, `mode` | `off`, `auto`, `heating` or `cooling`, and Loxone's number for it (0 to 3). A Heating and Cooling Controller reports -1 until a mode is set for the first time; `operating_mode` is then empty. |
| `heat_demand_percent`, `cool_demand_percent`, `threshold` | Demand of all linked rooms and switch-on threshold in percent, the same values as the diagnostic sensors below |
| `outdoor_temperature`, `outdoor_temperature_mode` | Outdoor temperature, and which one the controller uses: `not_used`, `average_past_48h`, `expected_average_48h` or `current` |
| `minimum_outdoor_temperature_cooling`, `maximum_outdoor_temperature_heating` | Limits of the **outdoor** temperature: no cooling below the first, no heating above the second |
| `protection_temperature` | Lowest value allowed for the cooling limit (HVAC Controller only) |
| `room_controllers` | Linked room controllers with `uuid`, `name` and `demand` (1 heating, -1 cooling, 0 none) |
| `service_mode`, `fan`, `emergency_heating` | Read-only |
| `mode_timer_until`, `fan_timer_until`, `emergency_heating_timer_until` | End of a running timer, or `unlimited` |
| `capabilities`, `connected_inputs`, `connected_parameters` | Loxone's bitmasks, unchanged |
| `controlled_by_logic` | Values set by logic in Loxone Config, which an action cannot change. |

These actions change the controller:

```yaml
action: loxone.set_climate_controller_mode
target:
  entity_id: sensor.hvac_controller
data:
  mode: heating   # off, auto, heating or cooling
```

To change the mode for a limited time, start a mode timer. The attribute
`mode_timer_until` shows its end:

```yaml
action: loxone.start_climate_controller_mode_timer
target:
  entity_id: sensor.hvac_controller
data:
  mode: "off"                     # while the timer runs
  until: "2027-01-09 14:00:00"
  mode_after: auto                # when it has ended
```

The Miniserver should change to `mode_after` itself, but not at once. In a test with
firmware 17.3.12.11 and no heating demand, the Heating and Cooling Controller
took about 10 seconds. The HVAC Controller still had the mode of the timer 80
seconds after the end, also when the timer was started in the Loxone app. Another
HVAC Controller with a heating demand changed within a second. If you need the
change at a certain time, use an automation that calls
`loxone.set_climate_controller_mode`.

```yaml
action: loxone.stop_climate_controller_mode_timer
target:
  entity_id: sensor.hvac_controller
data:
  mode_after: auto                # the mode from now on
```

```yaml
action: loxone.set_outdoor_temperature_limits
target:
  entity_id: sensor.hvac_controller
data:   # one or both
  minimum_cooling: 15
  maximum_heating: 18
```

The **Heating demand**, **Cooling demand**, and **Switch-on threshold**
diagnostic sensors are read-only percentages and disabled
by default. Enable them from the HVAC device's entity list in Home Assistant.
The two demand sensors support Home Assistant long-term statistics. The
threshold is a setting and has regular state history when Recorder includes
the sensor.

The `IRoomControllerV2` climate entity exposes `prepare_state` (-1 cooling
down, 0 idle, 1 heating up). Diagnostic attributes appear when their native
values are available. See the [Loxone structure file specification](https://www.loxone.com/enen/wp-content/uploads/sites/3/2026/04/1700_Structure-File.pdf)
for the status flags and controller state definitions.

## Schedule (Daytimer)

A Loxone Schedule block (`Daytimer`) is one sensor with its current output:
a number, or `on` / `off` for a digital one. The attributes show the operating
mode (`mode`, `mode_id`), a running override and its end (`override_active`,
`override_until`) and whether an entry waits for its activation
(`needs_activation`). A digital schedule also has the texts from Loxone Config
(`text_on`, `text_off`) and the one that applies now (`value_text`).

```yaml
action: loxone.daytimer_start_override
target:
  entity_id: sensor.heating_schedule
data:
  value: 21.5            # 0 or 1 for a digital schedule
  duration: "01:30:00"
```

A new override replaces the running one. `loxone.daytimer_stop_override` ends it early.
`loxone.daytimer_activate` confirms an entry that needs activation: its value
only applies after that.

The attribute `schedule` has the operating modes and their entries, as for a
[room controller](setup.md). It is not stored in the history. A digital
schedule is on during its entries, so they have no `value`:

```yaml
schedule:
  active_mode: 5
  modes: [{id: 3, name: Monday}, {id: 4, name: Tuesday}]   # and so on
  other_modes: [{id: 0, name: Holiday}]   # not used by this schedule
  default: {value: 0.0}   # outside the entries; empty for a digital schedule
  entries:                # from and to are minutes since midnight
    - {mode: 3, from: 360, to: 1320, value: 21.5}
    - {mode: 4, from: 360, to: 1320, value: 21.5, need_activate: true}
```

`loxone.daytimer_set_schedule` replaces all entries of the operating modes you
give and leaves the others as they are. An empty list of entries clears an
operating mode:

```yaml
action: loxone.daytimer_set_schedule
target:
  entity_id: sensor.heating_schedule
data:
  days:
    - mode: 3
      entries:
        - {from: 360, to: 1320, value: 21.5}   # no value for a digital schedule
```

Entries of one operating mode must not overlap. If the current entry needs
activation, the Miniserver may ask for it again after a change. The action ends
when the Miniserver reports the new schedule, and fails if it refuses it or does not
answer within 10 seconds. The Loxone user may need the right to change
operating times. Operating modes can't be added or removed, and the value
outside the entries can't be changed.

## Alarm clock

A Loxone alarm clock (`AlarmClock`) is one sensor with the time of the next
alarm, or `unknown` if there is none. It was tested on a Miniserver with firmware
17.3.12.11, except for the wake sound and volume, `confirmation_needed` and a
Touch Nightlight. The attributes show:

- `enabled`, `ringing` and `confirmation_needed`
- `next_entry` and `current_entry`: name of the next and the current alarm
- `ringing_until` and `snooze_until`: when the ringing or the snoozing ends
- `ring_duration`, `prepare_duration` and `snooze_duration` in seconds
- `wake_sound`, `wake_volume`, `wake_volume_rising` and the available `wake_sounds`
- `entries`: all alarms. An alarm rings on its operating modes (`modes`, 3 is
  Monday), an alarm of a Touch Nightlight has `daily` instead. `entries` and
  `wake_sounds` are not stored in the history.

```yaml
entries:
  - {id: "1", name: Workday, active: true, time: "06:30:00", modes: [3, 4, 5, 6, 7]}
```

`loxone.alarm_clock_snooze` and `loxone.alarm_clock_dismiss` act on the current
alarm. `loxone.alarm_clock_set_entry` changes an existing alarm; what you leave
out stays as it is:

```yaml
action: loxone.alarm_clock_set_entry
target:
  entity_id: sensor.bedroom_alarm
data:
  entry: "1"
  active: true
  time: "07:00:00"   # also: name, modes, daily
```

The action ends when the Miniserver reports the change, and fails if it refuses
it or does not answer within 10 seconds. Names can't contain `/` or `?`, as in
the Loxone app. Alarms can't be added or deleted.

`loxone.alarm_clock_set_options` changes the durations and the wake sound:

```yaml
action: loxone.alarm_clock_set_options
target:
  entity_id: sensor.bedroom_alarm
data:
  snooze_duration: "00:05:00"   # at least one minute
  wake_sound: Birds             # one of wake_sounds
  wake_volume: 40
```

It fails for a setting that is set by the logic in Loxone Config.

## Status monitor

A `StatusMonitor` block watches several inputs and gives each of them a status, for example "Open" or "Closed". The sensor shows the most important status that an input has now, by the priority set in Loxone Config. The attributes are:

| Attribute | Meaning |
|---|---|
| `summary` | The text of the Loxone app, for example `2 Open, 1 Tilted` |
| `counts` | Number of inputs per status |
| `inputs` | All inputs with `name`, `room`, `install_place` and `status`; not kept in the history |
| `undefined_count` | Number of inputs without a matching status |

The sensor is `unknown` if no input has a status with a name. The `status` of an input is `unconfigured` if the input is itself a status monitor that is not configured.

For example, the names of all open windows as a template:

```yaml
{{ state_attr('sensor.window_overview', 'inputs')
   | selectattr('status', 'eq', 'Open') | map(attribute='name') | join(', ') }}
```

Not tested on a real Miniserver yet.

## Maintenance counter

The `Hourcounter` sensor shows the total operating time. Its attributes show the maintenance:

| Attribute | Meaning |
|---|---|
| `active` | Whether the counter is running |
| `maintenance_due` | Whether the maintenance is due |
| `maintenance_interval` | Operating time between two maintenances, in seconds; 0 if none is set in Loxone |
| `maintenance_remaining` | Operating time until the next maintenance, in seconds |
| `maintenance_overdue` | How long the maintenance has been overdue, in seconds |

While the counter runs, the sensor is updated once a minute.

After the maintenance, start the interval again. The total operating time stays as it is:

```yaml
action: loxone.reset_maintenance_counter
target:
  entity_id: sensor.pump_maintenance
```

Not tested on a real Miniserver yet.

## Spot price optimizer

The `SpotPriceOptimizer` sensor shows the current price, in the unit set in Loxone. An automation turns the output of the block on in the cheapest hours of a period, for example in 3 of the next 12 hours. The attributes are:

| Attribute | Meaning |
|---|---|
| `active` | Whether the output is on now |
| `price_level` | `very_low`, `low`, `high` or `very_high`; empty if it is not known |
| `cycle_running` | Whether the automation runs |
| `cycle_from`, `cycle_until` | Since when and until when it runs |
| `demand`, `period`, `minimum_runtime` | How many hours the output is on, in which period, and for how long at a time at least, in hours |
| `maximum_price` | A price above it always counts as very high |
| `demand_by_logic`, `period_by_logic`, `minimum_runtime_by_logic` | Whether the logic in Loxone Config sets the value |
| `has_automation` | Whether something is connected to the output O in Loxone Config. Without it, the automation cannot be started. |
| `forecast_timestamp` | Changes when there are new prices |

Start the automation. Without `demand` or `period`, the value set in Loxone is used. The demand must be less than the period, and a value that the logic sets cannot be given:

```yaml
action: loxone.start_price_cycle
target:
  entity_id: sensor.spot_price
data:
  demand: 3
  period: 12
```

`loxone.cancel_price_cycle` stops it.

The prices to come are not attributes. The action `loxone.get_price_forecast` asks the Miniserver for them:

```yaml
action: loxone.get_price_forecast
data:
  device: sensor.spot_price
response_variable: forecast
```

The answer has the `unit` and the list `prices`, each with `start`, `end`, `price`, and `planned` if the automation will turn the output on then. With `demand` and `period`, the answer has only the cheapest prices; this needs Loxone Config 16.1.11.5 or newer.

Not tested on a real Miniserver yet.

## Room controller diagnostics

The `IRoomControllerV2` climate entity includes additional read-only
diagnostics when reported by the Miniserver:

- `effective_target_temperature`: the target the Miniserver currently
  controls to (`tempTarget`), also when Home Assistant shows a target range.
- `comfort_temperature_offset`: temporary change of the comfort temperature.
  The Miniserver resets it when the next scheduled comfort window ends.
- `excess_energy_temp_offset`: shift of the planned target requested by the
  heating or cooling source.
- `open_window`: reported window state.
- `override_entries`: current override entries, including reason, level,
  severity, source and timer flag when provided. Start and end are UTC
  ISO timestamps; zero timestamps are null. An empty list means no
  entries; an unavailable or unreadable list is omitted. It is not stored
  in the history. `override_until` keeps its local-time representation.

The existing `absent_min_offset` and `absent_max_offset` are the economy
temperature offsets. Outdoor temperature readings are available from the
source or weather integration, so the room entity does not duplicate them.

The diagnostics do not change the standard climate state, its commands
or target/range semantics. See the [Loxone structure-file specification](https://www.loxone.com/enen/wp-content/uploads/sites/3/2026/04/1700_Structure-File.pdf)
(pp. 73–76).

## States for automations

Home Assistant shows these states in your language. In automations, templates and the developer tools they have fixed names. Up to version 0.18.0 they were English texts; an automation that compares with an old value has to be changed.

**Override Reason** of the Intelligent Room Controller V2:

| Old state | New state |
|---|---|
| `None` | `none` |
| `Presence` | `presence` |
| `Window Open` | `window_open` |
| `Comfort Override` | `comfort_override` |
| `Eco Override` | `eco_override` |
| `Eco+ Override` | `eco_plus_override` |
| `Prepare State Heat Up` | `prepare_heat_up` |
| `Prepare State Cool Down` | `prepare_cool_down` |
| `Overridden by source` | `overridden_by_source` |
| `Cooling Forbidden` | `cooling_forbidden` |
| `Heating Forbidden` | `heating_forbidden` |
| `Manual` | `manual` |
| `No Cooling Available` | `no_cooling_available` |
| `No Heating Available` | `no_heating_available` |
| `Low request` | `low_request` |
| `Pause timer` | `pause_timer` |
| `Different mode` | `different_mode` |
| `Load shedding` | `load_shedding` |
| `Locked` | `locked` |
| `Device offline` | `device_offline` |
| `Different mode than central` | `different_mode_than_central` |
| `Air device inactive` | `air_device_inactive` |
| `Mode differs from AC central` | `mode_differs_from_ac_central` |
| `Mode differs from AC unit` | `mode_differs_from_ac_unit` |
| `Heating blocked by outdoor temperature limit` | `heating_outdoor_temperature_limit` |
| `Cooling blocked by outdoor temperature limit` | `cooling_outdoor_temperature_limit` |
| `Heating mode disabled` | `heating_mode_disabled` |
| `Cooling mode disabled` | `cooling_mode_disabled` |
| `AC silent mode` | `ac_silent_mode` |
| `Unknown (29)` | `unknown_29` (any number that is not in the list) |

**ClimateController, HVAC Controller:** `Heating (3)` is now `heating`, `Cooling (2)` is `cooling` and `Idle` is `idle`. The number of rooms is in the attributes `heat_demand` and `cool_demand`.

**Jalousie**, attribute `current_shade_mode`: `shading on` is now `shading_on`, and the blank value is `shading_off`.
