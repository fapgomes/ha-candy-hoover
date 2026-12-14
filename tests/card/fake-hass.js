// A stand-in for the hass object the dashboard gives a card, for the tests.

/** Domain, translation key (null for none) and entity_id of each role, in Portuguese on purpose. */
export const ROLE_SPECS = {
  state: ["sensor", "machine_state", "sensor.maquina_estado"],
  phase: ["sensor", "wash_phase", "sensor.maquina_fase"],
  remaining: ["sensor", "remaining_time", "sensor.maquina_tempo_restante"],
  delayedStart: ["sensor", "delayed_start", "sensor.maquina_inicio_atrasado"],
  programName: ["sensor", "program_name", "sensor.maquina_nome_do_programa"],
  programNumber: ["sensor", "program", "sensor.maquina_programa"],
  recipe: ["sensor", "recipe", "sensor.maquina_receita_da_app"],
  runTemperature: ["sensor", null, "sensor.maquina_temperatura"],
  runSpin: ["sensor", "spin_speed", "sensor.maquina_centrifugacao"],
  programDuration: ["sensor", "program_duration", "sensor.maquina_duracao_do_programa"],
  errorCode: ["sensor", "error_code", "sensor.maquina_codigo_de_erro"],
  program: ["select", "program", "select.maquina_programa"],
  soilLevel: ["select", "soil_level", "select.maquina_nivel_de_sujidade"],
  temperature: ["number", null, "number.maquina_temperatura"],
  spinSpeed: ["number", "spin_speed", "number.maquina_centrifugacao_rpm"],
  startDelay: ["number", "start_delay", "number.maquina_atraso_de_inicio"],
  start: ["button", "start", "button.maquina_iniciar"],
  pause: ["button", "pause", "button.maquina_pausar"],
  resume: ["button", "resume", "button.maquina_retomar"],
  stop: ["button", "stop", "button.maquina_parar"],
  keepFresh: ["button", "keep_fresh", "button.maquina_keep_fresh"],
  remoteControl: ["binary_sensor", "remote_control", "binary_sensor.maquina_controlo_remoto"],
  detergentEmpty: ["binary_sensor", "detergent_tank_empty", "binary_sensor.maquina_detergente_vazio"],
  softenerEmpty: ["binary_sensor", "softener_tank_empty", "binary_sensor.maquina_amaciador_vazio"],
  detergentDosing: ["switch", "detergent_auto_dosing", "switch.maquina_auto_dosagem_detergente"],
  softenerDosing: ["switch", "softener_auto_dosing", "switch.maquina_auto_dosagem_amaciador"],
  cycles: ["sensor", "cycles", "sensor.maquina_ciclos"],
};

/** entity_id of each role, as the tests expect findRoles to return them. */
export const IDS = Object.fromEntries(
  Object.entries(ROLE_SPECS).map(([role, [, , entityId]]) => [role, entityId]),
);

const PROGRAMS = ["Total Care", "Rápido 30 min", "Delicados"];

/** States of a machine that is idle with Rápido 30 min chosen, as integration 0.9.0 reports it. */
function defaultStates() {
  return {
    state: { state: "idle" },
    phase: { state: "stopped" },
    remaining: { state: "0", attributes: { total_minutes: null } },
    delayedStart: { state: "0" },
    programName: { state: "Rápido 30 min", attributes: { known_program: "rapid_30", known_model: "axi_10" } },
    programNumber: { state: "13" },
    recipe: { state: "unknown" },
    runTemperature: { state: "30" },
    runSpin: { state: "1000" },
    programDuration: { state: "30" },
    errorCode: { state: "0" },
    program: {
      state: "Rápido 30 min",
      attributes: {
        options: PROGRAMS,
        known_program: "rapid_30",
        known_model: "axi_10",
        load_capacity: 2.5,
        description: "rapid_30",
      },
    },
    soilLevel: { state: "unavailable", attributes: { options: ["light", "normal", "heavy"] } },
    temperature: { state: "30", attributes: { min: 0, max: 90, step: 5, unit_of_measurement: "°C" } },
    spinSpeed: { state: "1000", attributes: { min: 0, max: 1600, step: 100 } },
    startDelay: { state: "0", attributes: { min: 0, max: 24, step: 0.5, unit_of_measurement: "h" } },
    start: { state: "unknown" },
    pause: { state: "unavailable" },
    resume: { state: "unavailable" },
    stop: { state: "unknown" },
    keepFresh: { state: "unknown" },
    remoteControl: { state: "on" },
    detergentEmpty: { state: "off" },
    softenerEmpty: { state: "off" },
    detergentDosing: { state: "on" },
    softenerDosing: { state: "on" },
    cycles: {
      state: "3",
      attributes: {
        since: "2026-12-10T09:00:00+00:00",
        programs: [{ program: 2, program_code: null, recipe: null, name: "Delicados", cycles: 3 }],
      },
    },
  };
}

/**
 * Entities, states and device of one washing machine.
 * set: role -> {state, attributes, last_changed} merged over the defaults.
 * omit: roles whose entity does not exist (tanks on other machines, Keep Fresh today, 0.6.1 sensors).
 * suffix: added to every entity_id, to hold two machines in one hass.
 */
export function washingMachine({ deviceId = "machine1", name = "Máquina", set = {}, omit = ["keepFresh"], suffix = "" } = {}) {
  const entities = {};
  const states = {};
  const defaults = defaultStates();
  for (const [role, [, translationKey, baseId]] of Object.entries(ROLE_SPECS)) {
    if (omit.includes(role)) continue;
    const entityId = baseId + suffix;
    entities[entityId] = { entity_id: entityId, device_id: deviceId, platform: "candy_hoover", translation_key: translationKey ?? undefined, labels: [] };
    const base = defaults[role];
    const over = set[role] ?? {};
    states[entityId] = {
      entity_id: entityId,
      state: over.state ?? base.state,
      attributes: { ...(base.attributes ?? {}), ...(over.attributes ?? {}) },
      last_changed: over.last_changed ?? "2026-12-09T10:00:00.000Z",
    };
  }
  const devices = { [deviceId]: { id: deviceId, name, name_by_user: null } };
  return { entities, states, devices };
}

/** Roles a machine without dosing tanks lacks. */
export const NO_TANKS = ["keepFresh", "detergentEmpty", "softenerEmpty", "detergentDosing", "softenerDosing"];

/** Roles integration 0.6.1 does not have. */
export const OLD_INTEGRATION = ["keepFresh", "programName", "recipe", "cycles"];

/**
 * The hass object.
 * translations: attribute value -> text, for formatEntityAttributeValue (missing = the value itself, as HA does).
 * responses: what each callWS call does in turn: {error} rejects with it, anything else resolves.
 */
export function makeHass({ entities = {}, states = {}, devices = {}, language = "en", translations = {}, responses = [] } = {}) {
  const calls = [];
  const queue = [...responses];
  return {
    entities,
    states,
    devices,
    calls,
    locale: { language, time_format: "24" },
    formatEntityState(stateObj, state) {
      return state ?? stateObj.state;
    },
    formatEntityAttributeValue(stateObj, attribute) {
      const value = stateObj.attributes[attribute];
      if (value === null || value === undefined) return "";
      return translations[value] ?? String(value);
    },
    callWS(message) {
      calls.push(message);
      const response = queue.shift();
      if (response && "error" in response) return Promise.reject(response.error);
      return Promise.resolve(response?.result ?? null);
    },
  };
}

/** A hass object holding several machines (each from washingMachine) and extra entities. */
export function combine(language, ...parts) {
  const merged = { entities: {}, states: {}, devices: {} };
  for (const part of parts) {
    Object.assign(merged.entities, part.entities);
    Object.assign(merged.states, part.states);
    Object.assign(merged.devices, part.devices);
  }
  return makeHass({ ...merged, language });
}
