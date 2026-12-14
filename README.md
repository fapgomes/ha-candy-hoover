# Candy and Hoover Appliances for Home Assistant

A local integration for Candy and Hoover appliances that speak the Simply-Fi /
Wizard HTTP protocol on your own network. It reads the state of the appliance
and can start, pause, resume and stop a washing machine, also from a dashboard
card that comes with it. No cloud account is involved.

> This is an unofficial community project. It is not affiliated with, endorsed
> by or supported by Candy, Hoover or Haier.

## Supported appliances

| Appliance | What you get |
| --- | --- |
| Washing machine or washer-dryer | State, phase, remaining time, delayed start, program, temperature, spin speed, program code and error code, a remote control indicator, a selector of your saved programs with their temperature, spin speed, soil level and start delay, a list of known programs to save without typing them in, buttons to start, pause, resume and stop, an action to start a program and, on machines with dosing tanks, auto dosing switches and empty tank warnings |
| Tumble dryer | State |
| Oven | State |
| Dishwasher | State |

Reading, stopping, starting a program with a delay, the soil level, the auto
dosing switches and the detergent tank warning are checked on one real machine,
a Hoover AXI 10 kg with auto dosing. **Pause and resume are not yet checked on
real hardware, and other models may take the start command in a different
form.** If your machine does not do what you asked, please report it in an
issue with the diagnostics.

The appliance has to answer on its local HTTP interface, at
`http://<address>/http-read.json?encrypted=1`. Appliances that do not answer
there, such as those that only work through the hOn app, cannot be used with
this integration.

## Requirements

- Home Assistant 2026.9.0 or newer.
- The appliance connected to your Wi-Fi and switched on. These appliances leave
  the network when they are switched off.
- A fixed address for the appliance (a DHCP reservation in your router).

## Installation

### With the Marketplace (recommended)

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=fapgomes&repository=ha-candy-hoover&category=integration)

The Marketplace is part of Home Assistant 2026.11 and newer.

1. Click the button above. If the Marketplace does not know this repository
   yet, go to **Settings > Marketplace**, select **Add from link** in the
   upper-right corner, enter `https://github.com/fapgomes/ha-candy-hoover` under
   **GitHub link**, and select **Add**.
2. Install **Candy and Hoover Appliances** and restart Home Assistant. Reload
   the browser to get the [dashboard card](#dashboard-card) that comes with it.

### Manual

Copy the `custom_components/candy_hoover` directory into the
`custom_components` directory of your Home Assistant configuration, and restart
Home Assistant.

## Configuration

1. Switch the appliance on.
2. Go to **Settings > Devices & services > Add integration** and choose
   **Candy and Hoover Appliances**.
3. Enter the address of the appliance, for example `192.0.2.10`.

The integration works out the rest: whether the appliance sends plain text,
hex-encoded text or encrypted text, the encryption key when there is one, and
which kind of appliance it is. If the key cannot be recovered, you are asked for
it; it has 16 characters.

If the address of the appliance changes, open the integration entry and choose
**Reconfigure**. There is no need to remove and add it again.

The appliance is read once a minute. While it is switched off its entities show
as unavailable, and they come back by themselves when it is switched on.

## Entities

Washing machine:

| Entity | Kind | Notes |
| --- | --- | --- |
| State | Sensor | Idle, running, paused, choosing delayed start, delayed start set, error, finished, Keep Fresh |
| Phase | Sensor | Prewash, wash, rinse, last rinse, spin, drying, steam and others |
| Remaining time | Sensor | Minutes; 0 when no program is running. Its `total_minutes` attribute is how long the whole program takes; see [For dashboards](#for-dashboards) |
| Delayed start | Sensor | Minutes until the program starts; 0 when no delayed start is set |
| Program | Sensor | Number of the selected program |
| Program name | Sensor | Name of the selected program: the one you saved it under, or the name of the known program with that number and code; unknown for any other, and for a recipe of the app |
| Cycles | Sensor | Programs seen to finish since the sensor was added, counted by Home Assistant; its `programs` attribute has them by program; see [For dashboards](#for-dashboards) |
| Temperature | Sensor | Temperature of the selected program, in °C; it is not a measurement of the water. Unknown for a recipe of the app |
| Spin speed | Sensor | Spin speed of the selected program, in rpm. Unknown for a recipe of the app |
| Program duration | Sensor | Minutes the program chosen in the **Program** selector takes, as the machine reported them when it was saved; unknown once another soil level is chosen |
| Program code | Sensor (diagnostic) | Code of the selected program, needed to start it from Home Assistant |
| App recipe | Sensor (diagnostic) | Identifier of the program the manufacturer's app sent as a recipe, such as `D_4`; unknown while there is none |
| Error code | Sensor (diagnostic) | Code the machine reports; 0 when there is no error |
| Remote control | Binary sensor | On when the machine accepts commands |
| Program | Select | The saved program to start; see [Programs](#programs) |
| Temperature | Number | Temperature the chosen program is started with, in °C |
| Spin speed (rpm) | Number | Spin speed the chosen program is started with |
| Soil level | Select | Light, normal or heavy, for a chosen program that was saved with a soil level; unavailable for the others |
| Start delay | Number | Hours to wait before the program starts, in steps of half an hour |
| Start | Button | Starts the chosen program; available while the machine is idle and a program is chosen. Warns first when a tank the machine doses from is empty, and cancels the start if the machine does not confirm the program |
| Detergent tank empty, Softener tank empty | Binary sensors | On machines with dosing tanks: on when the machine reports the tank as used up |
| Detergent auto dosing, Softener auto dosing | Switches (configuration) | On machines with dosing tanks: whether the machine doses from each tank. A setting of the machine, kept for every program that follows |
| Pause | Button | Available while a program is running |
| Resume | Button | Available while a program is paused |
| Stop | Button | Stops the program, or cancels a delayed start |

The buttons are unavailable while remote control is off on the machine.

On the device page, with the machine idle:

![The sensors of the washing machine on its device page](https://raw.githubusercontent.com/fapgomes/ha-candy-hoover/main/docs/images/device-sensors.png)

![The auto dosing switches and the diagnostic entities on the device page](https://raw.githubusercontent.com/fapgomes/ha-candy-hoover/main/docs/images/device-configuration-diagnostic.png)

**Keep Fresh** is the function the manufacturer's app offers when a wash has
finished, to keep the laundry fresh until it is taken out. It goes on until the
machine is stopped, and all that time the machine reports a running program in
its last rinse with one minute left. The integration shows it as a state of its
own instead, with the phase stopped and no remaining time, and only **Stop** is
available. It is recognised by the program number and code read on a Hoover AXI
10 kg, 15 and 41, and there is no button to start it from Home Assistant yet.
A start of that program with a delay is refused: on that machine, after a
delayed Keep Fresh was cancelled, every later start, from Home Assistant or
from the manufacturer's app, armed that Keep Fresh again instead of the
program sent, until the machine was switched off and on.

Some programs of the manufacturer's app are not programs the machine has by
number: the app sends the whole program, as a **recipe**. Those of the special
care list of a Hoover AXI 10 kg are such. The machine then reports the
identifier of the recipe, and goes on reporting the number, the code, the
temperature and the spin speed of the program it had before. So while a recipe
is loaded **App recipe** shows its identifier, and **Program name**,
**Temperature** and **Spin speed** are unknown instead of describing another
program. A recipe cannot be started from Home Assistant.

Tumble dryer, oven and dishwasher each have a **State** sensor.

## Programs

The machine does not list its programs: it only reports the number and the code
of the one selected on it. So the programs you want to start from Home Assistant
are saved once, each under a name of your choice:

1. Select the program on the machine.
2. Go to **Settings > Devices & services > Candy and Hoover Appliances** and
   select **Configure** on the washing machine.
3. Choose **Add a program**. The form opens with the number, the code, the
   temperature, the spin speed, the soil level and the duration the machine
   reports for the program selected on it at that moment. Give it a name and
   save.

![The form that adds a program, filled in with what the machine reports](https://raw.githubusercontent.com/fapgomes/ha-candy-hoover/main/docs/images/add-program.png)

Repeat for each program. The same menu changes and removes saved programs.

![The menu that adds, changes and removes saved programs](https://raw.githubusercontent.com/fapgomes/ha-candy-hoover/main/docs/images/programs-menu.png)

A machine in remote control reports the last program it was sent, not the
position of its dial. A program scheduled from the manufacturer's app is
reported as well, so that is another way to bring one into the form.

### Known programs

**Configure** also offers **Add known programs**. The numbers and codes of a
program belong to a model, and the machine does not report which model it is,
so you first choose yours. Then tick the programs you want: they are saved with
the values the manufacturer's app uses, read from a real machine while that app
started them. Their names come in the language of Home Assistant where there is
a translation, and can be changed afterwards. The menu shows **Add known
programs** only while there is a known program you have not saved yet.

Programs are known for one model so far, the Hoover AXI 10 kg with auto dosing.
The first time you start one of them, check on the machine that it is the
program you expected.

| Program | Key | Number | Code | Temperature | Spin speed | Soil level | Duration | Load |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Total Care | `total_care` | 10 | 18 | 30 °C | 1000 rpm |  | 120 min | 5 kg |
| Eco 20 °C | `eco_20` | 1 | 11 | 20 °C | 1000 rpm | 2 | 127 min | 10 kg |
| Delicates | `delicates` | 2 | 4 | 30 °C | 400 rpm |  | 56 min | 2.5 kg |
| Rinse | `rinse` | 3 | 35 |  | 1000 rpm |  | 28 min | 10 kg |
| Drain + Spin | `drain_spin` | 4 | 129 |  | 1000 rpm |  | 10 min | 10 kg |
| Rapid 30 min | `rapid_30` | 13 | 71 | 30 °C | 1000 rpm |  | 30 min | 2.5 kg |
| Wool | `wool` | 6 | 5 | 30 °C | 800 rpm |  | 48 min |  |
| Whites | `whites` | 7 | 65 | 60 °C | 1000 rpm | 3 | 174 min | 10 kg |
| Eco Cottons | `eco_cottons` | 8 | 2 | 40 °C | 1400 rpm | 3 | 316 min | 10 kg |
| All in one 59 min | `all_in_one_59` | 11 | 135 | 40 °C | 1000 rpm |  | 59 min | 10 kg |
| Rapid 44 min | `rapid_44` | 12 | 103 | 40 °C | 1000 rpm |  | 44 min |  |
| Rapid 14 min | `rapid_14` | 14 | 39 | 30 °C | 1000 rpm |  | 14 min |  |
| Hygiene 60 °C | `hygiene_60` | 16 | 161 | 60 °C | 1000 rpm |  | 174 min | 6.5 kg |
| Baby Clothes | `baby_clothes` | 17 | 43 | 60 °C | 1000 rpm | 2 | 136 min | 6.5 kg |
| Jeans | `jeans` | 18 | 8 | 40 °C | 1000 rpm |  | 50 min |  |
| Intensive 40 °C | `intensive_40` | 19 | 11 | 40 °C | 1000 rpm | 2 | 127 min | 6.5 kg |
| Synthetics and Coloureds | `synthetics_coloureds` | 5 | 3 | 40 °C | 1000 rpm | 3 | 117 min | 5 kg |

![Known programs, saved and listed by Change a program](https://raw.githubusercontent.com/fapgomes/ha-candy-hoover/main/docs/images/change-program.png)

If your model is not in the list, add your programs one by one as described
above. To have them included here, open an issue with the model and the values
the form shows for each program.

### Your own variants

To make a variant of a program, such as a hotter one, save it again under
another name with the same number and code and your own values. The number and
the code always have to be those of a program the machine has.

To start one, enable remote control on the machine, choose the program in the
**Program** selector of the device page and press **Start**. The selector
starts on the first saved program. Choosing a program fills in the temperature,
the spin speed and the soil level it was saved with; change them, and the start
delay, before pressing **Start** if you want something else. These choices are
kept in Home Assistant, and the machine only learns of them when it is started.

![The controls on the device page, with Rapid 30 min chosen](https://raw.githubusercontent.com/fapgomes/ha-candy-hoover/main/docs/images/device-controls.png)

In this picture **Soil level** is unavailable because Rapid 30 min was saved
without one, and **Start** because the machine has just finished a program and
is not idle yet.

When the machine doses from a tank that it reports as empty, **Start** does not
start at once: it shows a warning, as the manufacturer's app does. Refill the
tank or switch its auto dosing off, or press **Start** again within a minute to
start anyway.

After a start, Home Assistant reads the machine again to see that it reports
the program it was sent. If after some fifteen seconds it still reports another
one, the start is cancelled and an error says so: a machine was seen to go on
with the program it had, whatever it was sent. The same goes for the
`candy_hoover.start_program` action.

## Dashboard card

A dashboard card for a washing machine comes with the integration. It starts a
program the way the manufacturer's app does, and then follows the wash to its
end.

- **Before a wash**: the start screen, in the order of the manufacturer's app.
  Program, temperature, spin speed, soil level (for programs that have one),
  start delay, auto dosing of detergent and softener, how long the program
  takes and when it will end, and **Start**.
- **Empty tanks**: when the machine doses from a tank it reports as empty, the
  card says so before you start, and asks **Start anyway?** when you press
  **Start**.
- **During and after a wash**: the state, the phase, the time left, when it
  ends and how far it is, with the buttons that make sense at that moment.

| State | The card shows | Buttons |
| --- | --- | --- |
| Idle | The start screen | Start |
| Running | Phase, time left, end time, progress, program, temperature and spin speed | Pause, Stop |
| Paused | The same, with the countdown paused | Resume, Stop |
| Delayed start | When it starts, how long until then, when it ends | Cancel start |
| Finished | When it finished, with the day when it was not today | Turn on Keep Fresh, once the integration can |
| Keep Fresh | Since when the laundry has been kept fresh | Stop |
| Error | The error code | Stop |
| Switched off | That the machine leaves the network when it is off | |

While remote control is off on the machine, the card shows everything but its
buttons cannot be pressed.

**History** in the corner of the card lists the last five washes: when each
started, the program, temperature, spin speed, how long it took, and whether it
finished, was stopped or is still going. The title says how many days of
history there were to read. **Repeat** fills in the start screen with the
program, temperature and spin speed of that wash, for a program that is still
saved; pressing **Start** is still up to you.

The washes come from what Home Assistant records of the machine, so they reach
back as far as its recorder keeps states (10 days unless changed with
`purge_keep_days`) and at most 30 days. A wash that was started on the machine
or in the manufacturer's app is there too. The soil level of a wash is not
recorded, so **Repeat** leaves it as the program sets it. A program the
manufacturer's app sent as a recipe shows as **Program sent by the app**, on
the card and in the history, and cannot be repeated.

**Statistics**, next to **History**, works out figures from the same recorded
washes: how many finished and how many were stopped, the average time of a
finished wash, the time spent washing, the most used programs and how many
washes ran cold, up to 30 °C, at 40–50 °C and at 60–90 °C. It starts with what
the **Cycles** sensor counted, which reaches back beyond the days of the
recorder: how many washes reached their end and the most used programs.

**Start** waits, showing **Starting…**, until the integration says whether the
machine took the program, which can take some seconds. It cannot be pressed
again meanwhile.

There are two layouts:

- **List** (the default): everything in view, one line each, like the
  manufacturer's app.
- **Compact**: programs as buttons and the values in a summary. Tap a value to
  change it.

### Adding the card

The integration adds the card to the resources of your dashboards by itself.
After installing or updating the integration and restarting Home Assistant,
reload the browser. Then add the card from the card picker (**Candy and Hoover
washing machine**) and choose the washing machine and the layout in its
settings. With a single washing machine there is nothing to choose.

If your dashboard resources are kept in YAML (`resource_mode: yaml`), Home
Assistant cannot change them, so add the card yourself, with the version of
the integration in its address, and change that version after each update:

```yaml
lovelace:
  resource_mode: yaml
  resources:
    - url: /candy_hoover/card/0.10.0/ha-candy-hoover-card.js
      type: module
```

If you installed the card on its own before, from the `ha-candy-hoover-card`
repository, remove it: that repository is archived, and the browser would load
whichever of the two cards comes first.

The settings of the card, in YAML:

```yaml
type: custom:candy-hoover-card
device_id: <the washing machine>   # optional with a single washing machine
layout: list                       # list (default) or compact
```

| Option | Required | Meaning |
| --- | --- | --- |
| `device_id` | no | The washing machine; needed only when there is more than one |
| `layout` | no | `list` (default) or `compact` |
| `title` | no | Heading of the card; the name of the device by default |

The card finds the entities of the machine by itself, whatever their names. It
shows its own texts in English or Portuguese, following the language of your
user profile. Times, days and numbers follow your profile too: its time
format, its number format and its time zone, the browser's or the server's.
Temperatures are shown in the unit Home Assistant shows them in, such as °F.
States, phases and program descriptions come translated by the integration.

## For dashboards

Some entities carry attributes meant for a dashboard card, such as the one
that comes with the integration, that shows more than the device page does. An attribute without a value is `null`; none of
them comes and goes.

The **Program** selector says what is known of the chosen program beyond what
was saved. A program is recognised by its number and code, so one you saved
under another name, or with another temperature, is still that program:

| Attribute | Value |
| --- | --- |
| `known_program` | Key of the known program, as in the table of [known programs](#known-programs) |
| `known_model` | Key of the model that program belongs to |
| `load_capacity` | The most laundry the program takes, in kg, as the manufacturer's app lists it; left out where that app contradicts itself |
| `description` | Again the key of the known program. Its translation is a sentence or two on what the program is for, which a card gets with `hass.formatEntityAttributeValue(stateObj, "description")` |

The **Program name** sensor has `known_program` and `known_model` too, for the
program the machine reports.

The **App recipe** sensor, with the translation key `recipe`, tells in its
state that the machine has a program the manufacturer's app sent as a recipe.
The program name, the temperature and the spin speed are then unknown, so a
card can say that the program came from the app.

The **Remaining time** sensor has `total_minutes`, the duration of the whole
program, so that a card can draw how far it is. While a delayed start waits,
it is the duration the machine reports for the program to come. Once the
program runs, it is what was left when it was seen to start, at most a minute
late, and it grows if the machine finds it needs longer. It is kept across a
restart of Home Assistant, and `null` when no program runs or waits, during
Keep Fresh, and for a program that was already running when Home Assistant
first saw it.

The **Cycles** sensor counts the programs that Home Assistant saw finish. The
machine has counters of its own, but a machine that washed every day was read
with all of them at zero, so the count starts at zero on the day the sensor is
added, in `since`, and does not match the number in the app of the maker. A
program is counted when it was running, or paused, and is then found finished:
not when it was stopped, and not Keep Fresh. One that ends while Home
Assistant is not running is counted if it was running when Home Assistant
stopped, and missed otherwise. The `programs` attribute lists them, the most
used first:

```yaml
since: "2026-12-10T16:30:00+00:00"
programs:
  - program: 14
    program_code: 39
    recipe: null
    name: Rapid 14 min
    cycles: 12
  - program: null
    program_code: null
    recipe: D_4
    name: null
    cycles: 3
```

The name is the one the **Program name** sensor gave the last time the program
ran, and `null` for a program nobody named. A recipe of the app is counted by
its identifier, without numbers.

## Starting a program from an automation

Remote control has to be enabled on the machine, usually by turning its dial to
the remote control position. Then, in an automation or in **Developer tools >
Actions**, the `start_program` action starts any program by its numbers, saved
or not:

```yaml
action: candy_hoover.start_program
data:
  device_id: <the washing machine>
  program: 11
  program_code: 135
  temperature: 40
  spin_speed: 800
  delay: 60
```

| Field | Required | Meaning |
| --- | --- | --- |
| `device_id` | yes | The washing machine |
| `program` | yes | Program number |
| `program_code` | no | Program code; leave it out if your machine reports none |
| `temperature` | yes | Washing temperature in °C, 0 to 90; 0 is a cold wash |
| `spin_speed` | yes | Spin speed in rpm, 0 to 1600 in steps of 100; 0 is no spin |
| `soil_level` | no | Soil level number, for programs that have one |
| `delay` | no | Minutes to wait before starting, 0 to 1440 in steps of 30; 0 when left out |

The temperature and the spin speed are required because the machine does not
fall back to the usual values of the program: sent neither, it washes cold and
does not spin. For a drying program, send 0 for both. The soil level changes
the wash too: without it, one machine ran a shorter program than the one its
own app starts. The machine is not asked
whether a value suits the program, so choose values the program allows. The
action does not warn of an empty tank; the **Detergent tank empty** and
**Softener tank empty** sensors can be used as conditions.

To find the numbers of a program, select it on the machine: the **Program** and
**Program code** sensors show them.

## Notifications

A blueprint sends a notification to a phone with the Home Assistant app when
the washing machine finishes a wash, reports an error, or says that a tank is
empty.

[![Import the blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ffapgomes%2Fha-candy-hoover%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcandy_hoover%2Fwashing_machine_notifications.yaml)

Import it with the button, or in **Settings > Automations & scenes >
Blueprints > Import blueprint** with this address:

```text
https://github.com/fapgomes/ha-candy-hoover/blob/main/blueprints/automation/candy_hoover/washing_machine_notifications.yaml
```

Then create an automation from it and choose:

| Field | Required | Meaning |
| --- | --- | --- |
| State | yes | The **State** sensor of the washing machine |
| Phone | yes | The phone that gets the notifications |
| Error code | no | The **Error code** sensor, to have the code in the notification of an error |
| Tanks | no | The **Detergent tank empty** and **Softener tank empty** sensors; without them, nothing is sent about the tanks |
| Title and messages | no | The texts, in English unless changed |

Nothing is sent for what the machine is already found doing when Home
Assistant starts, or when a machine that was off answers again: only a change
that Home Assistant saw happen is announced.

## Diagnostics and new models

Go to **Settings > Devices & services > Candy and Hoover Appliances**, open the
appliance, and choose **Download diagnostics**. The file has the settings of the
entry, with the address and the encryption key hidden, and the last status
exactly as the appliance sent it.

If your appliance is not read correctly, or shows a state as unknown, please
[open an issue](https://github.com/fapgomes/ha-candy-hoover/issues) and attach
that file, together with the model of the appliance and what it was doing at the
time.

## Credits

The protocol was worked out and documented by the community, notably in
[ofalvai/home-assistant-candy](https://github.com/ofalvai/home-assistant-candy),
in [MelvinGr/CandySimplyFi-tool](https://github.com/MelvinGr/CandySimplyFi-tool)
and in the Home Assistant community forum. This integration is written from
scratch and shares no code with those projects.

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## License

[GPL-3.0-only](LICENSE).

## Support the project

If this project is useful to you, consider buying me a coffee to help keep it going:

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-fapgomes-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/fapgomes)
