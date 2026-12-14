# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.10.0] - 2026-12-14

### Added

- The dashboard card for a washing machine comes with the integration. It was
  the separate `ha-candy-hoover-card` repository, which is now archived; this
  is its version 0.4.0, under the version of the integration. Home Assistant
  serves it at `/candy_hoover/card/<version>/` and adds it to the dashboard
  resources by itself, replacing the card of an older release, and takes it
  away with the last appliance. Dashboard resources kept in YAML are left
  alone: the README says what to add there. If you installed the card on its
  own before, remove it from the Marketplace.

### Changed

- The encryption key, when it has to be typed in, goes into a password field
  instead of being shown in clear text.

### Fixed

- The auto dosing switches no longer write a guess. The machine takes the
  detergent and the softener setting in one command, and when it reported only
  one of them, switching that one sent the other as off. Both switches are now
  unavailable while either setting is not reported.

## [0.9.0] - 2026-12-10

### Added

- **Cycles** sensor for washing machines: the programs Home Assistant saw
  finish since the sensor was added, with the count of each program in its
  `programs` attribute and the day the count began in `since`. The counters
  the machine has were read at zero on a Hoover AXI 10 kg that washes every
  day, so the count is kept in Home Assistant, starts at zero and does not
  match the number in the manufacturer's app. A stopped program and Keep
  Fresh are not counted.
- A blueprint, `blueprints/automation/candy_hoover/washing_machine_notifications.yaml`,
  that sends a notification to a phone with the Home Assistant app when the
  washing machine finishes a wash, reports an error, or says that a tank is
  empty. The README has a button to import it.

## [0.8.0] - 2026-12-09

### Added

- **App recipe** sensor (diagnostic): the identifier of a program the
  manufacturer's app sent as a recipe, such as `D_4`, and unknown while there
  is none. Some programs of that app, as those of the special care list of a
  Hoover AXI 10 kg, are not programs the machine has by number: the app sends
  the whole program. A recipe cannot be started from Home Assistant.

### Changed

- While a recipe is loaded, the **Program name**, **Temperature** and **Spin
  speed** sensors are unknown. The machine goes on reporting the number, the
  code and the values of the program it had before, which say nothing of what
  the recipe does.

### Fixed

- **Start** and the `start_program` action refuse to start Keep Fresh with a
  delay. On a Hoover AXI 10 kg, after a delayed Keep Fresh was cancelled,
  every later start, from Home Assistant or from the manufacturer's app, armed
  that Keep Fresh again instead of the program sent, until the machine was
  switched off and on. Without a delay the program is sent as before.

## [0.7.0] - 2026-12-09

Seventeen programs of the Hoover AXI 10 kg are known, a start is checked on
the machine, and the entities tell a dashboard card more.

### Added

- Eleven more known programs for the Hoover AXI 10 kg with auto dosing: Wool,
  Whites, Eco Cottons, All in one 59 min, Rapid 44 min, Rapid 14 min,
  Hygiene 60 °C, Baby Clothes, Jeans, Intensive 40 °C and Synthetics and
  Coloureds. With the six from before that makes seventeen.
- After a start, the machine is read again to see that it reports the program
  it was sent. If after some fifteen seconds it still reports another one, the
  start is cancelled and an error says so. This goes for the **Start** button
  and for the `start_program` action. A machine was seen to go on with the
  program it had, whatever it was sent.
- **Keep Fresh** is a state of its own in the **State** sensor: the tumbling
  that keeps a finished wash fresh until the door is opened. It is recognised
  on the Hoover AXI 10 kg, and can be stopped but not started from Home
  Assistant yet.
- **Program name** sensor: the name of the program the machine reports, as you
  saved it, or failing that the name of the known program with those numbers.
- The **Remaining time** sensor has a `total_minutes` attribute with the
  duration of the whole program, kept through a restart of Home Assistant.
- The **Program** selector has attributes that say which known program is
  chosen, the model it was read from, the load it takes in kilograms where
  that is known, and a description of the program in English and Portuguese.
- README: a section for authors of dashboard cards, more pictures of the
  device page and of the programs menu, and the load of each known program.

### Changed

- A start that the machine does not confirm is now cancelled, as said above.
  On a model that reports a program under another number than the one it
  takes in a command, **Start** would fail with that error: please open an
  issue if it does.

### Fixed

- A program the manufacturer's app sent as a recipe, as those of its special
  care list, is not shown as Keep Fresh.

## [0.6.1] - 2026-12-09

### Fixed

- **Add known programs** names the model its programs were read from, the
  Hoover AXI 10 kg with auto dosing, instead of the vague "Hoover washer-dryer
  with auto dosing".

## [0.6.0] - 2026-12-09

### Added

- Washing machine: **Add known programs** in **Configure**. Choose the model,
  then tick the programs to save, with the values the manufacturer's app uses.
  Six programs are known for one machine so far, a Hoover washing machine with
  auto dosing: Total Care, Eco 20 °C, Delicates, Rinse, Drain + Spin and
  Rapid 30 min. Names follow the language of Home Assistant.
- **Soil level** selector on the device page, for programs saved with a soil
  level. **Start** sends the level chosen there.
- **Detergent tank empty** and **Softener tank empty** sensors, on machines
  with dosing tanks.
- **Start** warns first when the machine doses from a tank it reports as
  empty, as the manufacturer's app does. Pressing it again within a minute
  starts anyway.

### Changed

- The **Program duration** sensor is unknown once a soil level other than the
  one the program was saved with is chosen, as the duration is then another.

## [0.5.0] - 2026-12-08

The auto dosing command and the soil level are checked on a real washing
machine.

### Added

- Washing machine: **Detergent auto dosing** and **Softener auto dosing**
  switches, on machines with dosing tanks. It is a setting of the machine, kept
  for every program that follows.
- Saved programs keep the soil level the machine reports, and the **Start**
  button sends it. Without a soil level, a machine ran a shorter wash than the
  one its own app starts.
- `start_program` action: optional `soil_level` field.
- Saved programs keep the duration the machine reports, and a **Program
  duration** sensor shows it for the chosen program.

### Changed

- Programs saved with an earlier version have no soil level and no duration.
  Change them with **Configure** on the appliance to fill these in.

## [0.4.1] - 2026-12-08

### Changed

- The device page cut values short beside the sliders. The spin speed number
  now has its unit in its name, **Spin speed (rpm)**, and the **Start delay**
  counts in hours, in steps of half an hour.
- The temperature, the spin speed and the delay are stored together with the
  chosen program. What was set in 0.4.0 is not carried over.

### Fixed

- The **Program** selector read "unknown" until a program was chosen. It now
  starts on the first saved program, with the temperature and the spin speed
  that one was saved with.

## [0.4.0] - 2026-12-08

A start with no delay is not yet checked on a real machine.

### Added

- Washing machine: programs can be saved under names of your choice, with
  **Configure** on the appliance. The machine does not list its programs, so
  adding one reads the number, the code, the temperature and the spin speed of
  the program selected on the machine at that moment.
- Washing machine: a **Program** selector with the saved programs, numbers for
  the temperature, the spin speed and the start delay, and a **Start** button,
  to start a program from the device page. Choosing a program takes on the
  temperature and the spin speed it was saved with. Start is available while
  the machine is idle, remote control is on and a program is chosen.
- The diagnostics include the saved programs.

## [0.3.0] - 2026-12-08

Stopping a program and starting one after a delay are now checked on a real
washing machine. Pause, resume and a start with no delay are not yet.

### Added

- `start_program` action: `temperature` and `spin_speed` fields, to choose the
  washing temperature and the spin speed of the program.
- Washing machine: diagnostic sensor with the program code, which the action
  needs.

### Changed

- **Breaking:** the `start_program` action now requires `temperature` and
  `spin_speed`, and takes `delay` in steps of 30 minutes. The machine does not
  fall back to the usual values of the program: sent no temperature and no
  spin speed, it washes cold and does not spin. Automations that call the
  action have to be updated.
- The Pause button is available only while a program is running and the Resume
  button only while one is paused. To the machine, resume is the same command
  as start: sent while it is idle, it starts the program selected on the dial.
- No button is available, and the action does not run, while remote control is
  off on the machine.

### Fixed

- The `start_program` action started the program selected on the dial of the
  machine at once, ignoring the program and the delay it was given. The command
  now goes in the form a real washing machine accepts.
- The Delayed start sensor showed a value that kept counting down while no
  delayed start was set. It now shows 0.
- The temperature is shown in whole degrees.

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
