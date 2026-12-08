"""Constants for the Candy and Hoover Appliances integration."""

from datetime import timedelta

from .api.const import ApplianceType

DOMAIN = "candy_hoover"

CONF_ENCRYPTION = "encryption"
CONF_KEY = "key"
CONF_APPLIANCE_TYPE = "appliance_type"

CONF_PROGRAMS = "programs"

MAX_TEMPERATURE = 90
MAX_SPIN_SPEED = 1600
MAX_DELAY_MINUTES = 1440
MAX_SOIL_LEVEL = 9

UPDATE_INTERVAL = timedelta(seconds=60)
MANUFACTURER = "Candy / Hoover"

APPLIANCE_NAMES: dict[ApplianceType, str] = {
    ApplianceType.WASHING_MACHINE: "Washing machine",
    ApplianceType.TUMBLE_DRYER: "Tumble dryer",
    ApplianceType.OVEN: "Oven",
    ApplianceType.DISHWASHER: "Dishwasher",
}
