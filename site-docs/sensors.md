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
PyLoxone recognizes door and window contacts by name, including German
compounds such as `Haustür` and `Fensterkontakt`. If the name does not
identify the contact, PyLoxone checks its Loxone category. Built-in keywords
use word boundaries so that `Outdoor Light` does not match `door`.

To override automatic matching, add an [Own keywords rule](sensor-device-classes.md#own-keywords),
such as `keller/kontakt=window` to match a control name or category with
`kontakt` in the room `Keller`. Rules can use wildcards and are tried in
order. The first matching contact rule wins.

Home Assistant uses `on` for open and `off` for closed. For a recognized
contact, PyLoxone reverses the value if the configured Loxone **On** text
means closed, such as `Closed`, `Zu`, `Geschlossen`, `Fermé`, or `Zavřeno`.
For example, the `Fenster Kontakt` in [issue #152](https://github.com/JoDehli/PyLoxone/issues/152)
sends `1` for `Geschlossen`. Home Assistant reports that value as `off`
(closed).

After upgrading, review automations and template sensors that already
compensate for the original polarity of these contacts.
