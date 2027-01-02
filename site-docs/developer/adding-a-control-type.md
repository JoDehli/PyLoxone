# Adding a control type

Control types are described in the `custom_components/loxone/controls/` package. Each module exports `CONTROLS`, a tuple of `ControlDef`. The package builds an immutable index from the modules listed in `MODULES` (`controls/__init__.py`). Platform setup asks the index for the controls of its platform.

Every control type of the Loxone structure that the integration supports is registered here. The steps below describe how a new type is added.

## Steps

A control-type module can set `identity` on a `ControlDef`. Controls that return the same identity create their entities once, and a `None` skips the control. Use it when several structure entries share one device (IntercomV2 does this for duplicated entries).

The overlap guard (`tests/test_controls_overlap.py`) only sees `get_all(...)` calls. A lookup of the same type elsewhere is not caught, so check it in review.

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

5. **Remove the legacy loop.** If the type was handled by a `get_all(loxconfig, ...)` loop in a platform module, delete that loop in the same change. The overlap test (`tests/test_controls_overlap.py`) fails as long as the loop exists.

6. **Update the docs in the same change.** Add the type to:
    - `site-docs/developer/implemented-control-types.md` (the File column lists the registry module first),
    - `site-docs/supported-devices.md`.

    A test checks that every registered type appears in backticks in both files.

7. **Check the fixture and the baseline.** `tests/test_controls_baseline.py` records every entity the test structure creates. If the structure has no example of your type, add a minimal control to `tests/fixtures/LoxAPP3_harness.json`. Regenerate the baseline with `LOXONE_UPDATE_BASELINE=1` and check that the diff only adds lines. A migration of an existing type must leave the baseline unchanged.

8. **Translate the attributes.** Home Assistant looks up attribute names per platform and translation key. An entity with attributes of its own sets `_attr_translation_key`; without one it uses the key `control`, which only covers the common attributes. Add the key under `entity.<platform>.<key>.state_attributes` to `en.json`, `de.json` and `cs.json` in `custom_components/loxone/translations/`, with the common attributes (`uuid`, `platform`, `room`, …) repeated: there is no fallback between keys. Fixed values such as `pre_alarm` get a `state` section. `tests/test_entity_translations.py` checks the entities of the test structure, `tests/test_contracts.py` that all three languages have the same keys.

9. **Run the tests.** Use the project venv (`.venv-test`):

    ```bash
    .venv-test/bin/python -m pytest tests -q -n 3 --dist loadfile
    ```

    `-n 3 --dist loadfile` runs the test files in three parallel processes, as in CI. Leave it out to debug a single test.

    The duplicate-entity test fails if Home Assistant drops an entity because another one has the same unique ID.
