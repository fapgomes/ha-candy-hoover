// What the card asks of Home Assistant: service calls, and starting a program.

/** Errors the integration's Start button raises on the first press when a tank is empty. */
export const TANK_ERRORS = ["detergent_tank_empty", "softener_tank_empty", "tanks_empty"];

/**
 * Calls a service on one entity. Through callWS rather than hass.callService,
 * so that the warning the first press on Start returns is not shown as an
 * error by Home Assistant.
 */
export function callService(hass, domain, service, entityId, data = {}) {
  return hass.callWS({ type: "call_service", domain, service, target: { entity_id: entityId }, service_data: data });
}

/** The value one step up (1) or down (-1), on the steps of the entity and within its limits. */
export function stepValue(setting, direction) {
  const { value, min, max, step } = setting;
  const steps = Math.round((value - min) / step) + direction;
  const next = Number((min + steps * step).toFixed(6));
  return Math.min(max, Math.max(min, next));
}

function isTankWarning(error) {
  return error?.code === "service_validation_error" && TANK_ERRORS.includes(error.translation_key);
}

/**
 * Presses Start. On a tank warning, presses again when the user has already
 * confirmed; otherwise returns the warning so that the card can ask.
 */
export async function startProgram(hass, startEntityId, confirmed) {
  try {
    await callService(hass, "button", "press", startEntityId);
  } catch (error) {
    if (!isTankWarning(error)) throw error;
    if (!confirmed) return { status: "confirm", warning: error.translation_key };
    await callService(hass, "button", "press", startEntityId);
  }
  return { status: "started" };
}

/**
 * Fills in the start screen to wash again as before. The program goes first,
 * because choosing it sets its saved temperature and spin speed; then the
 * values of that wash. Starting is left to the Start button.
 */
export async function repeatWash(hass, target, settings) {
  await callService(hass, "select", "select_option", settings.program.entityId, { option: target.program });
  if (target.temperature !== null && settings.temperature) {
    await callService(hass, "number", "set_value", settings.temperature.entityId, { value: target.temperature });
  }
  if (target.spinSpeed !== null && settings.spinSpeed) {
    await callService(hass, "number", "set_value", settings.spinSpeed.entityId, { value: target.spinSpeed });
  }
}
