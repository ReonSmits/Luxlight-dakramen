"""Settings for Luxlight Illumy DNS skylights.

Each screen (plissé, zonwering) of an Illumy DNS gets a configuration switch
that tells the integration the screen is wired in reverse. The cover entities
in cover.py use it to report 100 = open and 0 = closed for every screen.
"""

from __future__ import annotations

from typing import Any

from CasambiBt import Unit

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import CasambiApi
from .const import DOMAIN
from .cover import (
    CONF_SLIDER_MAX_IS_OPEN,
    slider_direction_signal,
    slider_key,
    slider_names,
)
from .entities import CasambiUnitEntity, TypedEntityDescription


async def async_setup_entry_switch(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create one direction switch per screen of every Illumy DNS."""
    casa_api: CasambiApi = hass.data[DOMAIN][config_entry.entry_id]
    async_add_entities(
        CasambiSliderDirectionSwitch(casa_api, unit, index, name)
        for unit in casa_api.get_units()
        for index, _ctrl, name in slider_names(unit)
    )


class CasambiSliderDirectionSwitch(CasambiUnitEntity, SwitchEntity):
    """On when the screen is wired in reverse (slider maximum = open).

    The setting is stored in the options of the config entry, so it is kept
    across restarts and is available as soon as the integration starts.
    Changing it does not move the screen.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:swap-vertical"

    def __init__(self, api: CasambiApi, unit: Unit, index: int, name: str) -> None:
        """Initialise the direction switch for one screen."""
        desc = TypedEntityDescription(
            key=unit.uuid,
            name=f"{name} omgekeerd",
            entity_type=f"slider-reverse-{index}",
        )
        super().__init__(api, desc, unit)
        self._key = slider_key(unit, index)

    @property
    def available(self) -> bool:
        """Return True: the setting can also be changed while the unit is offline."""
        return True

    @property
    def is_on(self) -> bool:
        """Return True when the screen is marked as wired in reverse."""
        options = self._api.conf_entry.options
        return self._key in options.get(CONF_SLIDER_MAX_IS_OPEN, [])

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Mark the screen as wired in reverse."""
        self._store(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Mark the screen as wired the normal way."""
        self._store(False)

    def _store(self, wired_in_reverse: bool) -> None:
        entry = self._api.conf_entry
        keys = set(entry.options.get(CONF_SLIDER_MAX_IS_OPEN, []))
        if wired_in_reverse:
            keys.add(self._key)
        else:
            keys.discard(self._key)
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_SLIDER_MAX_IS_OPEN: sorted(keys)}
        )
        async_dispatcher_send(self.hass, slider_direction_signal(entry.entry_id))
        self.async_write_ha_state()
