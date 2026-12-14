import { test } from "node:test";
import assert from "node:assert/strict";
import { fromCelsius, toCelsius } from "../../custom_components/candy_hoover/www/units.js";

test("a temperature in another unit is read back in Celsius", () => {
  assert.equal(toCelsius(40, "°C"), 40);
  assert.equal(toCelsius(104, "°F"), 40);
  assert.equal(toCelsius(32, "°F"), 0);
  assert.equal(toCelsius(313.15, "K"), 40);
  assert.equal(toCelsius(40, undefined), 40);
  assert.equal(toCelsius(null, "°F"), null);
});

test("a temperature in Celsius is written in the unit asked for", () => {
  assert.equal(fromCelsius(40, "°C"), 40);
  assert.equal(fromCelsius(40, "°F"), 104);
  assert.equal(fromCelsius(0, "°F"), 32);
  assert.equal(fromCelsius(40, "K"), 313.15);
  assert.equal(fromCelsius(40, ""), 40);
  assert.equal(fromCelsius(null, "°F"), null);
});
