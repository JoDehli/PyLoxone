"""Touch Pure display controller (TouchDisplayController), structure file
17.3 "TouchDisplayController".

Details: ``connectedInputs`` (bits: 0 P, 1 On, 2 DnD, 3 Nm, 4 Eco, 5 DisPc,
6 Bell) and ``connectedParameters`` (bits: 0 ABr, 1 BrDelta, 2 BrDef,
3 BrGain, 4 VolDef) tell which inputs and parameters are driven by logic.
A parameter driven by logic rejects the app command (400), and the display
can only be switched when its On input is not wired, so those get no
control entity.

Switches: ``setDoNotDisturb``, ``setNightMode``, ``setEco``,
``setAutoBrightnessMode``, ``setDisplayOn``, ``setDisableInputs`` (``/0|1``).
Numbers: ``setManualBrightness`` (0-100 %), ``setBrightnessGain`` and
``setRestModeBrightnessDelta`` (-5..5), ``setDefaultSpeakerVolume`` (0-100 %),
``setRestModeActivateAfterSeconds``. Select: ``setRestMode/{0-4}``.
Sensor: ``backgroundColor``; text "Background colour" (``#RRGGBB``,
``setBackgroundColor/{value}``). Not used: the ``setSettings`` POST (an HTTP
request that sets the same values as the commands above).
"""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.text import TextEntity
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfTime

from .base import MultiStateEntity, SetupContext
from .spec import NumberSpec, SelectSpec, SensorSpec, SwitchSpec, integer, spec_controls, text

REST_MODES = {0: "Eco", 1: "Time", 2: "Date", 3: "Temperature", 4: "Humidity"}


def not_wired(detail: str, bit: int):
    """True unless bit ``bit`` of the bitmask detail ``detail`` is set (input driven by logic)."""

    def check(control: dict) -> bool:
        mask = integer((control.get("details") or {}).get(detail)) or 0
        return not mask & (1 << bit)

    return check


def _switch(key, state, name, command, icon, when=None):
    return SwitchSpec(key=key, state=state, name=name, on=f"{command}/1", off=f"{command}/0", icon=icon, when=when)


def _setting(key, state, name, command, minimum, maximum, bit, unit=None, **kw):
    return NumberSpec(key=key, state=state, name=name, command=f"{command}/{{value}}", min=minimum, max=maximum,
                      step=1, unit=unit, category=EntityCategory.CONFIG, when=not_wired("connectedParameters", bit),
                      **kw)


class BackgroundColorText(MultiStateEntity, TextEntity):
    """``backgroundColor``; ``setBackgroundColor/#RRGGBB``."""

    _attr_pattern = r"^#[0-9A-Fa-f]{6}$"
    _attr_native_min = 7
    _attr_native_max = 7
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="background-set", name="Background colour", icon="mdi:palette",
                         uses=("backgroundColor",))

    @property
    def native_value(self) -> str | None:
        value = text(self._values.get("backgroundColor"))
        return value if value and len(value) == 7 and value.startswith("#") else None

    async def async_set_value(self, value: str) -> None:
        self.send(f"setBackgroundColor/{value.upper()}")


def _background(control: dict, ctx: SetupContext) -> list:
    return [BackgroundColorText(control)] if (control.get("states") or {}).get("backgroundColor") else []


CONTROLS = spec_controls(
    ("TouchDisplayController",),
    extra={Platform.TEXT: _background},
    switches=(
        _switch("do-not-disturb", "isDoNotDisturbActive", "Do not disturb", "setDoNotDisturb", "mdi:minus-circle"),
        _switch("night-mode", "isInNightMode", "Night mode", "setNightMode", "mdi:weather-night"),
        _switch("eco", "isInEco", "Eco", "setEco", "mdi:leaf"),
        _switch("display", "isDisplayOn", "Display", "setDisplayOn", "mdi:monitor",
                when=not_wired("connectedInputs", 1)),
        _switch("inputs-disabled", "areInputsDisabled", "Inputs disabled", "setDisableInputs", "mdi:lock"),
        _switch("auto-brightness", "useAutoBrightness", "Automatic brightness", "setAutoBrightnessMode",
                "mdi:brightness-auto", when=not_wired("connectedParameters", 0)),
    ),
    numbers=(
        _setting("brightness", "manualBrightness", "Brightness", "setManualBrightness", 0, 100, 2, PERCENTAGE,
                 icon="mdi:brightness-6"),
        _setting("brightness-gain", "brightnessGain", "Brightness gain", "setBrightnessGain", -5, 5, 3),
        _setting("rest-brightness", "restModeBrightnessDelta", "Rest mode brightness", "setRestModeBrightnessDelta",
                 -5, 5, 1),
        _setting("volume", "defaultSpeakerVolume", "Speaker volume", "setDefaultSpeakerVolume", 0, 100, 4,
                 PERCENTAGE, icon="mdi:volume-high"),
        NumberSpec(key="rest-after", state="restModeActivateAfterSeconds", name="Rest mode after",
                   command="setRestModeActivateAfterSeconds/{value}", min=0, max=3600, step=1,
                   unit=UnitOfTime.SECONDS, device_class=NumberDeviceClass.DURATION, mode=NumberMode.BOX,
                   category=EntityCategory.CONFIG),
    ),
    selects=(
        SelectSpec(key="rest-mode", state="restModeDisplayMode", name="Rest mode display", command="setRestMode/{value}",
                   options=REST_MODES, category=EntityCategory.CONFIG),
    ),
    sensors=(
        SensorSpec(key="background", state="backgroundColor", name="Background colour", value=text,
                   category=EntityCategory.DIAGNOSTIC, icon="mdi:palette"),
    ),
)
