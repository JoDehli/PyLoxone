# Adding a control type

Control types are described in the `custom_components/loxone/controls/` package. Each module exports `CONTROLS`, a tuple of `ControlDef`. The package builds an immutable index from the modules listed in `MODULES` (`controls/__init__.py`). Platform setup asks the index for the controls of its platform.

Every control type of the Loxone structure that the integration supports is registered here. The steps below describe how a new type is added.

## Steps

A control-type module can set `identity` on a `ControlDef`. Controls that return the same identity create their entities once, and a `None` skips the control. Use it when several structure entries share one device (IntercomV2 does this for duplicated entries).

The overlap guard (`tests/test_controls_overlap.py`) and the package scan only see `get_all(...)` calls. A lookup of the same type elsewhere is not caught, so check it in review.

1. **Describe the control.** In a module under `controls/` (or a new one) add:

    ```python
    CONTROLS = (
        ControlDef(types=("MyControl",), platform=Platform.SENSOR, factory=_my_control),
    )
    ```

    One `ControlDef` covers one platform. A type that creates entities on two platforms needs two definitions.

2. **Write the factory.** It receives the control and a `SetupContext`, and returns a list of entities:

    ```python
    def _my_control(control: dict, ctx: SetupContext) -> list:
        from ..sensor import LoxoneSensor  # import inside the function, see below

        return [LoxoneSensor(**control)]
    ```

    - Import the entity classes inside the factory. The platform modules import `controls` at their top, so a module-level import of a platform module is circular.
    - `control` is a copy with room and category names resolved. Do not change `ctx.loxconfig`; it is shared by all platforms.
    - `ctx` carries `hass`, `config_entry`, `miniserver`, `loxconfig` and `async_add_entities`.
    - A lookup over the whole structure that every control of the type needs (for example all Intercom devices) goes through `ctx.cached(key, compute)`. It is computed once per platform setup instead of once per control.
    - No `try/except` needed: if the factory raises, `build_control_entities` logs the error and skips this control. The other controls of the platform are still created.

3. **Register the module.** Add it to `MODULES` in `controls/__init__.py`.

    If the platform module (for example `climate.py`) does not call `build_control_entities` yet, add the call in its `async_setup_entry`, next to the other entities:

    ```python
    entities.extend(
        build_control_entities(
            Platform.CLIMATE,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    ```

    `tests/test_controls_wiring.py` fails until the call exists.

4. **Keep unique IDs stable.** The main entity uses `{uuidAction}`. Other entities of the control use `{uuidAction}-{key}`. Changing an ID orphans the entity in users' registries. The rules are in [Unique IDs](unique-ids.md).

5. **Remove the legacy loop.** If the type was handled by a `get_all(loxconfig, ...)` loop in a platform module, delete that loop in the same change. The overlap test (`tests/test_controls_overlap.py`) fails while both exist.

6. **Update the docs in the same change.** Add the type to:
    - `site-docs/developer/implemented-control-types.md` (the File column lists the registry module first),
    - `site-docs/supported-devices.md`.

    A test checks that every registered type appears in backticks in both files.

7. **Check the fixture and the baseline.** `tests/test_controls_baseline.py` records every entity the test structure creates. If the structure has no example of your type, add a minimal control to `tests/fixtures/LoxAPP3_harness.json`. Regenerate the baseline with `LOXONE_UPDATE_BASELINE=1` and check that the diff only adds lines. A migration of an existing type must leave the baseline unchanged. `tests/test_ha_entity_values.py` then checks every entity of the baseline against Home Assistant: a device class only where the domain has them and only one Home Assistant knows (never the Loxone type), a unit that fits the device class, and a possible state class (for example `measurement` for a battery level, never `total_increasing`).

    `tests/test_real_structure_shapes.py` does the same over `tests/fixtures/LoxAPP3_real_shapes.json` and `LoxAPP3_real_shapes_2.json`: the controls of two real installations as their Miniservers send them, one of each type (in the second all audio zones and player groups, `--all AudioZoneV2,AudioPlayerGroup`), anonymised by `scripts/anonymise-structure` (uuids, serial numbers, addresses, names and output labels replaced). Prefer its shapes over invented ones; a real structure file is never checked in.

8. **Run the tests.** Use the project venv (`.venv-test`):

    ```bash
    .venv-test/bin/python -m pytest tests -q
    ```

    The duplicate-entity test fails if Home Assistant drops an entity because another one has the same unique ID.

## Blocks that are just states and commands

Many blocks only map states to values and commands to buttons, switches, numbers or selects. Describe them with specs instead of entity classes (`controls/spec.py`):

```python
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfTime

from .spec import BinarySpec, ButtonSpec, SensorSpec, spec_controls

CONTROLS = spec_controls(
    ("Hourcounter",),
    sensors=(
        SensorSpec(key="total", state="total", name="Total",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
    ),
    binary_sensors=(BinarySpec(key="overdue", state="overdue", name="Overdue"),),
    buttons=(ButtonSpec(key="reset", command="reset", name="Reset"),),
)
```

- A spec with a `state` creates its entity only when the control has that state. `when=lambda control: ...` adds a condition on the details.
- `key=""` makes the main entity (unique ID `{uuidAction}`), any other key makes `{uuidAction}-{key}`.
- The value helpers `number`, `flag`, `text`, `loxone_time` (seconds since 2009), `unix_time`, `json_value` and `mapped({...})` convert the raw values and return `None` for anything they cannot read.
- `extra={Platform.X: factory}` adds a hand-written factory for entities that do not fit a spec.

## Sub-controls

A type that also appears as a sub-control of other blocks (for example a `Tracker` below an `Alarm`, or the daytimer of a room controller) sets `subcontrols=True` on its definition (`spec_controls(..., subcontrols=True)`). The registry then also builds it for every sub-control of that type, whatever the parent's type. The factory gets the sub-control with:

- the parent's room and category when the sub-control has none,
- a `parent` entry (`uuidAction`, `name`, `type`).

`ControlEntity` gives such a sub-control its own device: model = the sub-control's own type, `via_device` = the parent's device, name = parent name + sub-control name. The entities carry `parent_uuid` and `parent_type` as attributes. The parent's own definition must not handle these sub-controls as well.
