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
| `illuminance` | Unit: lx, Lx, lux |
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

## Room controller diagnostics

The `IRoomControllerV2` climate entity includes additional read-only
diagnostics when reported by the Miniserver:

- `effective_target_temperature`: the native current target (`tempTarget`),
  independently of the Home Assistant target or target range.
- `comfort_temperature_offset`, `comfort_tolerance`, and
  `excess_energy_temp_offset`: room temperature adjustments and tolerance,
  in native Miniserver temperature units, like the existing temperature
  settings.
- `temperature_boundary_info`: native information code (0 insufficient
  data, 1 available, 2 no data); `capabilities`: native capability bitmask.
- `shading_heat_temperature`, `shading_cool_temperature`, and
  `shading_output`: the two shading thresholds and the current output value.
- `fan`, `vent_mode`, and `air_device_state`: native fan and ventilation
  values when the room controller has them.
- `override_reason`, `active`, and `use_outdoor`: native codes, including
  zero when reported.
- `open_window`: reported window state.
- `override_entries`: current override entries, including reason, level,
  severity, source and timer flag when provided. Start and end are UTC
  ISO timestamps; zero timestamps are null. An empty list means no
  entries; an unavailable or unreadable list is omitted. Existing
  `override_until` retains its local-time representation.

The existing `absent_min_offset` and `absent_max_offset` are the economy
temperature offsets. Outdoor temperature readings are available from the
source or weather integration, so the room entity does not duplicate them.

The diagnostics do not change the standard climate state, its commands
or target/range semantics. See the [Loxone structure-file specification](https://www.loxone.com/enen/wp-content/uploads/sites/3/2026/04/1700_Structure-File.pdf)
(pp. 73–76).
