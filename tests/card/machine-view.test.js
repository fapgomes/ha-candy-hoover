import { test } from "node:test";
import assert from "node:assert/strict";
import { findRoles } from "../../custom_components/candy_hoover/www/entities.js";
import { machineView } from "../../custom_components/candy_hoover/www/view.js";
import { NO_TANKS, OLD_INTEGRATION, makeHass, washingMachine } from "./fake-hass.js";

const at = (hours, minutes) => new Date(2026, 11, 9, hours, minutes);

function view(options, now = at(11, 19)) {
  const hass = makeHass(washingMachine(options));
  return machineView(hass, findRoles(hass, "machine1"), now);
}

const running = {
  state: { state: "running" },
  phase: { state: "rinse" },
  remaining: { state: "23", attributes: { total_minutes: 30 } },
  pause: { state: "unknown" },
};

const actionsOf = (v) => v.actions.map(({ action, enabled }) => `${action}:${enabled}`);

test("running shows the time left, the end and the progress", () => {
  const v = view({ set: running });
  assert.equal(v.kind, "running");
  assert.equal(v.phaseText, "rinse");
  assert.equal(v.remainingMinutes, 23);
  assert.ok(Math.abs(v.progress - 7 / 30) < 1e-9);
  assert.deepEqual(v.endsAt, at(11, 42));
  assert.deepEqual(actionsOf(v), ["pause:true", "stop:true"]);
});

test("progress stays between 0 and 1", () => {
  assert.equal(view({ set: { ...running, remaining: { state: "40", attributes: { total_minutes: 30 } } } }).progress, 0);
  assert.equal(view({ set: { ...running, remaining: { state: "0", attributes: { total_minutes: 30 } } } }).progress, 1);
});

test("integration 0.6.1: no progress and no program name, and nothing breaks", () => {
  const v = view({
    set: { ...running, remaining: { state: "23", attributes: { total_minutes: undefined } } },
    omit: OLD_INTEGRATION,
  });
  assert.equal(v.progress, null);
  assert.equal(v.programName, null);
  assert.equal(v.remainingMinutes, 23);
});

test("paused offers resume and stop, and no end time", () => {
  const v = view({ set: { ...running, state: { state: "paused" }, pause: { state: "unavailable" }, resume: { state: "unknown" } } });
  assert.equal(v.kind, "paused");
  assert.deepEqual(actionsOf(v), ["resume:true", "stop:true"]);
  assert.equal(v.endsAt, null);
});

test("a delayed start shows when it starts and ends, and cancels with stop", () => {
  const set = {
    state: { state: "delayed_start_programmed" },
    delayedStart: { state: "150" },
    remaining: { state: "0", attributes: { total_minutes: 30 } },
  };
  const v = view({ set }, at(11, 30));
  assert.equal(v.kind, "delayed");
  assert.deepEqual(v.startsAt, at(14, 0));
  assert.deepEqual(v.endsAt, at(14, 30));
  assert.deepEqual(v.actions, [{ action: "cancel_start", entityId: "button.maquina_parar", enabled: true }]);
  const unknownTotal = view({ set: { ...set, remaining: { state: "0", attributes: { total_minutes: null } } } }, at(11, 30));
  assert.equal(unknownTotal.endsAt, null);
});

test("finished says since when, and Keep Fresh is off until the integration has it", () => {
  const set = { state: { state: "finished", last_changed: "2026-12-09T11:42:00.000Z" } };
  const v = view({ set });
  assert.equal(v.kind, "finished");
  assert.deepEqual(v.since, new Date("2026-12-09T11:42:00.000Z"));
  assert.deepEqual(v.actions, [{ action: "keep_fresh", entityId: null, enabled: false }]);
  const withButton = view({ set, omit: [] });
  assert.deepEqual(withButton.actions, [{ action: "keep_fresh", entityId: "button.maquina_keep_fresh", enabled: true }]);
});

test("Keep Fresh only offers stop and has no progress", () => {
  const v = view({ set: { state: { state: "keep_fresh", last_changed: "2026-12-09T11:43:00.000Z" } } });
  assert.equal(v.kind, "keep_fresh");
  assert.deepEqual(v.since, new Date("2026-12-09T11:43:00.000Z"));
  assert.deepEqual(actionsOf(v), ["stop:true"]);
  assert.equal(v.progress, null);
});

test("error shows the code and offers stop", () => {
  const v = view({ set: { state: { state: "error" }, errorCode: { state: "5" } } });
  assert.equal(v.errorCode, "5");
  assert.deepEqual(actionsOf(v), ["stop:true"]);
});

test("an unavailable machine is off, with nothing to do or warn of", () => {
  const v = view({ set: { state: { state: "unavailable" }, detergentEmpty: { state: "on" } } });
  assert.equal(v.kind, "off");
  assert.deepEqual(v.actions, []);
  assert.equal(v.tankWarning, null);
});

test("remote control off is reported, and unavailable buttons are disabled", () => {
  const v = view({ set: { ...running, remoteControl: { state: "off" }, pause: { state: "unavailable" } } });
  assert.equal(v.remoteOff, true);
  assert.deepEqual(actionsOf(v), ["pause:false", "stop:true"]);
});

test("a tank warns only when it is empty and the machine doses from it", () => {
  assert.equal(view({ set: { detergentEmpty: { state: "on" } } }).tankWarning, "detergent_tank_empty");
  assert.equal(view({ set: { detergentEmpty: { state: "on" }, detergentDosing: { state: "off" } } }).tankWarning, null);
  assert.equal(view({ set: { softenerEmpty: { state: "on" } } }).tankWarning, "softener_tank_empty");
  assert.equal(view({ set: { detergentEmpty: { state: "on" }, softenerEmpty: { state: "on" } } }).tankWarning, "tanks_empty");
  assert.equal(view({ omit: NO_TANKS }).tankWarning, null);
});

test("idle offers start", () => {
  assert.deepEqual(actionsOf(view()), ["start:true"]);
});

test("the program name is left out when the integration does not know it", () => {
  assert.equal(view({ set: { programName: { state: "unknown" } } }).programName, null);
  assert.equal(view().programName, "Rápido 30 min");
});

test("a recipe sent by the app is said so, not named after the program before it", () => {
  const v = view({ set: { ...running, recipe: { state: "D_4" }, programName: { state: "unknown" } } });
  assert.equal(v.appRecipe, true);
  assert.equal(v.programName, null);
  assert.equal(view({ set: running }).appRecipe, false);
  assert.equal(view({ set: running, omit: OLD_INTEGRATION }).appRecipe, false);
});

test("the temperature of the run is kept in Celsius, with the unit Home Assistant shows it in", () => {
  const fahrenheit = view({ set: { ...running, runTemperature: { state: "104", attributes: { unit_of_measurement: "°F" } } } });
  assert.equal(fahrenheit.runTemperature, 40);
  assert.equal(fahrenheit.temperatureUnit, "°F");
  const celsius = view({ set: running });
  assert.equal(celsius.runTemperature, 30);
  assert.equal(celsius.temperatureUnit, "°C");
});
