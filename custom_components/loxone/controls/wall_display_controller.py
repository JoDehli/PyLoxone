"""Wall Display 10 (WallDisplayController), structure file 17.3
"WallDisplayController".

Details: ``connectedInputs`` (bits: 0 Ds, 1 P, 2 Dnd, 3 Nm, 4 Eco, 5 Dis,
6 Bell), ``connectedParameters`` (bits: 0 DBr, 1 SBr, 2 V, 3 Va, 4 Vbell,
5 Lm, 6 Hs, 7 ABr), ``deviceUUID`` (without it every device command is
rejected, so the block then gets no control entities). An input or
parameter driven by logic gets no control.

Switches: ``setDoNotDisturb``, ``setNightMode``, ``setEco``,
``setDisableInputs``, ``lightmode``, ``headerstyle``, ``adaptivebrightness``,
``setAmbientMode``, ``setScreensaver`` (1 = show date, time and weather).
Numbers: ``screenbrightness``, ``screensaverbrightness``, ``volume``,
``volumealarms``, ``volumebell`` (0-100 %), ``setAmbientModeReactivation``
(s). Button: ``navigateToEntryPoint``. Not exposed: ``navigateTo``,
``setBackgroundImage``, ``setQuickAccessControls``.
"""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime

from .spec import ButtonSpec, NumberSpec, SensorSpec, SwitchSpec, integer, spec_controls, text


def not_wired(detail: str, bit: int):
    """True unless bit ``bit`` of the bitmask detail ``detail`` is set (input driven by logic)."""

    def check(control: dict) -> bool:
        mask = integer((control.get("details") or {}).get(detail)) or 0
        return not mask & (1 << bit)

    return check


def has_device(control: dict) -> bool:
    return bool((control.get("details") or {}).get("deviceUUID"))


def _both(*checks):
    return lambda control: all(check(control) for check in checks)


def _switch(key, state, name, command, icon, detail=None, bit=None, category=None):
    when = _both(has_device, not_wired(detail, bit)) if detail else has_device
    return SwitchSpec(key=key, state=state, name=name, on=f"{command}/1", off=f"{command}/0", icon=icon, when=when,
                      category=category)


def _level(key, state, name, command, bit, icon):
    return NumberSpec(key=key, state=state, name=name, command=f"{command}/{{value}}", min=0, max=100, step=1,
                      unit=PERCENTAGE, category=EntityCategory.CONFIG, icon=icon,
                      when=_both(has_device, not_wired("connectedParameters", bit)))


CONFIG = EntityCategory.CONFIG

CONTROLS = spec_controls(
    ("WallDisplayController",),
    switches=(
        _switch("do-not-disturb", "isDoNotDisturbActive", "Do not disturb", "setDoNotDisturb", "mdi:minus-circle",
                "connectedInputs", 2),
        _switch("night-mode", "isInNightMode", "Night mode", "setNightMode", "mdi:weather-night", "connectedInputs", 3),
        _switch("eco", "isInEco", "Eco", "setEco", "mdi:leaf", "connectedInputs", 4),
        _switch("inputs-disabled", "areInputsDisabled", "Inputs disabled", "setDisableInputs", "mdi:lock",
                "connectedInputs", 5),
        _switch("light-mode", "lightMode", "Light mode", "lightmode", "mdi:theme-light-dark", "connectedParameters", 5,
                CONFIG),
        _switch("header-style", "headerStyle", "Header style", "headerstyle", "mdi:page-layout-header",
                "connectedParameters", 6, CONFIG),
        _switch("adaptive-brightness", "useAutoBrightness", "Adaptive brightness", "adaptivebrightness",
                "mdi:brightness-auto", "connectedParameters", 7, CONFIG),
        _switch("ambient-mode", "ambientMode", "Ambient mode", "setAmbientMode", "mdi:image-filter-hdr",
                category=CONFIG),
        _switch("screensaver-info", "screensaver", "Screensaver shows date and weather", "setScreensaver",
                "mdi:monitor-screenshot", category=CONFIG),
    ),
    numbers=(
        _level("brightness", "manualBrightness", "Brightness", "screenbrightness", 0, "mdi:brightness-6"),
        _level("screensaver-brightness", "screensaverBrightness", "Screensaver brightness", "screensaverbrightness", 1,
               "mdi:brightness-4"),
        _level("volume", "defaultSpeakerVolume", "Speaker volume", "volume", 2, "mdi:volume-high"),
        _level("alarm-volume", "alarmVolume", "Alarm volume", "volumealarms", 3, "mdi:alarm"),
        _level("bell-volume", "bellVolume", "Bell volume", "volumebell", 4, "mdi:bell"),
        NumberSpec(key="ambient-reactivation", state="ambientModeReactivation", name="Ambient mode reactivation",
                   command="setAmbientModeReactivation/{value}", min=0, max=3600, step=1, unit=UnitOfTime.SECONDS,
                   device_class=NumberDeviceClass.DURATION, mode=NumberMode.BOX, category=CONFIG, when=has_device),
    ),
    buttons=(
        ButtonSpec(key="entry-point", command="navigateToEntryPoint", name="Go to start screen", icon="mdi:home",
                   when=has_device),
    ),
    sensors=(
        SensorSpec(key="background", state="backgroundImage", name="Background image", value=text,
                   category=EntityCategory.DIAGNOSTIC, icon="mdi:wallpaper"),
    ),
)
