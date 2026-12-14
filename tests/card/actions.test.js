import { test } from "node:test";
import assert from "node:assert/strict";
import { TANK_ERRORS, callService, repeatWash, startProgram, stepValue } from "../../custom_components/candy_hoover/www/actions.js";
import { makeHass } from "./fake-hass.js";

const START = "button.maquina_iniciar";
const press = { type: "call_service", domain: "button", service: "press", target: { entity_id: START }, service_data: {} };
const tankError = { error: { code: "service_validation_error", translation_key: "detergent_tank_empty", message: "empty" } };

test("stepValue moves one step and stays within the limits", () => {
  const temperature = { value: 30, min: 0, max: 90, step: 5 };
  assert.equal(stepValue(temperature, 1), 35);
  assert.equal(stepValue({ ...temperature, value: 90 }, 1), 90);
  assert.equal(stepValue({ ...temperature, value: 0 }, -1), 0);
  assert.equal(stepValue({ value: 2, min: 0, max: 24, step: 0.5 }, 1), 2.5);
  assert.equal(stepValue({ value: 0.5, min: 0, max: 24, step: 0.5 }, 1), 1);
});

test("the tank errors are those of the integration's Start button", () => {
  assert.deepEqual(TANK_ERRORS, ["detergent_tank_empty", "softener_tank_empty", "tanks_empty"]);
});

test("startProgram presses Start once when nothing is in the way", async () => {
  const hass = makeHass();
  assert.deepEqual(await startProgram(hass, START, false), { status: "started" });
  assert.deepEqual(hass.calls, [press]);
});

test("a confirmed start presses again after the tank warning", async () => {
  const hass = makeHass({ responses: [tankError] });
  assert.deepEqual(await startProgram(hass, START, true), { status: "started" });
  assert.deepEqual(hass.calls, [press, press]);
});

test("an unconfirmed start asks for confirmation on a tank warning", async () => {
  const hass = makeHass({ responses: [tankError] });
  assert.deepEqual(await startProgram(hass, START, false), { status: "confirm", warning: "detergent_tank_empty" });
  assert.deepEqual(hass.calls, [press]);
});

test("any other error stops the start without a second press", async () => {
  const error = { code: "home_assistant_error", translation_key: "appliance_unavailable", message: "not answering" };
  const hass = makeHass({ responses: [{ error }] });
  await assert.rejects(startProgram(hass, START, true), (thrown) => thrown === error);
  assert.equal(hass.calls.length, 1);
});

test("callService sends a call_service message for one entity", async () => {
  const hass = makeHass();
  await callService(hass, "number", "set_value", "number.x", { value: 35 });
  assert.deepEqual(hass.calls, [
    { type: "call_service", domain: "number", service: "set_value", target: { entity_id: "number.x" }, service_data: { value: 35 } },
  ]);
});

test("repeatWash chooses the program first, then its temperature and spin speed", async () => {
  const hass = makeHass();
  const settings = { program: { entityId: "select.p" }, temperature: { entityId: "number.t" }, spinSpeed: { entityId: "number.s" } };
  await repeatWash(hass, { program: "Delicados", temperature: 30, spinSpeed: null }, settings);
  assert.deepEqual(
    hass.calls.map((call) => [call.domain, call.service, call.target.entity_id, call.service_data]),
    [
      ["select", "select_option", "select.p", { option: "Delicados" }],
      ["number", "set_value", "number.t", { value: 30 }],
    ],
  );
});

test("a start the integration refuses for another reason is not taken for a tank warning, nor pressed again", async () => {
  const refused = { code: "service_validation_error", translation_key: "keep_fresh_with_delay", message: "Keep Fresh cannot wait." };
  const hass = makeHass({ responses: [{ error: refused }] });
  await assert.rejects(startProgram(hass, "button.maquina_iniciar", false), (error) => error === refused);
  await assert.rejects(startProgram(makeHass({ responses: [{ error: refused }] }), "button.maquina_iniciar", true), (error) => error === refused);
  assert.equal(hass.calls.length, 1);
});
