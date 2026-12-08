"""Constants for the Candy and Hoover Appliances integration."""

from datetime import timedelta

from .api.const import ApplianceType

DOMAIN = "candy_hoover"

CONF_ENCRYPTION = "encryption"
CONF_KEY = "key"
CONF_APPLIANCE_TYPE = "appliance_type"

UPDATE_INTERVAL = timedelta(seconds=60)
MANUFACTURER = "Candy / Hoover"

APPLIANCE_NAMES: dict[ApplianceType, str] = {
    ApplianceType.WASHING_MACHINE: "Washing machine",
    ApplianceType.TUMBLE_DRYER: "Tumble dryer",
    ApplianceType.OVEN: "Oven",
    ApplianceType.DISHWASHER: "Dishwasher",
}
