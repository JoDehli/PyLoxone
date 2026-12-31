# Developer guide

PyLoxone is a Home Assistant custom integration. The code lives in `custom_components/loxone/`; the connection to the Miniserver is handled by the separate [`pyloxone-api`](pyloxone-api.md) package, which is pinned in `requirements.txt`.

## Repository layout

| Path | Content |
|---|---|
| `custom_components/loxone/` | The integration: one file per Home Assistant platform (`light.py`, `cover.py`, `climate.py`, …), `config_flow.py`, `miniserver.py`, `coordinator.py`. `intercom/` (Intercom Gen 2), `wallbox2.py` (Wallbox Gen 2) and `load_manager.py` (Load Manager) are feature packages that feed several platforms |
| `tests/` | Offline test suite; runs the integration inside the Home Assistant test harness against `tests/fixtures/LoxAPP3.json`, no Miniserver needed |
| `blueprints/` | Home Assistant blueprints shipped with the integration |
| `config/` | Home Assistant configuration used by the dev container (git-ignored except `configuration.yaml`) |
| `scripts/` | Helper scripts, see below |
| `docs/` | Internal notes |
| `site-docs/` | Source of this documentation site |

## Getting started

The recommended setup is the [dev container](devcontainer.md). It contains Python 3.14, all dependencies and a Home Assistant instance that loads the integration from this repository.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/setup` | Installs system packages and dependencies, links the integration into `config/`; runs automatically when the dev container is created |
| `scripts/test` | Runs the test suite in its own virtualenv `.venv-test` |
| `scripts/lint` | Formats the code with `ruff format` |
| `scripts/docs` | Live preview of this documentation |

## Running the tests

```bash
./scripts/test                                  # whole suite
./scripts/test -q                               # quiet
./scripts/test tests/test_light_commands.py -x  # one file, stop at first failure
```

After each test, `tests/ha_entity_check.py` checks the entities the test created against the rules of Home Assistant: device class, unit, state class, options and entity category. A finding fails the test, and so does anything Home Assistant reports as deprecated.

The test virtualenv is created on first use. It is separate from `.venv` on purpose: the test requirements pin a specific Home Assistant version.

## Audio players from another integration

With the option [Audio players](../setup.md#audio-players) set to PyLoxone Audio, that integration can take over the registry entries of the `AudioZoneV2` players. The option is stored before the entry reloads, so the stored value does not show whether the old players are gone. Ask for the active one:

```python
from custom_components.loxone.audio_provider import async_get_active_audio_provider

async_get_active_audio_provider(hass, entry_id)  # "builtin", "external" or None
```

`None` means that the entry is not completely set up, for example during the reload, or that the setup of its `media_player` platform failed. Home Assistant marks the entry as loaded in that case too. To wait for a change, listen to Home Assistant's `SIGNAL_CONFIG_ENTRY_CHANGED` and ask again. Move the registry entries only when the result is `external`.

## Working on the documentation

```bash
./scripts/docs            # live preview on http://127.0.0.1:8000/PyLoxone/
./scripts/docs --build    # strict build, fails on broken links
```

Pages are Markdown files in `site-docs/`; the navigation is defined in `mkdocs.yml`. Pushes to `master` that touch the docs are published to GitHub Pages by the `Docs` workflow.

!!! note
    `site-docs/blueprints.md` is generated from `BLUEPRINTS.md` and `site-docs/developer/devcontainer.md` and `connection-flow.md` are copies of `docs/DEVCONTAINER.md` and `docs/CONNECTION_FLOW.md`. `implemented-control-types.md` is maintained by hand and condensed from `docs/IMPLEMENTED_CONTROL_TYPES_EN.md`. Update the originals and copy the changes over.

## Further reading

- [pyloxone-api](pyloxone-api.md): the library that talks to the Miniserver, versioning and local development
- [Loxone Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf) (Loxone): format of `LoxAPP3.json` and the control types, the basis for the entity mapping
- [Implemented control types](implemented-control-types.md): current state per control type and the gaps that are still open
- [Adding a control type](adding-a-control-type.md): how a control type is described in `controls/` and how to test it
- [Connection flow](connection-flow.md): HTTP bootstrap → WebSocket → authentication → operation → reconnect
