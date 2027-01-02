# PyLoxone
![Installs](https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=Installations&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.loxone.total)
[![Latest release](https://img.shields.io/github/v/release/JoDehli/PyLoxone?label=version)](https://github.com/JoDehli/PyLoxone/releases/latest)
![Hassfest](https://img.shields.io/github/actions/workflow/status/JoDehli/PyLoxone/hassfest.yaml?label=hassfest)
![HACS](https://img.shields.io/github/actions/workflow/status/JoDehli/PyLoxone/validate.yaml?label=HACS)
[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

If you want to support my work on this binding you can buy me a coffee:

<a href="https://www.buymeacoffee.com/JoDehli" target="_blank"><img src="https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png" alt="Buy Me A Coffee" style="height: 41px !important;width: 174px !important;box-shadow: 0px 3px 2px 0px rgba(190, 190, 190, 0.5) !important;-webkit-box-shadow: 0px 3px 2px 0px rgba(190, 190, 190, 0.5) !important;" ></a>


Home Assistant binding for Loxone. 

📖 **Documentation:** https://jodehli.github.io/PyLoxone/ (supported devices, known limitations, blueprints and the developer guide)

A special thanks to Pawel Pieczul from the great openhab2 house automation software. 
He really helped me a lot to with the new token based authentication. Thanks Pawel!!!

#### This release works for the version 2025.2.4 and newer!!

> [!IMPORTANT]
> **New: [PyLoxone Cards](https://github.com/kristoffer-tungland/pyloxone-cards)** by [@kristoffer-tungland](https://github.com/kristoffer-tungland) – dashboard cards that feel like Loxone. Many special Loxone controls cannot be mapped one to one to Home Assistant; PyLoxone Cards offers them as cards, without cluttering Home Assistant with extra entities. Try them in the [live demo](https://kristoffer-tungland.github.io/pyloxone-cards/), without installing anything.
>
> There are cards for the **room controller** (`IRoomControllerV2`), the **light controller** (`LightControllerV2`), the **central lighting** (`CentralLightController`), **blinds, windows and gates** (`Jalousie`, `Window`, `Gate`), the **HVAC controller** (`ClimateControllerUS`), the **schedule** (`Daytimer`), the **energy flow monitor** (`EFM`) and more. Install them separately from the marketplace (HACS), type **Dashboard**, see the [installation](https://github.com/kristoffer-tungland/pyloxone-cards#installation). Some features need PyLoxone 0.18.0.
>
> **Using [PyLoxone UI](https://github.com/JoDehli/PyLoxone-Ui)?** PyLoxone Cards replaces it. PyLoxone UI gets no new features and will be discontinued soon, so please switch to PyLoxone Cards. See the [discussion](https://github.com/JoDehli/PyLoxone/discussions/645).

## Quick start

1. Install the integration with [HACS](https://hacs.xyz) by adding `https://github.com/JoDehli/PyLoxone` as a custom repository, or copy the `custom_components/loxone` folder into your Home Assistant configuration directory.
2. Restart Home Assistant.
3. Add the recorder exclusion below to your `configuration.yaml`.
4. Go to **Settings → Devices & Services → Add Integration**, search for **PyLoxone** and enter your Miniserver's connection details.

> [!CAUTION]
> Add this to your `configuration.yaml` before you use the integration. A Loxone system generates a few thousand events per day. Without this exclusion, Home Assistant records all of them and the database can grow very quickly.

```yaml
recorder:
  exclude:
    event_types:
      - loxone_event
```

## Documentation

- [Supported devices](https://jodehli.github.io/PyLoxone/supported-devices/): which Loxone controls become which Home Assistant entities
- [Setup and configuration](https://jodehli.github.io/PyLoxone/setup/): local or cloud connection, options, logging
- [Sensor device classes](https://jodehli.github.io/PyLoxone/sensor-device-classes/): automatic detection and your own keywords
- [Miniserver firmware update](https://jodehli.github.io/PyLoxone/setup/#miniserver-firmware-update): optional update entity, off by default
- [Sensors](https://jodehli.github.io/PyLoxone/sensors/): device class detection
- [Message Center and repairs](https://jodehli.github.io/PyLoxone/message-center/): system status sensor, repair issues, automations
- [Intercom Gen 2](https://jodehli.github.io/PyLoxone/intercom-gen2/) (experimental)
- [Known limitations](https://jodehli.github.io/PyLoxone/known-limitations/)
- [Blueprints](https://jodehli.github.io/PyLoxone/blueprints/)
- [Advanced usage and examples](https://jodehli.github.io/PyLoxone/advanced/): websocket commands, custom entities, how to find UUIDs
- [Developer guide](https://jodehli.github.io/PyLoxone/developer/): dev container, tests, architecture

Commands and states for each control are described in the Loxone [Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf).

## License

PyLoxone is licensed under the [Apache License 2.0](LICENSE), see also [NOTICE](NOTICE).

It installs the library [pyloxone-api](https://github.com/JoDehli/pyloxone-api), which has its own license: AGPL-3.0-only.
