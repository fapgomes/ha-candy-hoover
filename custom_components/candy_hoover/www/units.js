// Temperatures: the card works in Celsius, as the machine does, and shows the unit Home Assistant shows.

/** A temperature in a unit of Home Assistant, in Celsius; Celsius when the unit is not known. */
export function toCelsius(value, unit) {
  if (value === null) return null;
  if (unit === "°F") return Math.round(((value - 32) * 5) / 9 * 100) / 100;
  if (unit === "K") return Math.round((value - 273.15) * 100) / 100;
  return value;
}

/** A temperature in Celsius, in a unit of Home Assistant; Celsius when the unit is not known. */
export function fromCelsius(value, unit) {
  if (value === null) return null;
  if (unit === "°F") return Math.round(((value * 9) / 5 + 32) * 100) / 100;
  if (unit === "K") return Math.round((value + 273.15) * 100) / 100;
  return value;
}
