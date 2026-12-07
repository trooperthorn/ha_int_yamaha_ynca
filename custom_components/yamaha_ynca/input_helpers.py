"""Helpers for the Yamaha (YNCA) integration."""

from __future__ import annotations

from dataclasses import dataclass

import ynca


@dataclass
class Mapping:
    ynca_input: ynca.Input
    subunit_attribute_names: list[str]


input_mappings: list[Mapping] = [
    # Inputs provided by subunits
    Mapping(ynca.Input.AIRPLAY, ["airplay"]),
    Mapping(ynca.Input.BLUETOOTH, ["bt"]),
    Mapping(ynca.Input.DEEZER, ["deezer"]),
    Mapping(ynca.Input.IPOD, ["ipod"]),
    Mapping(ynca.Input.IPOD_USB, ["ipodusb"]),
    Mapping(ynca.Input.MCLINK, ["mclink"]),
    Mapping(ynca.Input.NAPSTER, ["napster"]),
    Mapping(ynca.Input.NETRADIO, ["netradio"]),
    Mapping(ynca.Input.PANDORA, ["pandora"]),
    Mapping(ynca.Input.PC, ["pc"]),
    Mapping(ynca.Input.RHAPSODY, ["rhap"]),
    Mapping(ynca.Input.SERVER, ["server"]),
    Mapping(ynca.Input.SIRIUS, ["sirius"]),
    Mapping(ynca.Input.SIRIUS_IR, ["siriusir"]),
    Mapping(ynca.Input.SIRIUS_XM, ["siriusxm"]),
    Mapping(ynca.Input.SPOTIFY, ["spotify"]),
    Mapping(ynca.Input.TIDAL, ["tidal"]),
    Mapping(ynca.Input.TUNER, ["tun", "dab"]),
    Mapping(ynca.Input.UAW, ["uaw"]),
    Mapping(ynca.Input.USB, ["usb"]),
    # Inputs with connectors on the receiver
    Mapping(ynca.Input.AUDIO, []),
    Mapping(ynca.Input.AUDIO1, []),
    Mapping(ynca.Input.AUDIO2, []),
    Mapping(ynca.Input.AUDIO3, []),
    Mapping(ynca.Input.AUDIO4, []),
    Mapping(ynca.Input.AUDIO5, []),
    Mapping(ynca.Input.AV1, []),
    Mapping(ynca.Input.AV2, []),
    Mapping(ynca.Input.AV3, []),
    Mapping(ynca.Input.AV4, []),
    Mapping(ynca.Input.AV5, []),
    Mapping(ynca.Input.AV6, []),
    Mapping(ynca.Input.AV7, []),
    Mapping(ynca.Input.CD, []),
    Mapping(ynca.Input.COAXIAL1, []),
    Mapping(ynca.Input.COAXIAL2, []),
    Mapping(ynca.Input.DOCK, []),
    Mapping(ynca.Input.HDMI1, []),
    Mapping(ynca.Input.HDMI2, []),
    Mapping(ynca.Input.HDMI3, []),
    Mapping(ynca.Input.HDMI4, []),
    Mapping(ynca.Input.HDMI5, []),
    Mapping(ynca.Input.HDMI6, []),
    Mapping(ynca.Input.HDMI7, []),
    Mapping(ynca.Input.LINE1, []),
    Mapping(ynca.Input.LINE2, []),
    Mapping(ynca.Input.LINE3, []),
    Mapping(
        ynca.Input.MAIN_ZONE_SYNC, []
    ),  # Not an external input, but also not a subunit
    Mapping(ynca.Input.MULTICH, []),
    Mapping(ynca.Input.OPTICAL1, []),
    Mapping(ynca.Input.OPTICAL2, []),
    Mapping(ynca.Input.PHONO, []),
    Mapping(ynca.Input.TV, []),
    Mapping(ynca.Input.USB, []),
    Mapping(ynca.Input.VAUX, []),
]


# Lookup tables derived once from input_mappings, these are used in hot paths
# (every media_player state write), so avoid rescanning input_mappings there.
_SUBUNIT_ATTRIBUTE_NAMES_BY_INPUT: dict[ynca.Input, tuple[str, ...]] = {}
for _mapping in input_mappings:
    _SUBUNIT_ATTRIBUTE_NAMES_BY_INPUT[_mapping.ynca_input] = (
        *_SUBUNIT_ATTRIBUTE_NAMES_BY_INPUT.get(_mapping.ynca_input, ()),
        *_mapping.subunit_attribute_names,
    )

_INPUT_BY_SUBUNIT_ATTRIBUTE_NAME: dict[str, ynca.Input] = {}
for _mapping in input_mappings:
    for _name in _mapping.subunit_attribute_names:
        _INPUT_BY_SUBUNIT_ATTRIBUTE_NAME.setdefault(_name, _mapping.ynca_input)

# Use the input name with only letters and numbers
# Solves cases like V-AUX input vs VAUX 'inputnamevaux'
_INPNAME_ATTRIBUTE_BY_MAPPING: list[tuple[Mapping, str]] = [
    (
        _mapping,
        "inpname"
        + "".join(x for x in _mapping.ynca_input.value.lower() if x.isalnum()),
    )
    for _mapping in input_mappings
]


class InputHelper:
    @staticmethod
    def get_source_list(api: ynca.YncaApi, selected_inputs: list[str]) -> list[str]:
        """Return list of source names for the provided selected inputs."""
        source_mapping = InputHelper.get_source_mapping(api)

        filtered_sources = [
            name
            for input_, name in source_mapping.items()
            if input_.value in selected_inputs
        ]

        return sorted(filtered_sources, key=str.lower)

    @staticmethod
    def get_internal_subunit_attribute_names() -> list[str]:
        """Return list of attributenames of internal subunits."""
        return [
            name
            for mapping in input_mappings
            for name in mapping.subunit_attribute_names
        ]

    @staticmethod
    def get_subunit_for_input(
        api: ynca.YncaApi, input_: ynca.Input | None
    ) -> ynca.SubunitBase | None:
        """Return Subunit of the current provided input if possible, otherwise None."""
        for subunit_attribute_name in _SUBUNIT_ATTRIBUTE_NAMES_BY_INPUT.get(input_, ()):  # type: ignore[arg-type]
            if subunit_attribute := getattr(api, subunit_attribute_name, None):
                return subunit_attribute

        return None

    @staticmethod
    def get_input_for_subunit(subunit: ynca.SubunitBase) -> ynca.Input:
        """Return input of the provided subunit, raises ValueError if not found."""
        if input_ := _INPUT_BY_SUBUNIT_ATTRIBUTE_NAME.get(subunit.id.value.lower()):
            return input_
        msg = "Could not find input for subunit"
        raise ValueError(msg)

    @staticmethod
    def get_input_by_name(api: ynca.YncaApi, name: str) -> ynca.Input | None:
        """Return input by name."""
        source_mapping = InputHelper.get_source_mapping(api)
        for source_input, source_name in source_mapping.items():
            if source_name == name.strip():
                return source_input
        return None

    @staticmethod
    def get_name_of_input(api: ynca.YncaApi, input_: ynca.Input) -> str | None:
        return InputHelper.get_source_mapping(api).get(input_)

    @staticmethod
    def get_source_mapping(api: ynca.YncaApi) -> dict[ynca.Input, str]:  # noqa: C901
        """Map input to sourcename for this YNCA instance."""
        source_mapping = {}

        # Try renameable inputs first
        # this will also weed out inputs that are not supported on the specific receiver
        for mapping, inpname_attribute in _INPNAME_ATTRIBUTE_BY_MAPPING:
            if name := getattr(api.sys, inpname_attribute, None):
                source_mapping[mapping.ynca_input] = name

        # Some receivers don't expose external inputs as renameable (no support for INPNAME)
        # so just add all non-subunit related inputs.
        if len(source_mapping) == 0:
            for mapping in input_mappings:
                if not mapping.subunit_attribute_names:
                    source_mapping[mapping.ynca_input] = mapping.ynca_input.value

        # Manually add Main Zone Sync because it can not be autodetected
        if ynca.Input.MAIN_ZONE_SYNC not in source_mapping:
            source_mapping[ynca.Input.MAIN_ZONE_SYNC] = ynca.Input.MAIN_ZONE_SYNC.value

        # Add sources from subunits
        for mapping in input_mappings:
            if mapping.ynca_input not in source_mapping:
                for subunit_attribute_name in mapping.subunit_attribute_names:
                    if getattr(api, subunit_attribute_name) is not None:
                        source_mapping[mapping.ynca_input] = mapping.ynca_input.value

        # Trim whitespace for receivers that add spaces around names like "  HDMI4  " (presumably to center on display)
        # Having the spaces makes it hard to use for automations, especially since HA frontend does not show the spaces
        for input_, name in source_mapping.items():
            source_mapping[input_] = name.strip()

        return source_mapping
