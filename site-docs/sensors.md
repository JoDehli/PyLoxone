# Sensors

How the integration decides the device class of a sensor and how to override it.

## Sensor Device Class Detection

Sensors (InfoOnlyAnalog, Meter) are automatically classified based on their unit and Loxone category/name. The following device classes are detected:

| Device class | Detected by |
|---|---|
| `temperature` | Unit: °C, °F |
| `humidity` | Unit: % **and** category or name contains "humidity", "vlhkost", "feucht", or "humidité" |
| `battery` | Unit: % **and** name contains "batt", "akku", or "battery" |
| `energy` | Unit: kWh, Wh, MWh |
| `power` | Unit: W, kW |
| `volume_flow_rate` | Unit: L/h, L/min |
| `water` | Unit: L |
| `illuminance` | Unit: lx, Lx, lux (always shown as lx) |
| `carbon_dioxide` | Unit: ppm |
| `wind_speed` | Unit: km/h |

Sensors with `%` unit that don't match any keyword are left without a device class.

### Overriding the detected device class

If the automatic detection assigns the wrong device class (or you want to set one for an unclassified sensor), use Home Assistant's built-in [entity customization](https://www.home-assistant.io/docs/configuration/customizing-devices/) in `configuration.yaml`:

```yaml
homeassistant:
  customize:
    sensor.my_percentage_sensor:
      device_class: battery
  customize_glob:
    sensor.*humidity*:
      device_class: humidity
```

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
