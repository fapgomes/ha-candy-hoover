import { test } from "node:test";
import assert from "node:assert/strict";
import { HISTORY_DAYS, historyDays, historyRequest, repeatTarget, washesFromHistory } from "../../custom_components/candy_hoover/www/history.js";
import { IDS } from "./fake-hass.js";

const at = (day, hours, minutes) => new Date(2026, 11, day, hours, minutes);
const point = (state, date) => ({ s: state, lu: date.getTime() / 1000 });

const roles = {
  state: IDS.state,
  programName: IDS.programName,
  runTemperature: IDS.runTemperature,
  runSpin: IDS.runSpin,
};

test("the request asks the recorder for the machine's state and program over the last days", () => {
  const now = at(9, 18, 0);
  assert.equal(HISTORY_DAYS, 30);
  assert.deepEqual(historyRequest(roles, now), {
    type: "history/history_during_period",
    start_time: new Date(now.getTime() - 30 * 86_400_000).toISOString(),
    entity_ids: [IDS.state, IDS.programName, IDS.runTemperature, IDS.runSpin],
    include_start_time_state: false,
    minimal_response: true,
    no_attributes: true,
  });
});

test("the request leaves out what integration 0.6.1 does not have", () => {
  const { programName, ...old } = roles;
  assert.deepEqual(historyRequest(old, at(9, 18, 0)).entity_ids, [IDS.state, IDS.runTemperature, IDS.runSpin]);
});

const response = {
  [IDS.state]: [
    point("idle", at(7, 8, 0)),
    point("running", at(7, 9, 0)),
    point("paused", at(7, 9, 20)),
    point("unavailable", at(7, 9, 25)),
    point("running", at(7, 9, 30)),
    point("finished", at(7, 10, 0)),
    point("idle", at(7, 12, 0)),
    point("delayed_start_programmed", at(8, 6, 0)),
    point("running", at(8, 7, 0)),
    point("idle", at(8, 7, 14)),
    point("running", at(9, 17, 0)),
  ],
  [IDS.programName]: [
    point("Rápido 30 min", at(7, 8, 0)),
    point("Total Care", at(7, 9, 1)),
    point("unknown", at(7, 10, 0)),
    point("Delicados", at(8, 7, 0)),
    point("Eco 20 °C", at(9, 17, 0)),
  ],
  [IDS.runTemperature]: [point("30", at(7, 8, 0)), point("40", at(7, 9, 1)), point("30", at(8, 7, 0)), point("20", at(9, 17, 1))],
  [IDS.runSpin]: [point("1000", at(7, 8, 0)), point("400", at(8, 7, 0))],
};

test("washes are rebuilt from the state, most recent first", () => {
  const washes = washesFromHistory(response, roles, at(9, 18, 0));
  assert.deepEqual(washes, [
    { start: at(9, 17, 0), end: null, minutes: 60, result: "running", programName: "Eco 20 °C", appRecipe: false, temperature: 20, spinSpeed: 400 },
    { start: at(8, 7, 0), end: at(8, 7, 14), minutes: 14, result: "stopped", programName: "Delicados", appRecipe: false, temperature: 30, spinSpeed: 400 },
    { start: at(7, 9, 0), end: at(7, 10, 0), minutes: 60, result: "finished", programName: "Total Care", appRecipe: false, temperature: 40, spinSpeed: 1000 },
  ]);
});

test("a wash ending in Keep Fresh counts as finished", () => {
  const washes = washesFromHistory(
    { [IDS.state]: [point("running", at(9, 9, 0)), point("keep_fresh", at(9, 10, 0))] },
    roles,
    at(9, 18, 0),
  );
  assert.equal(washes[0].result, "finished");
  assert.equal(washes[0].programName, null);
});

test("only the last five washes are kept", () => {
  const states = [];
  for (let day = 1; day <= 7; day += 1) states.push(point("running", at(day, 9, 0)), point("finished", at(day, 10, 0)));
  const washes = washesFromHistory({ [IDS.state]: states }, roles, at(9, 18, 0));
  assert.equal(washes.length, 5);
  assert.deepEqual(washes[0].start, at(7, 9, 0));
});

test("no recorded state gives no washes", () => {
  assert.deepEqual(washesFromHistory({}, roles, at(9, 18, 0)), []);
});

const settings = {
  program: { entityId: "select.p", value: "Total Care", options: ["Total Care", "Delicados"] },
  temperature: { entityId: "number.t", value: 30, min: 0, max: 90, step: 5 },
  spinSpeed: { entityId: "number.s", value: 1000, min: 0, max: 1600, step: 100 },
};

test("a wash is repeated with its program, temperature and spin speed", () => {
  const wash = { programName: "Delicados", temperature: 30, spinSpeed: 400 };
  assert.deepEqual(repeatTarget(wash, settings), { program: "Delicados", temperature: 30, spinSpeed: 400 });
});

test("a wash whose program is no longer saved cannot be repeated", () => {
  assert.equal(repeatTarget({ programName: "Jeans", temperature: 30, spinSpeed: 800 }, settings), null);
  assert.equal(repeatTarget({ programName: null, temperature: 30, spinSpeed: 800 }, settings), null);
});

test("values the machine did not report are left as the program sets them", () => {
  assert.deepEqual(repeatTarget({ programName: "Delicados", temperature: null, spinSpeed: 400 }, settings), {
    program: "Delicados",
    temperature: null,
    spinSpeed: 400,
  });
});

test("the days the history covers run from its oldest recorded state", () => {
  assert.equal(historyDays(response, roles, at(9, 18, 0)), 3);
  assert.equal(historyDays({ [IDS.state]: [point("idle", at(9, 17, 0))] }, roles, at(9, 18, 0)), 1);
  assert.equal(historyDays({}, roles, at(9, 18, 0)), null);
});

test("a wash of a recipe of the app has no program, and cannot be repeated", () => {
  const withRecipe = { ...roles, recipe: IDS.recipe };
  assert.deepEqual(historyRequest(withRecipe, at(9, 18, 0)).entity_ids, [IDS.state, IDS.programName, IDS.runTemperature, IDS.runSpin, IDS.recipe]);
  const recorded = {
    [IDS.state]: [point("running", at(8, 7, 0)), point("finished", at(8, 7, 40)), point("running", at(9, 9, 0)), point("finished", at(9, 9, 30))],
    [IDS.programName]: [point("Delicados", at(8, 7, 0)), point("unknown", at(9, 9, 0))],
    [IDS.recipe]: [point("unknown", at(8, 6, 0)), point("D_4", at(9, 9, 0)), point("unknown", at(9, 9, 30))],
  };
  const [recipe, delicates] = washesFromHistory(recorded, withRecipe, at(9, 18, 0));
  assert.equal(recipe.appRecipe, true);
  assert.equal(recipe.programName, null);
  assert.equal(delicates.appRecipe, false);
  assert.equal(delicates.programName, "Delicados");
  const settings = { program: { options: ["Delicados"] } };
  assert.equal(repeatTarget(recipe, settings), null);
  assert.equal(repeatTarget({ ...recipe, programName: "Delicados" }, settings), null);
});

test("every wash of the period can be asked for, not only the last five", () => {
  const recorded = { [IDS.state]: [] };
  for (let day = 1; day <= 7; day += 1) {
    recorded[IDS.state].push(point("running", at(day, 9, 0)), point("finished", at(day, 9, 30)));
  }
  assert.equal(washesFromHistory(recorded, roles, at(9, 18, 0)).length, 5);
  assert.equal(washesFromHistory(recorded, roles, at(9, 18, 0), Infinity).length, 7);
});

test("temperatures recorded in Fahrenheit are read back in Celsius", () => {
  const fahrenheit = { ...response, [IDS.runTemperature]: [point("86", at(7, 8, 0)), point("104", at(7, 9, 1))] };
  const washes = washesFromHistory(fahrenheit, roles, at(9, 18, 0), Infinity, "°F");
  assert.equal(washes.at(-1).temperature, 40);
});

test("a wash is repeated in the unit of the temperature setting", () => {
  const wash = { programName: "Delicados", temperature: 40, spinSpeed: 400 };
  const inFahrenheit = { ...settings, temperature: { ...settings.temperature, unit: "°F" } };
  assert.equal(repeatTarget(wash, inFahrenheit).temperature, 104);
});
