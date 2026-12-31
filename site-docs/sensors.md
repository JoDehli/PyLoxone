# Sensors

What the sensors of the integration show, beyond their plain value.

## Device classes

The device class of a sensor is detected from its unit, name and Loxone category. You can add your own keywords for sensors that are not recognized, see [Sensor device classes](sensor-device-classes.md).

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

Two actions change the controller:

```yaml
action: loxone.set_climate_controller_mode
target:
  entity_id: sensor.hvac_controller
data:
  mode: heating   # off, auto, heating or cooling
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
alarm, or `unknown` if there is none. It follows Loxone's documentation and is
not tested on a Miniserver yet. The attributes show:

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

## Opening contacts

Loxone exposes some opening contacts as generic `InfoOnlyDigital` controls.
**Automatically interpret Loxone Open/Closed labels** is enabled by default
for new PyLoxone entries and starts off for existing entries after upgrade.
The setting applies to one Miniserver. Find it under **PyLoxone → Configure →
Sensor device classes**.

Automatic classification requires a recognizable contact name and a complete
Loxone Open/Closed label pair. It recognizes names such as `Fenster Kontakt`,
`Haustür`, and `Garage Door`. A contact category alone is insufficient.
An [Own keywords rule](sensor-device-classes.md#own-keywords) such as
`keller/kontakt=window` can select an opening class using the Loxone name,
category, or room, even while automatic detection is off. Rules can use
wildcards and the first matching contact rule takes precedence.

After editing the labels in Loxone Config, upload the configuration to the
Miniserver and reload its PyLoxone entry. The existing entity uses the new
labels and keeps its ID. Until a recognized pair is available, a contact
without an explicit rule remains a generic binary sensor.

Home Assistant uses `on` for open and `off` for closed. Loxone's configured
**On** and **Off** labels describe the meanings of raw `1` and `0`. For a
recognized opening contact, PyLoxone reverses the value only when **On**
means closed and **Off** means open. Labels are matched case-insensitively
in Czech, English, French, and German.

For example, the `Fenster Kontakt` in [issue #152](https://github.com/JoDehli/PyLoxone/issues/152)
uses `Geschlossen` for **On** and `Offen` for **Off**. A raw `1` becomes
`off` (closed) and a raw `0` becomes `on` (open). Missing or unrecognized
labels leave the raw polarity in use.

Before enabling automatic interpretation or adding a contact rule on an
existing installation, review automations and templates that already
compensate for the original polarity. For example, a template that flips
the source state will flip it a second time after PyLoxone corrects it.
