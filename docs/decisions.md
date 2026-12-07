# Decisions

Dated decisions with the alternative rejected and why.

## 2026-09-03: Keep custom_components/__init__.py

An earlier pass removed `custom_components/__init__.py`, on the assumption
it was a leftover test-harness artifact (the file the scanner in
`~/.claude/skills/ha-dev-current` flags as `hacs-stray-file`). That broke
`mypy custom_components --check-untyped-defs`: without an `__init__.py`
making `custom_components` an actual package, mypy resolves files under it
inconsistently against the package the repo's own editable install exposes,
and fails with "Source file found twice under different module names:
yamaha_ynca.const and custom_components.yamaha_ynca.const" for every file.
Restoring the empty `__init__.py` fixes it (verified: `mypy` goes from
failing on the first file to `Success: no issues found in 18 source files`).

This file does not violate HACS's structural rule, which is specifically
"there must only be one integration per repository, i.e. only one
subdirectory to custom_components/" (hacs-documentation
`source/docs/publish/integration.md`); a loose file directly under
`custom_components/` is not a second subdirectory, and it isn't part of
the archive `scripts/build_release_artifacts.py` zips (only
`custom_components/yamaha_ynca/` is), so it never reaches a HACS install.
Kept, with this note, rather than removed a second time.

## 2026-09-04: Leave upstream code comments in place

The comment-to-docs pass that the other trooperthorn repositories went through
was not applied to files this fork inherits from `mvdwetering/yamaha_ynca`
(`migrations.py` and the platform modules carry the only candidates, five
history-style notes in the migration steps). Rewriting upstream comments
would turn every future upstream merge into a conflict for no runtime gain.
The pass applies only to files this fork owns: the workflows, the release
scripts, and `docs/`.

## 2026-12-07: Minimum Home Assistant is 2026.12.0, tests run on pytest-homeassistant

The community harness `pytest-homeassistant-custom-component` stopped at
0.13.375, which is built from core 2026.10.4 and cannot load core 2026.12.
The suite now runs on `pytest-homeassistant` 2026.12.0, the harness core
publishes from its own `packages/pytest-homeassistant`. It pins
`homeassistant==2026.12.0` and needs Python 3.14.2 or later, so
`hacs.json`, the README minimum version and the CI version check follow it.
The change mirrors upstream's own migration (upstream commit 466f2de,
"Migrate to pytest homeassistant"), including the switch from `voluptuous` to `probatio` in the flows and
services: core types its schemas with `probatio`, and mypy rejects the
`voluptuous` types against core 2026.12.0. `homeassistant-stubs` is gone
because core ships its own type information, and `pytest-unordered` is
declared because the old harness was what installed it.

Rejected: keeping the community harness, which cannot load the core this
floor needs, and silencing the mypy errors with `type: ignore`, which hides
a real type mismatch that upstream already fixed.

## 2026-12-07: Device info is read as attributes in tests

`DeviceInfo` is a dataclass since core 2026.11, and from 2026.12 every
dict-style use logs a warning; it stops working in 2027.12 (developer blog
2026-11-19, "Dict-style access to device info is deprecated"). The
integration already builds every `DeviceInfo` with keyword arguments, so
only the tests changed: the 14 checks of `device_info["identifiers"]` read
`device_info.identifiers`. The v6 to v7 migration test compares
`DeviceEntry.config_entry_id` instead of the deprecated
`DeviceEntry.config_entries`, as upstream's own migration did; the new
harness turns both deprecated uses into errors.

Rejected: comparing `as_dict()` output, which would compare every field
where the tests only care about the identifiers.

## 2026-12-07: entity_id changes apply in place

Since core 2026.11 an `entity_id` change is applied in place, but a custom
integration's class that implements `async_added_to_hass` or
`async_will_remove_from_hass` is still removed and added again until it
implements `async_entity_id_changed`; core removes that fallback in 2027.11
(developer blog 2026-10-12, "New entity lifecycle hooks"). Core checks the
opt-in per class (`_entity_class_requires_readd` in `helpers/entity.py`):
the hook must be on the class that defines the add or remove method, or on
a subclass of it. So `YamahaYncaSceneButton`, `YamahaYncaSettingEntity`,
`YamahaYncaSensor` (which defines its own add and remove methods on top of
the mixin's), `YamahaYncaZone` and `YamahaYncaZoneRemote` each implement
the hook and call `super()`. The number, select and switch entities inherit
the mixin's hook, and `YamahaYncaZoneB` inherits the zone's. Every update
callback is registered on a ynca subunit, not keyed on the `entity_id`, so
the hooks have nothing to re-key.

Rejected: leaving the fallback in place until 2027.11, which re-registers
every callback on each rename and stops working in that release.

## 2026-12-07: Marketplace categories and connectivity, README left to upstream

The manifest declares `categories` `media_entertainment.speakers_audio`,
because the integration controls AV receivers, and `connectivity` `serial`
and `network`, because the config flow connects either over a serial port
or over TCP to the receiver's network port (both through the `ynca`
library), and nothing else. Both values, and their order, are the ones
upstream's own manifest already carries, so the next upstream merge does
not conflict on them. Core 2026.12.0 lists all three slugs in
`homeassistant/generated/integration_categories.json` and
`integration_connectivity.json`.

The README is not changed for the Marketplace exclude markers. Most of it
tracks upstream, and upstream has already wrapped its download section in
the markers and replaced the HACS steps, so that change arrives with the
next upstream merge. Only the minimum version line follows this fork's
floor.

Rejected: `host`, which core describes as the machine Home Assistant runs
on, not a receiver reached over a cable or the network; and rewriting the
README install section here, which would conflict with upstream's version
of the same section.

## 2026-12-07: ynca 7.0.0 (serialx), pySerial-only URLs get a repair issue

Ported upstream e66dcb6 ("Bump ynca version to 7.0.0"). ynca 7.0.0 replaces
pySerial with `serialx>=1.15.1`, which matches the `serialx==1.15.1` that core
2026.12.0 constrains, so the floor does not move. The public `ynca` API this
integration uses (`YncaApi`, `connection_check`, `initialize`, the exception
classes, `YncaProtocolStatus`) is unchanged; only the internal modules moved
(`ynca.connection` and `ynca.protocol` to `ynca.communication.*`, the terminal
and debug server to `ynca.tools.*`), and nothing here imported them. ynca 7
now also wraps `OSError` and `ValueError` from opening the port in
`YncaConnectionError`, which setup and the config flow already handle.

Stored config entry data does not change, so the config flow version stays
7.8 and no migration step is added: an entry with a device path,
`socket://host:port` or `rfc2217://` URL loads as before (tests in
`tests/test_migrations.py` load a 7.8 entry for each of those).

serialx registers only `socket://`, `tcp://`, `rfc2217://` and plain device
paths (plus handlers other integrations add, such as ESPHome). The pySerial
schemes `hwgrep://`, `spy://`, `alt://`, `loop://` and `cp2110://` have no
equivalent, and this fork's own advanced step used to suggest `hwgrep://`.
An entry with one of those URLs now fails setup with `ConfigEntryError`
(not retried, since it cannot start working by itself) and raises a repair
issue that names the URL and asks the user to reconfigure; the issue is
removed on the next successful setup. The config flow rejects those schemes
before trying to connect. Because an entry that failed setup has no update
listener, a reconfigure of such an entry reloads it through
`async_update_reload_and_abort`; a loaded entry keeps using
`async_update_and_abort` and its listener, so it still reloads only once.

Rejected: rewriting `hwgrep://` URLs to a device path in a migration, which
needs the adapter plugged in at migration time and resolves to the unstable
`/dev/ttyUSB#` name that `hwgrep://` was used to avoid; and letting setup
retry with `ConfigEntryNotReady`, which would retry forever with only a
generic connection error in the log.

## 2026-12-07: Serial port selector, URL handlers in the serial step, network port in a section

Ported upstream 30e57ba ("Use serial port selector") and f292bcb ("Merge
serialx URL handler into serial configuration flow"). The serial step uses
core's `SerialPortSelector`, which lists detected ports and still accepts a
typed value, so serialx URLs such as `rfc2217://` are entered there and the
separate advanced step is gone. The manifest gains the `usb` dependency the
selector needs for USB to serial adapters (tests mark `usb` as loaded, as
upstream does). The network port moves into a collapsed `network_options`
section that defaults to 50000.

Only the form layout changes: the entry still stores a single `serial_url`
(`socket://host:port` for network), so there is no migration and the flow
version stays 7.8. Reconfigure pre-fills the serial step with any stored
non-`socket://` URL, including ones the old advanced step created, and the
network step with the host and port parsed from the `socket://` URL.

Rejected: keeping the advanced step for entries created through it, which
upstream removed and which the serial step now covers.

## 2026-12-07: README install section follows upstream's Marketplace wording

Ported upstream 2863ee1 ("Change HACS references to Home Assistant
Marketplace"), as the 2026-12-07 Marketplace entry above anticipated: the
fork had no Marketplace wording of its own and still carried the HACS steps.
Upstream 55410e9, which wraps the download section in the
`ha-marketplace:exclude` markers, is not part of this sync, so the section
is still shown in the Marketplace; it only points back to the Marketplace
and to the GitHub releases, so nothing there is wrong for that reader.
