"""Read a field of a ``DeviceInfo``: a mapping up to Home Assistant 2026.10,
a dataclass since (where reading it as a mapping is deprecated and stops
working in 2027.12)."""


def field(info, name):
    if isinstance(info, dict):
        return info.get(name)
    return getattr(info, name, None)
