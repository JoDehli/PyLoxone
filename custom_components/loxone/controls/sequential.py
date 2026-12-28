"""Sequential controller (Sequential), structure file 17.3 "Sequential".

Details: ``sequences`` (``[{"id": 4, "name": "..."}]``). State:
``activeSequence`` (id, 0 = none). Command: ``triggerSequence/{id}``
(0 stops the active sequence). A select with "Off" and the sequences.
"""

from __future__ import annotations

from .spec import SelectSpec, integer, spec_controls

OFF = "Off"


def sequences(control: dict) -> dict[int, str]:
    result = {0: OFF}
    for sequence in (control.get("details") or {}).get("sequences") or []:
        seq_id = integer(sequence.get("id")) if isinstance(sequence, dict) else None
        if seq_id is not None and seq_id != 0:
            result[seq_id] = str(sequence.get("name") or f"Sequence {seq_id}")
    return result


CONTROLS = spec_controls(
    ("Sequential",),
    selects=(
        SelectSpec(key="", state="activeSequence", name="", command="triggerSequence/{value}", options_fn=sequences,
                   icon="mdi:playlist-play"),
    ),
)
