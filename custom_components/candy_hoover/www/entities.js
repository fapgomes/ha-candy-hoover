// Finds the washing machines of the candy_hoover integration and their entities.
//
// Entity ids depend on the language and can be renamed, so entities are told
// apart by device, platform, domain and translation key only.

const PLATFORM = "candy_hoover";

/** Role -> [domain, translation key]; null is an entity of that domain without a key. */
const ROLES = {
  state: ["sensor", "machine_state"],
  phase: ["sensor", "wash_phase"],
  remaining: ["sensor", "remaining_time"],
  delayedStart: ["sensor", "delayed_start"],
  programName: ["sensor", "program_name"],
  programNumber: ["sensor", "program"],
  /** A recipe the app sent, which the machine does not report as a numbered program. */
  recipe: ["sensor", "recipe"],
  runTemperature: ["sensor", null],
  runSpin: ["sensor", "spin_speed"],
  programDuration: ["sensor", "program_duration"],
  errorCode: ["sensor", "error_code"],
  program: ["select", "program"],
  soilLevel: ["select", "soil_level"],
  temperature: ["number", null],
  spinSpeed: ["number", "spin_speed"],
  startDelay: ["number", "start_delay"],
  start: ["button", "start"],
  pause: ["button", "pause"],
  resume: ["button", "resume"],
  stop: ["button", "stop"],
  keepFresh: ["button", "keep_fresh"],
  remoteControl: ["binary_sensor", "remote_control"],
  detergentEmpty: ["binary_sensor", "detergent_tank_empty"],
  softenerEmpty: ["binary_sensor", "softener_tank_empty"],
  detergentDosing: ["switch", "detergent_auto_dosing"],
  softenerDosing: ["switch", "softener_auto_dosing"],
  /** Programs the integration saw finish, in all and by program (version 0.9.0 and newer). */
  cycles: ["sensor", "cycles"],
};

function entriesOf(hass) {
  return Object.values(hass.entities ?? {}).filter((entry) => entry.platform === PLATFORM);
}

function domainOf(entityId) {
  return entityId.split(".", 1)[0];
}

/** The candy_hoover devices that have a program selector, which only washing machines have. */
export function findWashingMachines(hass) {
  const deviceIds = new Set(
    entriesOf(hass)
      .filter((entry) => domainOf(entry.entity_id) === "select" && entry.translation_key === "program")
      .map((entry) => entry.device_id),
  );
  return [...deviceIds].map((deviceId) => {
    const device = hass.devices?.[deviceId];
    return { deviceId, name: device?.name_by_user ?? device?.name ?? "" };
  });
}

/** The machine a card shows: the configured one, or the only one there is. */
export function resolveDevice(hass, config) {
  const machines = findWashingMachines(hass);
  if (config.device_id) {
    return machines.some((machine) => machine.deviceId === config.device_id)
      ? { deviceId: config.device_id }
      : { error: "machine_missing" };
  }
  if (machines.length === 0) return { error: "no_machine" };
  if (machines.length > 1) return { error: "choose_machine" };
  return { deviceId: machines[0].deviceId };
}

/** Role -> entity_id for one machine; a role is absent when the machine lacks that entity. */
export function findRoles(hass, deviceId) {
  const entries = entriesOf(hass).filter((entry) => entry.device_id === deviceId);
  const roles = {};
  for (const [role, [domain, key]] of Object.entries(ROLES)) {
    const entry = entries.find(
      (candidate) => domainOf(candidate.entity_id) === domain && (candidate.translation_key ?? null) === key,
    );
    if (entry) roles[role] = entry.entity_id;
  }
  return roles;
}
