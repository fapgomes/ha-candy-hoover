"""Errors raised by the API modules."""


class CandyHooverError(Exception):
    """Base class for every error this package raises."""


class CandyHooverConnectionError(CandyHooverError):
    """The appliance could not be reached, or did not answer in time."""


class CandyHooverResponseError(CandyHooverError):
    """The appliance answered with something that cannot be understood."""


class KeyNotFoundError(CandyHooverError):
    """The XOR key of an encrypted response could not be recovered."""
