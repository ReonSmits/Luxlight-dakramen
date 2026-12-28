# Luxlight Illumy DNS skylights in Home Assistant

A version of the Casambi Bluetooth integration for Home Assistant that supports the Luxlight Illumy DNS skylight. Each skylight has lighting, a pleated blind (plissé) and a sunscreen (zonwering). With this integration all three can be controlled from Home Assistant, locally over Bluetooth.

It is based on [Superkikim/casambi-bt-hass](https://github.com/Superkikim/casambi-bt-hass), version `1.9.0.dev30` (commit `b4ab686`). Two code files were changed. Everything else is the same as the original, including support for other Casambi devices. The original documentation is in [UPSTREAM_README.md](UPSTREAM_README.md).

## What you get

For each Illumy DNS skylight, Home Assistant shows one device with these entities:

| Entity | What it does |
|---|---|
| Light | On and off, brightness and colour temperature (1500 to 7900 K) |
| Cover *Plissé* | Open, close and set a position for the pleated blind |
| Cover *Zonwering* | Open, close and set a position for the sunscreen |
| Switch *Plissé omgekeerd* and *Zonwering omgekeerd* | Setting for a screen that is wired in reverse, see *Direction of the screens* |

For both covers, position 100 is fully open and position 0 is fully closed. That is the Home Assistant convention, so the open and close buttons, dashboards and voice assistants behave as expected.

## What this version adds to the original

* **Blind and sunscreen as covers.** The original integration shows only the lighting of the Illumy DNS. This version adds a cover for each of the two screens.
* **The skylight stays online.** The Casambi library used by the integration fails on the status messages of the Illumy DNS, which made the whole skylight, lighting included, `unavailable`. This version catches that error.
* **Light commands leave the screens alone.** With the original library, setting a brightness or colour temperature moved both screens to one end. This version keeps them where they are.
* **One direction for every screen.** All covers report 100 as open and 0 as closed. A screen that is wired in reverse is corrected with a setting in Home Assistant.

## Requirements

* Home Assistant with [HACS](https://hacs.xyz). Used on Home Assistant 2026.10 with HACS 2.0.5.
* A Bluetooth adapter or Bluetooth proxy within range of each skylight.
* The password of the Casambi network of each skylight.
* Internet access while a skylight is added. After that everything runs locally.

## Installation

Make a backup first via Settings, System, Backups.

1. In HACS, open the three dot menu at the top right and choose *Custom repositories*. Enter `https://github.com/ReonSmits/Luxlight-dakramen`, choose type *Integration* and click add.
2. Look up *Casambi Bluetooth (Luxlight Illumy)* in HACS and click download.
3. Restart Home Assistant.
4. Go to Settings, Devices and services. A skylight within Bluetooth range is usually listed as discovered. Otherwise add the integration *Casambi Bluetooth (Luxlight Illumy)* yourself.
5. Enter the password of the Casambi network. Repeat this for each skylight: every skylight is its own Casambi network.
6. Assign each device to an area and rename the entities if you want.

### Switching from another Casambi Bluetooth version

If the Superkikim or another version of this integration is already installed through HACS, remove that version in HACS first, then follow steps 1 to 3. Do not remove the integration under Settings, Devices and services. Connections, devices and entities then stay in place and only the code is replaced.

Do not install the other version again afterwards. It uses the same folder and overwrites this one.

### Without HACS

Download this repository as a zip via the Code button on GitHub. Replace the folder `/config/custom_components/casambi_bt/` with the folder `custom_components/casambi_bt/` from the zip. Then restart Home Assistant.

### Check that everything works

1. Within a minute of the restart, the light and both covers of each skylight have a state and are not `unavailable`.
2. The log contains a line starting with `[CASAMBI_UNIT_PROFILE]` and `name='Illumy DNS'` for each skylight. The error `negative shift count` does not appear.
3. Close the sunscreen in Home Assistant. It closes. Open it again.
4. Change the brightness of the lighting. The blind and the sunscreen stay where they are.

If a screen moves the wrong way in step 3, see *Direction of the screens*.

## Direction of the screens

On the Illumy DNS the maximum value of a slider normally means that the screen is closed. The integration reverses this, so that Home Assistant shows 100 as open.

A screen can be wired the other way round, so that the maximum value means open. In Home Assistant such a screen opens when you close it. Correct this once per screen:

1. Go to Settings, Devices and services and open the device of the skylight.
2. Under *Configuration*, switch on *Plissé omgekeerd* or *Zonwering omgekeerd* for the screen that moves the wrong way.

The setting takes effect immediately and is kept across restarts and updates. Changing it does not move the screen. It only changes which end Home Assistant treats as open.

## How it works

### How Home Assistant talks to a skylight

Casambi works over Bluetooth. Home Assistant connects to a device in a Casambi network and controls the network through that device. Each skylight is its own network with one device.

When a network is added, the integration fetches the network layout once from the Casambi cloud, using the network password. The layout lists the controls of each device. After that all communication is local.

A device sends its status as a short row of bytes. Every control has a fixed position and a fixed length in bits. The Illumy DNS (mode `EXT/2ch/Dim,TW[NoMix]`) has six controls, in this order:

```
SENSOR       internal, not used
SENSOR       internal, not used
DIMMER       brightness of the lighting
TEMPERATURE  colour temperature of the lighting
SLIDER       blind      (slider 0)
SLIDER       sunscreen  (slider 1)
```

### The two problems in the library

The integration uses the Python library `casambi-bt-skk` (version `0.4.0b5.post2`). That library was written for devices with one slider of at most 8 bits. The Illumy DNS has two sliders that are longer than 8 bits. This causes two problems.

**Reading the status fails.** The library scales a slider by shifting its value to the left by 8 minus the length of the slider. For a longer slider that number is negative, which Python does not allow:

```python
scale = UnitState.SLIDER_RESOLUTION - c.length   # 8 minus a number larger than 8
self._state.slider = cInt << scale              # ValueError: negative shift count
```

This is in `Unit.setStateFromBytes` in `CasambiBt/_unit.py`. The error occurs before the library marks the device as online, so the whole skylight stays unavailable.

**A light command resets the screens.** A brightness or colour temperature is sent as one packet with the complete status of the device. The library keeps a single slider value per device and, because of the first problem, never fills it in. Both sliders are therefore written with their default value 0 in every such packet, and both screens move.

### What this version does about it

Both corrections are at the top of `cover.py` and are applied once when the integration starts.

* `Unit.setStateFromBytes` is wrapped so that the error is caught. The controls are read in order and the sliders come last. When the error occurs, the raw bytes, the brightness and the colour temperature have already been stored.
* `Unit.getStateAsBytes` is wrapped so that the slider bits of the last known status are copied into every packet. A light command then carries the current positions of both screens.

`__init__.py` imports `cover.py` in its last line, so that both corrections are active before the first Bluetooth connection is made.

### How the covers work

For every device whose mode starts with `EXT/`, that has sliders and no on/off control, the integration creates one cover per slider.

* **Reading.** The cover extracts the bits of its own slider from the raw status. Position and length come from the device layout, so sliders of any length work.
* **Direction.** The raw value is scaled to 0 to 100 and reversed, unless the screen is marked as wired in reverse. That setting is stored in the options of the config entry, as a list of `{device UUID}-{slider number}` under the key `slider_max_is_open`.
* **Moving.** The cover converts the requested position to a raw value and sends it with `setControlValue`. That changes only the bits of that one slider. Moving one screen does not affect the other screen or the lighting.
* **Unique ID.** Each cover has the unique ID `{network ID}-unit-{device UUID}-slider-cover-{0 or 1}`. Do not change this, or Home Assistant creates new entities and existing automations stop working.

### Changed files

```
custom_components/casambi_bt/
├── __init__.py        one line added at the bottom
├── cover.py           library corrections and covers for the Illumy DNS
├── illumy_controls.py new: the direction setting per screen
├── switch.py          one call added to create those settings
└── manifest.json      name, owner, link and version
hacs.json              name in HACS
README.md              this file
UPSTREAM_README.md     original documentation
```

All changes in the existing files can be found by searching for `Illumy`. The full difference with the original is shown by:

```bash
git diff b4ab686 HEAD -- custom_components hacs.json
```

The internal name (`domain`) is still `casambi_bt`. Home Assistant therefore sees this version as the same integration, and existing connections and entities are kept.

## Status

* Tested with the library `casambi-bt-skk==0.4.0b5.post2` and a simulated skylight with sliders of 8, 12 and 16 bits: reading the status, moving each screen separately, light commands, and the direction setting for both wiring directions.
* In use on an installation with two Illumy DNS skylights (firmware 11776 and 12290) on Home Assistant 2026.10.4.
* Not tested with other Luxlight products or other firmware versions.

## Troubleshooting

* **Everything `unavailable` and `negative shift count` in the log.** The corrections are not active. Check that `cover.py` contains the word `Illumy` and that the last line of `__init__.py` imports `cover`. If not, another version of the integration has been installed over this one. Install this version again.
* **A skylight is unreachable now and then.** Usually Bluetooth range or interference. Messages such as `Failed to connect` or `was not found` in the log point to this. Reload the network via Settings, Devices and services, or place a Bluetooth proxy closer to the skylight.
* **The lighting works, but the covers are missing.** Another version of the integration has been installed over this one. Install this version again.
* **A screen moves the wrong way.** Switch on the setting for that screen, see *Direction of the screens*.
* **The message `casambi-bt-skk=unknown` at startup.** Harmless. Only reading the version number of the library fails.

## Maintenance

### Taking over changes from the original

```bash
git clone https://github.com/ReonSmits/Luxlight-dakramen
cd Luxlight-dakramen
git remote add upstream https://github.com/Superkikim/casambi-bt-hass
git fetch upstream
git merge upstream/main
```

After merging, check that `cover.py` still contains `_safe_set_state_from_bytes`, `_slider_preserving_get_state_as_bytes` and `CasambiSliderCover`, that `switch.py` still calls `async_setup_illumy_switch`, and that the last line of `__init__.py` is still there. Keep this `README.md` and put the upstream one in `UPSTREAM_README.md`. Check that the `domain` in `manifest.json` is still `casambi_bt` and raise the version. Run `ruff check .` before pushing.

### When the library corrections can be removed

When `casambi-bt-skk` handles more than one slider per device and sliders longer than 8 bits itself. Until then, keep the library version in `manifest.json` at the tested version.

### Known points

* The integration uses `via_device`, which gives a warning in the log and stops working in Home Assistant 2027.8. Before that release it has to be changed to `via_device_id`, or taken over from the original once it is fixed there.
* The entity names *Plissé*, *Zonwering* and the names of the direction settings are fixed in the code and are not translated.

## Credits and licence

This integration builds on the work of [lkempf/casambi-bt-hass](https://github.com/lkempf/casambi-bt-hass) and the forks by rankjie and Superkikim. The Casambi library is [lkempf/casambi-bt](https://github.com/lkempf/casambi-bt) (Apache-2.0), in the `casambi-bt-skk` variant.

The original integration repositories do not contain a licence file. Without a licence, the authors keep all rights to their code. Ask the authors for permission before distributing this integration to others or using it commercially.

This project is not affiliated with Casambi.
