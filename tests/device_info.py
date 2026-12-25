"""Read a field of a ``DeviceInfo``: a mapping up to Home Assistant 2026.10,
a dataclass since (where reading it as a mapping is deprecated and stops
working in 2027.12, and an unset field is ``Undefined``). An unset field
reads as ``None`` in both."""


def field(info, name):
    if isinstance(info, dict):
        return info.get(name)
    value = getattr(info, name, None)
    return None if type(value).__name__ in ("UndefinedType", "Undefined") or repr(value) == "Undefined" else value
