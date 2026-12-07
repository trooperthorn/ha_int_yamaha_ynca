"""Helpers for the Yamaha (YNCA) integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from homeassistant.helpers.entity import EntityDescription

    import ynca
    from ynca import SubunitBase


@dataclass
class DomainEntryData:
    api: ynca.YncaApi
    initialization_events: list[str]


# URL schemes that pySerial handled and serialx (used by ynca 7 and later)
# does not. See docs/decisions.md, 2026-12-07 ynca 7 entry.
PYSERIAL_ONLY_URL_SCHEMES = ("hwgrep", "spy", "alt", "loop", "cp2110")


def pyserial_only_url_scheme(serial_url: str) -> str | None:
    """Return the scheme of `serial_url` if only pySerial supported it."""
    scheme, separator, _ = serial_url.partition("://")
    if separator and scheme.lower() in PYSERIAL_ONLY_URL_SCHEMES:
        return scheme.lower()
    return None


def scale(
    input_value: float,
    input_range: tuple[float, float],
    output_range: tuple[float, float],
) -> float:
    """Scale a value from one range to another."""
    input_min = input_range[0]
    input_max = input_range[1]
    input_spread = input_max - input_min

    output_min = output_range[0]
    output_max = output_range[1]
    output_spread = output_max - output_min

    value_scaled = float(input_value - input_min) / float(input_spread)

    return output_min + (value_scaled * output_spread)


# Model list and why: see docs/protocol.md#audio-input-reporting.
_AUDIO_INPUT_WORKAROUND_MODELS = frozenset(
    {
        "RX-V475",
        "RX-V575",
        "HTR-4066",
        "HTR-5066",
        "RX-V473",
        "RX-V573",
        "HTR-4065",
        "HTR-5065",
    }
)


def receiver_requires_audio_input_workaround(modelname: str) -> bool:
    return modelname in _AUDIO_INPUT_WORKAROUND_MODELS


def subunit_supports_entitydescription_key(
    entity_description: EntityDescription, subunit: SubunitBase
) -> bool:
    return getattr(subunit, entity_description.key, None) is not None


def extract_protocol_version(ynca_sys_version: str | None) -> tuple[int, int]:
    """Return protocol version as tuple (major, minor)."""
    if ynca_sys_version is None:
        return (0, 0)

    try:
        _, protocol = ynca_sys_version.split("/")
        protocol_version_parts = protocol.split(".")
        if len(protocol_version_parts) == 2:  # noqa: PLR2004
            major = int(protocol_version_parts[0])
            minor = int(protocol_version_parts[1])
            return (major, minor)
    except ValueError:
        pass
    return (0, 0)
