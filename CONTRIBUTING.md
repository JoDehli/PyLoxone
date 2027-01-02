# Contributing to PyLoxone

Thanks for helping! Please read this page before you open a pull request. The background, with examples and pictures, is in [#641](https://github.com/JoDehli/PyLoxone/issues/641).

## Entities, attributes, actions and cards

- **One Loxone control should be one main entity in Home Assistant**, wherever that is possible.
- **Further values** become attributes of that entity. **Further functions** become actions (`loxone.…`).
- **The full controls**, the way you know them from Loxone, are cards in [PyLoxone Cards](https://github.com/kristoffer-tungland/pyloxone-cards). It replaces [PyLoxone UI](https://github.com/JoDehli/PyLoxone-Ui), which gets no new cards.
- **Extra entities are the exception.** They can make sense for a value that needs its own history or statistics, disabled by default. Please ask first.

Audio (Audioserver, now playing, browsing) is a separate integration, [PyLoxone Audio](https://github.com/davehocking/PyLoxone-Audio) by [@davehocking](https://github.com/davehocking).

## Before you start

1. **Search first.** Check the open pull requests and the [supported devices](https://jodehli.github.io/PyLoxone/supported-devices/).
2. **Ask first for anything bigger.** Open an issue and describe the entities, attributes and actions you have in mind.

## Pull requests

- **One topic per pull request:** one control type or one bug fix, based on the current `master`. Very large pull requests can't be reviewed properly.
- **New control types** use `ControlDef` and `ControlEntity`, see [Adding a control type](https://jodehli.github.io/PyLoxone/developer/adding-a-control-type/).
- **Don't change existing unique IDs.** Users would lose their entities, history and automations. See [Unique IDs](https://jodehli.github.io/PyLoxone/developer/unique-ids/).
- **Add or update tests**, and run the suite with `./scripts/test -q`.
- **Update the docs in the same change** when control types, setup or the connection are affected.
- **Say what you tested:** on a real Miniserver or not, and with which firmware.
- **No private data:** never add a real structure file (`LoxAPP3.json`), passwords, tokens, serial numbers or addresses.
