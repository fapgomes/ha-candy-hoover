// What the card shows, worked out from the entities of the machine.
import { toCelsius } from "./units.js?v=0.4.0";

const MINUTE = 60_000;
const NOT_A_VALUE = new Set(["unavailable", "unknown"]);
const KINDS = new Set(["idle", "running", "paused", "finished", "keep_fresh", "error"]);
const DELAYED = new Set(["delayed_start_selection", "delayed_start_programmed"]);

/** Which buttons each state offers: [action, role of the button]. */
const ACTIONS = {
  idle: [["start", "start"]],
  running: [["pause", "pause"], ["stop", "stop"]],
  paused: [["resume", "resume"], ["stop", "stop"]],
  delayed: [["cancel_start", "stop"]],
  finished: [["keep_fresh", "keepFresh"]],
  keep_fresh: [["stop", "stop"]],
  error: [["stop", "stop"]],
  unknown: [["stop", "stop"]],
  off: [],
};

function stateOf(hass, entityId) {
  return entityId ? hass.states[entityId] : undefined;
}

function valueOf(hass, entityId) {
  const stateObj = stateOf(hass, entityId);
  return stateObj && !NOT_A_VALUE.has(stateObj.state) ? stateObj.state : null;
}

function toNumber(value) {
  const number = value === null || value === undefined || value === "" ? NaN : Number(value);
  return Number.isFinite(number) ? number : null;
}

function numberOf(hass, entityId) {
  return toNumber(valueOf(hass, entityId));
}

function attributeOf(hass, entityId, attribute) {
  const value = stateOf(hass, entityId)?.attributes?.[attribute];
  return value === undefined ? null : value;
}

function isOn(hass, entityId) {
  return stateOf(hass, entityId)?.state === "on";
}

function kindOf(state) {
  if (state === null) return "off";
  if (DELAYED.has(state)) return "delayed";
  return KINDS.has(state) ? state : "unknown";
}

/** The empty tank warning the Start button of the integration would give. */
function tankWarning(hass, roles) {
  const detergent = isOn(hass, roles.detergentEmpty) && isOn(hass, roles.detergentDosing);
  const softener = isOn(hass, roles.softenerEmpty) && isOn(hass, roles.softenerDosing);
  if (detergent && softener) return "tanks_empty";
  if (detergent) return "detergent_tank_empty";
  if (softener) return "softener_tank_empty";
  return null;
}

function addMinutes(date, minutes) {
  return new Date(date.getTime() + minutes * MINUTE);
}

/** The unit Home Assistant shows the temperature of the run in, which may not be the machine's Celsius. */
export function temperatureUnit(hass, roles) {
  return attributeOf(hass, roles.runTemperature, "unit_of_measurement") || "°C";
}

/** What the card shows of the machine's state (MachineView in the plan). */
export function machineView(hass, roles, now) {
  const stateObj = stateOf(hass, roles.state);
  const kind = kindOf(valueOf(hass, roles.state));
  const working = kind === "running" || kind === "paused";
  const total = working || kind === "delayed" ? toNumber(attributeOf(hass, roles.remaining, "total_minutes")) : null;
  const remaining = working ? numberOf(hass, roles.remaining) : null;
  const delay = kind === "delayed" ? numberOf(hass, roles.delayedStart) ?? 0 : null;

  let progress = null;
  if (working && remaining !== null && total !== null && total > 0) {
    progress = Math.min(1, Math.max(0, 1 - remaining / total));
  }
  let endsAt = null;
  if (kind === "running" && remaining !== null) endsAt = addMinutes(now, remaining);
  if (kind === "delayed" && total !== null) endsAt = addMinutes(now, delay + total);

  return {
    kind,
    stateText: kind === "off" ? "" : hass.formatEntityState(stateObj),
    phaseText: working && valueOf(hass, roles.phase) !== null ? hass.formatEntityState(stateOf(hass, roles.phase)) : null,
    // While a recipe of the app is loaded the machine still reports the program before it.
    programName: valueOf(hass, roles.recipe) === null ? valueOf(hass, roles.programName) : null,
    appRecipe: valueOf(hass, roles.recipe) !== null,
    runTemperature: working || kind === "delayed" ? toCelsius(numberOf(hass, roles.runTemperature), temperatureUnit(hass, roles)) : null,
    temperatureUnit: temperatureUnit(hass, roles),
    runSpin: working || kind === "delayed" ? numberOf(hass, roles.runSpin) : null,
    remainingMinutes: remaining,
    progress,
    startsAt: kind === "delayed" ? addMinutes(now, delay) : null,
    endsAt,
    since: kind === "finished" || kind === "keep_fresh" ? new Date(stateObj.last_changed) : null,
    errorCode: kind === "error" ? valueOf(hass, roles.errorCode) : null,
    remoteOff: stateOf(hass, roles.remoteControl)?.state === "off",
    tankWarning: kind === "off" ? null : tankWarning(hass, roles),
    actions: ACTIONS[kind].map(([action, role]) => {
      const entityId = roles[role] ?? null;
      const button = stateOf(hass, entityId);
      return { action, entityId, enabled: Boolean(button) && button.state !== "unavailable" };
    }),
  };
}

function numberSetting(hass, entityId) {
  const value = numberOf(hass, entityId);
  if (value === null) return null;
  const { min, max, step, unit_of_measurement: unit } = stateOf(hass, entityId).attributes;
  return { entityId, value, min, max, step, unit: unit ?? "" };
}

function switchSetting(hass, entityId) {
  return valueOf(hass, entityId) === null ? null : { entityId, on: isOn(hass, entityId) };
}

/** The description of the chosen program, translated by the integration. */
function description(hass, entityId) {
  const key = attributeOf(hass, entityId, "description");
  if (key === null) return null;
  const text = hass.formatEntityAttributeValue(stateOf(hass, entityId), "description");
  return text && text !== String(key) ? text : null;
}

/** The choices of the start screen (StartSettings in the plan). */
export function startSettings(hass, roles) {
  const program = stateOf(hass, roles.program);
  const soil = valueOf(hass, roles.soilLevel);
  const soilObj = stateOf(hass, roles.soilLevel);
  return {
    program: program
      ? { entityId: roles.program, value: valueOf(hass, roles.program), options: program.attributes.options ?? [] }
      : null,
    temperature: numberSetting(hass, roles.temperature),
    spinSpeed: numberSetting(hass, roles.spinSpeed),
    startDelay: numberSetting(hass, roles.startDelay),
    soilLevel:
      soil === null
        ? null
        : {
            entityId: roles.soilLevel,
            value: soil,
            options: (soilObj.attributes.options ?? []).map((value) => ({
              value,
              label: hass.formatEntityState(soilObj, value),
            })),
          },
    detergentDosing: switchSetting(hass, roles.detergentDosing),
    softenerDosing: switchSetting(hass, roles.softenerDosing),
    durationMinutes: numberOf(hass, roles.programDuration),
    loadCapacity: toNumber(attributeOf(hass, roles.program, "load_capacity")),
    description: roles.program ? description(hass, roles.program) : null,
  };
}
