import { test } from "node:test";
import assert from "node:assert/strict";
import { findRoles } from "../../custom_components/candy_hoover/www/entities.js";
import { startSettings } from "../../custom_components/candy_hoover/www/view.js";
import { NO_TANKS, makeHass, washingMachine } from "./fake-hass.js";

function settings(options = {}, translations = {}) {
  const hass = makeHass({ ...washingMachine(options), translations });
  return startSettings(hass, findRoles(hass, "machine1"));
}

test("the chosen program and its values come as the entities hold them", () => {
  const s = settings();
  assert.deepEqual(s.program, {
    entityId: "select.maquina_programa",
    value: "Rápido 30 min",
    options: ["Total Care", "Rápido 30 min", "Delicados"],
  });
  assert.deepEqual(s.temperature, { entityId: "number.maquina_temperatura", value: 30, min: 0, max: 90, step: 5, unit: "°C" });
  assert.deepEqual(s.spinSpeed, { entityId: "number.maquina_centrifugacao_rpm", value: 1000, min: 0, max: 1600, step: 100, unit: "" });
  assert.deepEqual(s.startDelay, { entityId: "number.maquina_atraso_de_inicio", value: 0, min: 0, max: 24, step: 0.5, unit: "h" });
});

test("the soil level is left out while it is unavailable", () => {
  assert.equal(settings().soilLevel, null);
  const s = settings({ set: { soilLevel: { state: "normal" } } });
  assert.deepEqual(s.soilLevel, {
    entityId: "select.maquina_nivel_de_sujidade",
    value: "normal",
    options: [
      { value: "light", label: "light" },
      { value: "normal", label: "normal" },
      { value: "heavy", label: "heavy" },
    ],
  });
});

test("the load capacity is shown only when the integration gives one", () => {
  assert.equal(settings().loadCapacity, 2.5);
  assert.equal(settings({ set: { program: { attributes: { load_capacity: null } } } }).loadCapacity, null);
  assert.equal(settings({ set: { program: { attributes: { load_capacity: undefined } } } }).loadCapacity, null);
});

test("the description is the translated text, never the bare key", () => {
  assert.equal(settings({}, { rapid_30: "Short cycle for a light load." }).description, "Short cycle for a light load.");
  assert.equal(settings().description, null);
  assert.equal(settings({ set: { program: { attributes: { description: null } } } }).description, null);
});

test("auto dosing is there only on machines with tanks", () => {
  const s = settings({ set: { softenerDosing: { state: "off" } } });
  assert.deepEqual(s.detergentDosing, { entityId: "switch.maquina_auto_dosagem_detergente", on: true });
  assert.deepEqual(s.softenerDosing, { entityId: "switch.maquina_auto_dosagem_amaciador", on: false });
  const none = settings({ omit: NO_TANKS });
  assert.equal(none.detergentDosing, null);
  assert.equal(none.softenerDosing, null);
});

test("the duration is unknown when the integration does not know it", () => {
  assert.equal(settings().durationMinutes, 30);
  assert.equal(settings({ set: { programDuration: { state: "unknown" } } }).durationMinutes, null);
});
