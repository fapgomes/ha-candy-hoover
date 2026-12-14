import { test } from "node:test";
import assert from "node:assert/strict";
import { cycleCounts, washStatistics } from "../../custom_components/candy_hoover/www/stats.js";

const wash = (result, minutes, programName, temperature, appRecipe = false) => ({ result, minutes, programName, temperature, appRecipe, spinSpeed: null });

test("the washes are counted by how they ended, and timed by the finished ones", () => {
  const stats = washStatistics([
    wash("running", 20, "Delicados", 30),
    wash("finished", 50, "Delicados", 30),
    wash("stopped", 10, "Jeans", 40),
    wash("finished", 34, "Total Care", 0),
    wash("finished", 30, "Delicados", 60),
  ]);
  assert.equal(stats.finished, 3);
  assert.equal(stats.stopped, 1);
  assert.equal(stats.averageMinutes, 38);
  assert.equal(stats.totalMinutes, 124);
});

test("the most used programs and the temperatures count the finished washes; ties by name, app recipes last", () => {
  const stats = washStatistics([
    wash("finished", 50, "Delicados", 30),
    wash("finished", 30, "Delicados", 60),
    wash("finished", 34, "Total Care", 0),
    wash("finished", 40, null, 40, true),
    wash("finished", 40, null, null),
    wash("stopped", 10, "Jeans", 40),
    wash("finished", 45, "Algodão", 50),
  ]);
  assert.deepEqual(stats.programs, [
    { name: "Delicados", appRecipe: false, count: 2 },
    { name: "Algodão", appRecipe: false, count: 1 },
    { name: "Total Care", appRecipe: false, count: 1 },
    { name: null, appRecipe: true, count: 1 },
  ]);
  assert.deepEqual(stats.temperatures, { cold: 1, up_to_30: 1, up_to_50: 2, from_60: 1 });
});

test("at most five programs are listed", () => {
  const names = ["A", "B", "C", "D", "E", "F"];
  const stats = washStatistics(names.map((name) => wash("finished", 30, name, 30)));
  assert.equal(stats.programs.length, 5);
});

test("with no finished wash there is no average", () => {
  const stats = washStatistics([wash("stopped", 3, "Jeans", 40)]);
  assert.equal(stats.averageMinutes, null);
  assert.equal(stats.totalMinutes, 3);
  assert.deepEqual(stats.programs, []);
});

const counter = (state, programs, since = "2026-12-10T09:00:00+00:00") => ({ state, attributes: { since, programs } });
const counted = (cycles, name, extra = {}) => ({ program: 5, program_code: null, recipe: null, name, cycles, ...extra });

test("the cycles the integration counted are read with their programs, most used first", () => {
  const counts = cycleCounts(counter("9", [
    counted(1, "Jeans", { program: 7 }),
    counted(4, "Delicados", { program: 2 }),
    counted(2, null, { program: null, recipe: "D_4" }),
    counted(2, null, { program: 9 }),
  ]));
  assert.deepEqual(counts, {
    total: 9,
    since: new Date("2026-12-10T09:00:00+00:00"),
    programs: [
      { name: "Delicados", appRecipe: false, program: 2, count: 4 },
      { name: null, appRecipe: true, program: null, count: 2 },
      { name: null, appRecipe: false, program: 9, count: 2 },
      { name: "Jeans", appRecipe: false, program: 7, count: 1 },
    ],
  });
});

test("the cycles list at most five programs", () => {
  const programs = [1, 2, 3, 4, 5, 6].map((n) => counted(n, `P${n}`, { program: n }));
  assert.deepEqual(cycleCounts(counter("21", programs)).programs.map((p) => p.name), ["P6", "P5", "P4", "P3", "P2"]);
});

test("without the sensor, or with a state that is not a count, there are no cycles", () => {
  assert.equal(cycleCounts(undefined), null);
  assert.equal(cycleCounts(counter("unknown", [])), null);
  assert.equal(cycleCounts(counter("unavailable", [])), null);
});

test("a count with no programs or no start date still gives its total", () => {
  assert.deepEqual(cycleCounts({ state: "0", attributes: {} }), { total: 0, since: null, programs: [] });
  assert.deepEqual(cycleCounts(counter("0", [], "not a date")), { total: 0, since: null, programs: [] });
});
