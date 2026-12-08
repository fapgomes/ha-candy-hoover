# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-08

### Added

- Washing machine: sensors for the delayed start, the program number, the
  temperature and the spin speed of the selected program, and a diagnostic
  sensor with the error code. The temperature is the one the program is set
  to, not a measurement of the water.

## [0.1.0] - 2026-12-08

First public version. Reading follows the protocol as the community documented
it. Control (the buttons and the `start_program` action) is not yet validated on
real hardware.

### Added

- Local integration for Candy and Hoover appliances that speak the Simply-Fi /
  Wizard HTTP protocol, with no cloud account.
- Config flow that asks only for the address of the appliance. It detects
  whether the appliance sends plain, hex-encoded or encrypted text, recovers the
  encryption key, and identifies the kind of appliance. The key is asked for
  only when it cannot be recovered.
- Reconfigure flow to change the address of an appliance without removing it.
- Washing machine: state, phase and remaining time sensors, a remote control
  binary sensor, and buttons to pause, resume and stop.
- `candy_hoover.start_program` action to start a washing machine program, with
  an optional program code and a delayed start of up to 24 hours.
- Tumble dryer, oven and dishwasher: a state sensor each.
- Diagnostics download, with the address and the encryption key hidden.
- Requests to an appliance are spaced at least 3 seconds apart, and the status
  is read once a minute.
- English and Portuguese translations.
- Repository layout ready for the Home Assistant Marketplace. Needs Home
  Assistant 2026.9.0 or newer.
