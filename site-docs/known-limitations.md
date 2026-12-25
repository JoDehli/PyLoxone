# Known limitations

- **Pushbuttons are stateless.** They cannot reliably trigger automations. Use a `Switch` as a workaround and turn it off again in the automation or in Loxone itself.
- **LightControllerV2 sub-controls are disabled by default.** Enable them under **Settings → Devices & Services → Entities**, or turn on the integration option *Generate sub-controls for LightControllerV2*.
- **Partially supported controls** (marked 🟡 on [Supported devices](supported-devices.md)) only offer a subset of the functions Loxone defines.
- **Intercom Gen 2 is experimental.** It was written without access to an Intercom Gen 2 and the output buttons are untested on hardware. The camera, two-way audio, Intercoms of a trust member and custom `IntercomV2` devices are not supported.
- **The alarm panel shows armed home or armed away, never night or vacation.** Loxone arms with or without movement detection and has no night or vacation mode. *Arm night* sends the same command as *arm home* (`delayedon/0`), *arm vacation* the same as *arm away* (`delayedon/1`). Home Assistant gets only "armed" back, so after *arm night* the card shows "armed home" and the moon button does not light up. The command still reaches the Miniserver and arms the alarm; only the display cannot tell the modes apart.
- **Temperature unit of room and AC controllers on older Miniserver firmware.** The unit is read from the control's format string (`%.1f°F`, `%.1f°C`). Room controllers often use a bare degree sign (`%.1f°`); then the Miniserver's own unit setting is used. Firmware that does not report that setting falls back to Home Assistant's unit system (**Settings → System → General → Unit system**), so keep the two in step on such a Fahrenheit Miniserver.
- **Not supported:** `LightController` (V1), `AlarmChain`, `AlarmClock`.
- **Two-step verification supports TOTP only.** A Miniserver user with e-mail codes or a passkey cannot log in. See [Two-step verification](setup.md#two-step-verification-totp).
