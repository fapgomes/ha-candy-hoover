"""Protocol constants shared by the API modules."""

from enum import StrEnum


class Encryption(StrEnum):
    """How an appliance encodes its responses and expects its commands."""

    PLAIN = "plain"
    HEX = "hex"
    XOR = "xor"


class ApplianceType(StrEnum):
    """Kinds of appliance the local API is known to serve."""

    WASHING_MACHINE = "washing_machine"
    TUMBLE_DRYER = "tumble_dryer"
    OVEN = "oven"
    DISHWASHER = "dishwasher"


# Top-level key of a status response, per appliance type.
STATUS_KEYS: dict[str, ApplianceType] = {
    "statusLavatrice": ApplianceType.WASHING_MACHINE,
    "statusTD": ApplianceType.TUMBLE_DRYER,
    "statusForno": ApplianceType.OVEN,
    "statusDWash": ApplianceType.DISHWASHER,
}
