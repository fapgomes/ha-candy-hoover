// The last washes, rebuilt from what Home Assistant recorded of the machine.
//
// The integration keeps no list of washes, but Home Assistant records the
// state of every sensor for as many days as its recorder is set to keep.
import { fromCelsius, toCelsius } from "./units.js?v=0.4.0";

const DAY = 86_400_000;
const MINUTE = 60_000;
/** How far back the card asks for; the recorder may keep less. */
export const HISTORY_DAYS = 30;
/** How many washes the history lists. */
export const HISTORY_WASHES = 5;
/** The program sensors catch up with the state within a poll or two. */
const SETTLE = 2 * MINUTE;

const WASHING = new Set(["running", "paused"]);
const NOT_A_VALUE = new Set(["unavailable", "unknown"]);
const FINISHED = new Set(["finished", "keep_fresh"]);

/** The recorder request for the states a wash is rebuilt from. */
export function historyRequest(roles, now) {
  return {
    type: "history/history_during_period",
    start_time: new Date(now.getTime() - HISTORY_DAYS * DAY).toISOString(),
    entity_ids: [roles.state, roles.programName, roles.runTemperature, roles.runSpin, roles.recipe].filter(Boolean),
    include_start_time_state: false,
    minimal_response: true,
    no_attributes: true,
  };
}

/** [{state, time}] of one entity, oldest first. */
function timeline(response, entityId) {
  return (response[entityId] ?? [])
    .map((point) => ({ state: point.s, time: (point.lc ?? point.lu) * 1000 }))
    .sort((a, b) => a.time - b.time);
}

/** The value an entity had shortly after a wash started, or null. */
function valueAt(points, time) {
  let value = null;
  for (const point of points) {
    if (point.time > time) break;
    value = NOT_A_VALUE.has(point.state) ? null : point.state;
  }
  return value;
}

function toNumber(value) {
  const number = value === null ? NaN : Number(value);
  return Number.isFinite(number) ? number : null;
}

/**
 * The washes in the recorded states, most recent first: the last few, or as many as asked.
 * Temperatures are read back in Celsius from the unit they were recorded in.
 */
export function washesFromHistory(response, roles, now, limit = HISTORY_WASHES, unit = "°C") {
  const program = timeline(response, roles.programName);
  const temperature = timeline(response, roles.runTemperature);
  const spin = timeline(response, roles.runSpin);
  const recipe = timeline(response, roles.recipe);
  const washes = [];
  let current = null;

  const close = (end, result) => {
    const settled = current.start.getTime() + SETTLE;
    const appRecipe = valueAt(recipe, settled) !== null;
    washes.push({
      start: current.start,
      end,
      minutes: Math.round(((end ?? now).getTime() - current.start.getTime()) / MINUTE),
      result,
      // A recipe of the app leaves the program before it in the machine's report.
      programName: appRecipe ? null : valueAt(program, settled),
      appRecipe,
      temperature: toCelsius(toNumber(valueAt(temperature, settled)), unit),
      spinSpeed: toNumber(valueAt(spin, settled)),
    });
    current = null;
  };

  for (const { state, time } of timeline(response, roles.state)) {
    if (WASHING.has(state)) {
      current ??= { start: new Date(time) };
    } else if (current && !NOT_A_VALUE.has(state)) {
      // The machine drops off the network now and then during a wash; that does not end it.
      close(new Date(time), FINISHED.has(state) ? "finished" : "stopped");
    }
  }
  if (current) close(null, "running");
  return washes.reverse().slice(0, limit);
}

/** Whole days from the oldest recorded state to now, or null with nothing recorded. */
export function historyDays(response, roles, now) {
  const states = timeline(response, roles.state);
  if (states.length === 0) return null;
  return Math.min(HISTORY_DAYS, Math.max(1, Math.ceil((now.getTime() - states[0].time) / DAY)));
}

/** What to choose on the start screen to wash again as then, or null when that program is no longer saved. */
export function repeatTarget(wash, settings) {
  if (wash.appRecipe || !wash.programName || !settings.program?.options.includes(wash.programName)) return null;
  return { program: wash.programName, temperature: fromCelsius(wash.temperature, settings.temperature?.unit), spinSpeed: wash.spinSpeed };
}
