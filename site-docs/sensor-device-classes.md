# Sensor device classes

The device class tells Home Assistant what a sensor measures: humidity, pressure, gas and so on. It sets the icon and the units you can choose, and decides whether a sensor can be used in the energy dashboard.

PyLoxone sets it automatically where it can. If your sensors have names it does not know, [add your own keywords](#own-keywords): one rule can classify all of them at once.

## Automatic detection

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

`%` is used for many things, so Home Assistant can't tell humidity from battery by the unit alone. A `%` sensor without one of these keywords is left without a device class. [Your own keywords](#own-keywords) solve that.

## Own keywords

1. Open **Settings → Devices & Services → PyLoxone → Configure**.
2. Scroll down to **Sensor device classes** and enter your rules in **Own keywords**, one per line or separated by commas:

    ```text
    raumklima=humidity
    druck=pressure
    gaszähler=gas
    ```

3. Save. The integration reloads and applies the rules.

Each rule has the form `keyword=device_class`. Every sensor whose name or Loxone category contains the keyword gets the device class, if its unit fits.

### Examples

| Rule | Applies to | Result |
|---|---|---|
| `raumklima=humidity` | "Keller Raumklima" in % | Humidity |
| `bodenfeuchte=moisture` | "Bodenfeuchte Beet" in % | Moisture, instead of the detected humidity |
| `druck=pressure` | "Luftdruck Garten" in hPa | Pressure |
| `gaszähler=gas` | "Gaszähler" in m³ | Gas, as a rising meter reading |
| `windrichtung=wind_direction` | "Windrichtung" in ° | Wind direction |

### How the rules work

- **Keyword:** upper and lower case do not matter, and it only needs to be part of the name or category. Short keywords can match more sensors than you want.
- **Device class:** one of [Home Assistant's sensor device classes](https://www.home-assistant.io/integrations/sensor/#device-class), written in lowercase. `date`, `enum` and `timestamp` are not allowed.
- **Unit:** a rule only applies if Home Assistant accepts the sensor's unit for that device class. With `feuchte=humidity`, a sensor "Feuchte Fühler" in °C keeps `temperature`.
- **Order:** your rules are checked before the automatic detection, from top to bottom. The first one that fits wins.
- **State class:** `measurement`, or `total_increasing` for device classes that don't allow it (like `energy`, `gas` or `water`). `wind_direction` gets `measurement_angle`.
- **Undo:** remove the rule and save. The sensors get their automatic device class back.

### A rule does not work

- **The form reports an invalid rule:** check the spelling of the device class and that the rule has an `=`.
- **The sensor does not change:** compare its unit with the units Home Assistant lists for the device class, and check whether an earlier rule already applies.

## A single sensor

To set the device class of one sensor only, use Home Assistant's built-in [entity customization](https://www.home-assistant.io/docs/configuration/customizing-devices/) in `configuration.yaml`:

```yaml
homeassistant:
  customize:
    sensor.my_percentage_sensor:
      device_class: battery
  customize_glob:
    sensor.*humidity*:
      device_class: humidity
```
