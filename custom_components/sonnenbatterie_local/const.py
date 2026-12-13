"""Constants for sonnenBatterie Local."""
from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "sonnenbatterie_local"
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 5
CONFIGURATIONS_MAX_AGE = 600
LATESTDATA_MAX_AGE = 120
SITE_DATA_MAX_AGE = 600
DEFAULT_NAME = "sonnenBatterie Local"
