import { test } from "node:test";
import assert from "node:assert/strict";
import { findRoles, findWashingMachines, resolveDevice } from "../../custom_components/candy_hoover/www/entities.js";
import { IDS, NO_TANKS, combine, makeHass, washingMachine } from "./fake-hass.js";

test("findRoles finds every role by translation key, whatever the entity_id", () => {
  const hass = makeHass(washingMachine({ omit: [] }));
  assert.deepEqual(findRoles(hass, "machine1"), IDS);
});

test("the sensor and the number without a key are the temperatures", () => {
  const roles = findRoles(makeHass(washingMachine()), "machine1");
  assert.equal(roles.runTemperature, "sensor.maquina_temperatura");
  assert.equal(roles.temperature, "number.maquina_temperatura");
});

test("entities of another platform or another device are left out", () => {
  const machine = washingMachine();
  machine.entities["sensor.other_state"] = { entity_id: "sensor.other_state", device_id: "machine1", platform: "other", translation_key: "machine_state" };
  const hass = combine("en", machine, washingMachine({ deviceId: "machine2", suffix: "_2" }));
  assert.deepEqual(findRoles(hass, "machine1"), findRoles(makeHass(washingMachine()), "machine1"));
});

test("a machine without tanks has no tank or dosing roles", () => {
  const roles = findRoles(makeHass(washingMachine({ omit: NO_TANKS })), "machine1");
  for (const role of NO_TANKS) assert.equal(roles[role], undefined, role);
});

test("resolveDevice takes the only washing machine", () => {
  assert.deepEqual(resolveDevice(makeHass(washingMachine()), {}), { deviceId: "machine1" });
});

test("resolveDevice asks to choose when there are two machines", () => {
  const hass = combine("en", washingMachine(), washingMachine({ deviceId: "machine2", suffix: "_2" }));
  assert.deepEqual(resolveDevice(hass, {}), { error: "choose_machine" });
  assert.deepEqual(resolveDevice(hass, { device_id: "machine2" }), { deviceId: "machine2" });
});

test("resolveDevice reports when there is no machine", () => {
  assert.deepEqual(resolveDevice(makeHass(), {}), { error: "no_machine" });
});

test("resolveDevice reports a device that no longer exists", () => {
  assert.deepEqual(resolveDevice(makeHass(washingMachine()), { device_id: "gone" }), { error: "machine_missing" });
});

test("a tumble dryer is not a washing machine", () => {
  const dryer = {
    entities: { "sensor.dryer_state": { entity_id: "sensor.dryer_state", device_id: "dryer", platform: "candy_hoover", translation_key: "machine_state" } },
    states: {},
    devices: { dryer: { id: "dryer", name: "Dryer", name_by_user: null } },
  };
  const hass = combine("en", dryer, washingMachine());
  assert.deepEqual(findWashingMachines(hass), [{ deviceId: "machine1", name: "Máquina" }]);
});
